"""
StadiumIQ — /api/v1/operations  router
Tournament Operations Agent — executive briefs, orchestrator triggers,
and cross-domain status.
"""
from __future__ import annotations
import logging

from fastapi import APIRouter, Body, Depends, Path, Query

from app.agents.orchestrator import TournamentOperationsAgent
from app.models.schemas import ExecutiveBrief, FanProfile
from app.services.auth_service import require_operator, require_director
from app.services.firestore_service import FirestoreService
from datetime import datetime

log = logging.getLogger(__name__)
router = APIRouter(prefix="/operations", tags=["Tournament Operations"])

_db = FirestoreService()
_orchestrator = TournamentOperationsAgent()


@router.get(
    "/{venue_id}/brief",
    summary="Latest AI executive brief (operator+)",
)
async def get_executive_brief(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> dict:
    brief = await _orchestrator.get_executive_brief(venue_id)
    return {"venue_id": venue_id, "brief": brief, "generated_at": datetime.utcnow().isoformat()}


@router.post(
    "/{venue_id}/brief/generate",
    summary="Force-generate a new executive brief (director only)",
)
async def force_generate_brief(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(require_director),
) -> dict:
    """Triggers an immediate orchestration cycle and returns a fresh brief."""
    active_incidents = await _db.get_active_incidents(venue_id)
    active_alerts = await _db.get_active_alerts(venue_id)

    alerts_payload = [
        {
            "severity": a.get("severity", "INFO"),
            "alert_type": a.get("alert_type", ""),
            "message": a.get("message", ""),
            "zone_id": a.get("zone_id"),
        }
        for a in active_alerts[:10]
    ]

    result = await _orchestrator.run_cycle(venue_id, alerts_payload)
    return {
        "venue_id": venue_id,
        "brief": result.get("executive_brief", ""),
        "action_plan": result.get("action_plan", ""),
        "generated_at": datetime.utcnow().isoformat(),
    }


@router.post(
    "/{venue_id}/emergency",
    summary="Trigger emergency orchestration (operator+)",
)
async def trigger_emergency(
    venue_id: str = Path(...),
    incident: dict = Body(...),
    fan: FanProfile = Depends(require_operator),
) -> dict:
    action_plan = await _orchestrator.process_emergency(venue_id, incident)
    return {
        "venue_id": venue_id,
        "action_plan": action_plan,
        "triggered_at": datetime.utcnow().isoformat(),
    }


@router.get(
    "/{venue_id}/status",
    summary="Overall operational status for a venue",
)
async def get_operational_status(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> dict:
    state = await _db.get_operational_state(venue_id)
    incidents = await _db.get_active_incidents(venue_id)
    alerts = await _db.get_active_alerts(venue_id)

    return {
        "venue_id": venue_id,
        "overall_status": state.get("overall_status", "NOMINAL"),
        "active_incident_count": len(incidents),
        "active_alert_count": len(alerts),
        "last_brief_timestamp": state.get("last_brief_timestamp"),
        "match_status": state.get("match", {}).get("status", "unknown"),
        "timestamp": datetime.utcnow().isoformat(),
    }
