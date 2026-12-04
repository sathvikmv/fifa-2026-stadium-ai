"""
StadiumIQ — /api/v1/chat  router
ARIA fan assistant — text and voice chat endpoints.
"""
from __future__ import annotations
import logging
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from app.agents.aria_agent import ARIAAgent
from app.models.schemas import ChatRequest, ChatResponse, FanProfile
from app.services.auth_service import get_current_fan
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["ARIA Chat"])

# One agent instance per worker process (thread-safe; Gemini calls are async)
_aria = ARIAAgent()
_db = FirestoreService()


@router.post("", response_model=ChatResponse, summary="Send a message to ARIA")
async def chat(
    request: ChatRequest,
    fan: FanProfile = Depends(get_current_fan),
) -> ChatResponse:
    """
    Send a text message to ARIA. Supports multilingual input,
    image URLs for multimodal queries, and full session context.
    """
    start = time.monotonic()
    session_id = request.session_id or str(uuid.uuid4())

    # Load or initialise conversation session
    session = await _db.get_fan_session(session_id) or {}

    # Override fan profile with ticket data if present in session
    if session.get("section"):
        fan.section = session["section"]
        fan.row = session.get("row")
        fan.seat_number = session.get("seat_number")

    try:
        result = await _aria.respond(
            message=request.message,
            fan=fan,
            session=session,
            venue_id=request.venue_id,
            image_url=request.image_url,
        )
    except Exception as exc:
        log.exception("ARIA agent error for session %s: %s", session_id, exc)
        raise HTTPException(status_code=500, detail="AI assistant temporarily unavailable.")

    latency_ms = int((time.monotonic() - start) * 1000)

    # Persist conversation turn to Firestore
    await _db.append_chat_message(session_id, {"role": "user", "content": request.message})
    await _db.append_chat_message(session_id, {"role": "assistant", "content": result.reply})

    # Log interaction to BigQuery (async, best-effort)
    from app.services.bigquery_service import BigQueryService
    bq = BigQueryService()
    try:
        bq.insert_fan_session_event({
            "session_id": session_id,
            "fan_id": fan.fan_id,
            "venue_id": request.venue_id,
            "match_id": fan.match_id or "",
            "message_length": len(request.message),
            "response_latency_ms": latency_ms,
            "emergency": result.emergency,
            "language": fan.language,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
    except Exception:
        pass  # Non-critical

    return ChatResponse(
        session_id=session_id,
        reply=result.reply,
        sources=result.sources,
        suggested_actions=result.suggested_actions,
        emergency=result.emergency,
        latency_ms=latency_ms,
    )


@router.websocket("/ws/{session_id}")
async def chat_websocket(
    websocket: WebSocket,
    session_id: str,
) -> None:
    """
    WebSocket endpoint for real-time streaming ARIA responses.
    Client sends JSON: {"message": "...", "venue_id": "...", "fan_id": "..."}
    Server streams back token chunks then a final JSON summary frame.
    """
    await websocket.accept()
    log.info("WebSocket connected: session=%s", session_id)

    # Build a minimal anonymous fan profile (auth via ticket QR in practice)
    fan = FanProfile(fan_id=session_id, display_name="Fan")

    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")
            venue_id = data.get("venue_id", "demo_stadium")
            fan.venue_id = venue_id

            if not message.strip():
                continue

            session = await _db.get_fan_session(session_id) or {}

            async for chunk in _aria.stream(
                message=message,
                fan=fan,
                session=session,
                venue_id=venue_id,
            ):
                await websocket.send_json({"type": "chunk", "content": chunk})

            await websocket.send_json({"type": "done"})

    except WebSocketDisconnect:
        log.info("WebSocket disconnected: session=%s", session_id)
    except Exception as exc:
        log.error("WebSocket error: %s", exc)
        await websocket.close(code=1011)
