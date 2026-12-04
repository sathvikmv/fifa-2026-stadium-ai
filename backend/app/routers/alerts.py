"""
StadiumIQ — /api/v1/alerts  router
Active alert management and acknowledgement.
"""
from __future__ import annotations
import logging

from fastapi import APIRouter, Depends, Path

from app.models.schemas import ActiveAlert, AlertAcknowledge, AlertSeverity, FanProfile
from app.services.auth_service import get_current_fan, require_operator
from app.services.firestore_service import FirestoreService
from datetime import datetime

log = logging.getLogger(__name__)
router = APIRouter(prefix="/alerts", tags=["Alerts"])

_db = FirestoreService()


@router.get(
    "/{venue_id}",
    response_model=list[ActiveAlert],
    summary="Get all unacknowledged alerts for a venue (operator)",
)
async def get_alerts(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> list[ActiveAlert]:
    raw = await _db.get_active_alerts(venue_id)
    if raw:
        return [_to_alert(a) for a in raw]
    return _demo_alerts(venue_id)


@router.patch(
    "/{venue_id}/{alert_id}/acknowledge",
    summary="Acknowledge an alert (operator)",
)
async def acknowledge_alert(
    body: AlertAcknowledge,
    venue_id: str = Path(...),
    alert_id: str = Path(...),
    fan: FanProfile = Depends(require_operator),
) -> dict:
    await _db.acknowledge_alert(venue_id, alert_id, body.acknowledged_by)
    return {"status": "acknowledged", "alert_id": alert_id}


def _to_alert(d: dict) -> ActiveAlert:
    return ActiveAlert(
        alert_id=d.get("alert_id", ""),
        venue_id=d.get("venue_id", ""),
        severity=d.get("severity", AlertSeverity.WARNING),
        alert_type=d.get("alert_type", ""),
        title=d.get("title", ""),
        message=d.get("message", ""),
        zone_id=d.get("zone_id"),
        created_at=d.get("created_at", datetime.utcnow()),
        acknowledged=d.get("acknowledged", False),
        acknowledged_by=d.get("acknowledged_by"),
    )


def _demo_alerts(venue_id: str) -> list[ActiveAlert]:
    now = datetime.utcnow()
    return [
        ActiveAlert(alert_id="ALT001", venue_id=venue_id,
                    severity=AlertSeverity.WARNING,
                    alert_type="GATE_QUEUE_EXCESSIVE",
                    title="Gate B Queue — 18 min wait",
                    message="Gate B queue has 120 fans with an 18-minute wait. Consider opening overflow lane.",
                    zone_id="GATE_B", created_at=now, acknowledged=False),
        ActiveAlert(alert_id="ALT002", venue_id=venue_id,
                    severity=AlertSeverity.HIGH,
                    alert_type="CROWD_DENSITY_ELEVATED",
                    title="Zone D corridor approaching Level D",
                    message="Zone D corridor density at 1.15 p/m² (Fruin Level D). Rerouting recommended.",
                    zone_id="ZONE_07", created_at=now, acknowledged=False),
        ActiveAlert(alert_id="ALT003", venue_id=venue_id,
                    severity=AlertSeverity.INFO,
                    alert_type="PARKING_LOT_FULL",
                    title="Lot A at 89% capacity",
                    message="Lot A is 89% full. Estimated to reach capacity in 22 minutes.",
                    zone_id=None, created_at=now, acknowledged=False),
    ]
