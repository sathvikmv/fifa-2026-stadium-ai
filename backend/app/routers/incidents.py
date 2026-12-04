"""
StadiumIQ — /api/v1/incidents  router
Create, update, and query operational incidents.
"""
from __future__ import annotations
import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.models.schemas import (
    FanProfile, IncidentCreate, IncidentResponse, IncidentStatus,
    IncidentUpdate, AlertSeverity,
)
from app.services.auth_service import get_current_fan, require_operator
from app.services.firestore_service import FirestoreService
from app.services.pubsub_service import PubSubService
from app.services.bigquery_service import BigQueryService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/incidents", tags=["Incidents"])

_db = FirestoreService()
_ps = PubSubService()
_bq = BigQueryService()


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=201,
    summary="Report a new incident",
)
async def create_incident(
    body: IncidentCreate,
    fan: FanProfile = Depends(get_current_fan),
) -> IncidentResponse:
    """
    Any authenticated user (including fans) can report an incident.
    High and critical severity automatically triggers agent notifications.
    """
    now = datetime.utcnow()
    incident_doc = {
        **body.model_dump(),
        "status": IncidentStatus.OPEN,
        "reported_by_fan_id": fan.fan_id,
        "created_at": now,
        "updated_at": now,
    }

    incident_id = await _db.create_incident(body.venue_id, incident_doc)

    # Publish to agent alert bus for automatic triage
    _ps.publish_agent_alert(
        venue_id=body.venue_id,
        alert_type=body.incident_type,
        severity=body.severity,
        message=f"New {body.incident_type} incident at {body.location_description}: {body.description}",
        source_agent="api_gateway",
        extra={"incident_id": incident_id, "zone_id": body.zone_id},
    )

    # Stream to BigQuery incident log
    try:
        _bq.insert_incident({**incident_doc, "incident_id": incident_id})
    except Exception:
        pass

    # For EMERGENCY severity — also publish to emergency broadcast topic
    if body.severity == AlertSeverity.EMERGENCY:
        _ps.publish_emergency_broadcast(
            venue_id=body.venue_id,
            incident_id=incident_id,
            message=f"EMERGENCY: {body.description} at {body.location_description}",
            affected_zones=[body.zone_id] if body.zone_id else [],
        )

    return IncidentResponse(
        incident_id=incident_id,
        venue_id=body.venue_id,
        incident_type=body.incident_type,
        status=IncidentStatus.OPEN,
        severity=body.severity,
        location_description=body.location_description,
        zone_id=body.zone_id,
        description=body.description,
        created_at=now,
        updated_at=now,
    )


@router.get(
    "/{venue_id}",
    response_model=list[IncidentResponse],
    summary="List active incidents for a venue",
)
async def list_incidents(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> list[IncidentResponse]:
    """Returns all OPEN and RESPONDING incidents. Requires operator role."""
    raw = await _db.get_active_incidents(venue_id)
    return [_to_response(r) for r in raw]


@router.get(
    "/{venue_id}/{incident_id}",
    response_model=IncidentResponse,
    summary="Get a specific incident",
)
async def get_incident(
    venue_id: str = Path(...),
    incident_id: str = Path(...),
    fan: FanProfile = Depends(get_current_fan),
) -> IncidentResponse:
    doc = await _db.get_incident(venue_id, incident_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Incident not found.")

    # Non-operators can only see their own reported incidents
    if fan.role.value in ("anonymous_fan", "registered_fan"):
        if doc.get("reported_by_fan_id") != fan.fan_id:
            raise HTTPException(status_code=403, detail="Not authorised.")

    return _to_response(doc)


@router.patch(
    "/{venue_id}/{incident_id}",
    response_model=IncidentResponse,
    summary="Update incident status (operator only)",
)
async def update_incident(
    body: IncidentUpdate,
    venue_id: str = Path(...),
    incident_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> IncidentResponse:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No updates provided.")

    await _db.update_incident(venue_id, incident_id, updates)
    doc = await _db.get_incident(venue_id, incident_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return _to_response(doc)


@router.get(
    "/{venue_id}/stats/summary",
    summary="Incident statistics for a venue/match",
)
async def incident_stats(
    venue_id: str = Path(...),
    match_id: str | None = Query(None),
    fan: FanProfile = Depends(require_operator),
) -> dict:
    try:
        return _bq.get_incident_stats(venue_id, match_id)
    except Exception as exc:
        log.warning("Incident stats query failed: %s", exc)
        return {"rows": []}


def _to_response(doc: dict) -> IncidentResponse:
    return IncidentResponse(
        incident_id=doc.get("incident_id", ""),
        venue_id=doc.get("venue_id", ""),
        incident_type=doc.get("incident_type", "OTHER"),
        status=doc.get("status", IncidentStatus.OPEN),
        severity=doc.get("severity", AlertSeverity.HIGH),
        location_description=doc.get("location_description", ""),
        zone_id=doc.get("zone_id"),
        description=doc.get("description", ""),
        created_at=doc.get("created_at", datetime.utcnow()),
        updated_at=doc.get("updated_at", datetime.utcnow()),
        responding_team=doc.get("responding_team"),
        ai_summary=doc.get("ai_summary"),
    )
