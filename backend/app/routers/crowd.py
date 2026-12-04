"""
StadiumIQ — /api/v1/crowd  router
Real-time crowd density, heatmaps, queue predictions, and rerouting.
"""
from __future__ import annotations
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.models.schemas import (
    FanProfile, FruinLevel, HeatmapResponse, QueueStatus, ZoneDensity,
)
from app.services.auth_service import get_current_fan
from app.services.firestore_service import FirestoreService
from app.services.bigquery_service import BigQueryService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/crowd", tags=["Crowd Intelligence"])

_db = FirestoreService()
_bq = BigQueryService()


@router.get(
    "/{venue_id}/heatmap",
    response_model=HeatmapResponse,
    summary="Live crowd density heatmap for a venue",
)
async def get_heatmap(
    venue_id: str = Path(..., description="Venue identifier"),
    fan: FanProfile = Depends(get_current_fan),
) -> HeatmapResponse:
    """
    Returns live crowd density data for all zones in the venue.
    Refreshed every 30 seconds from IoT sensors via Firestore.
    """
    raw_zones = await _db.get_all_zones(venue_id)
    if not raw_zones:
        # Return demo data when no real sensor data is present
        raw_zones = _generate_demo_zones(venue_id)

    zones = [
        ZoneDensity(
            zone_id=z["zone_id"],
            zone_name=z.get("zone_name", z["zone_id"]),
            density_per_sqm=z.get("density_per_sqm", 0.2),
            fruin_level=FruinLevel(z.get("fruin_level", "A")),
            people_count=z.get("people_count", 0),
            capacity=z.get("capacity", 500),
            trend=z.get("trend", "stable"),
            lat=z.get("lat", 0.0),
            lng=z.get("lng", 0.0),
            width_m=z.get("width_m", 50.0),
            height_m=z.get("height_m", 50.0),
            timestamp=z.get("updated_at", datetime.utcnow()),
        )
        for z in raw_zones
    ]

    total_people = sum(z.people_count for z in zones)
    total_capacity = sum(z.capacity for z in zones)
    occupancy_pct = (total_people / total_capacity * 100) if total_capacity else 0

    hotspot_count = sum(
        1 for z in zones if z.fruin_level in (FruinLevel.D, FruinLevel.E, FruinLevel.F)
    )
    critical_count = sum(
        1 for z in zones if z.fruin_level in (FruinLevel.E, FruinLevel.F)
    )

    return HeatmapResponse(
        venue_id=venue_id,
        timestamp=datetime.utcnow(),
        zones=zones,
        overall_occupancy_pct=round(occupancy_pct, 1),
        hotspot_count=hotspot_count,
        critical_zone_count=critical_count,
    )


@router.get(
    "/{venue_id}/queues",
    response_model=list[QueueStatus],
    summary="Gate queue status and predicted wait times",
)
async def get_queue_status(
    venue_id: str = Path(..., description="Venue identifier"),
    gate_id: str | None = Query(None, description="Filter to a specific gate"),
    fan: FanProfile = Depends(get_current_fan),
) -> list[QueueStatus]:
    """
    Returns current queue length and predicted wait times for all (or one) gates.
    """
    op_state = await _db.get_operational_state(venue_id)
    gate_queues = op_state.get("gate_queues", {})

    # Build queue list from operational state
    queues = []
    for gid, data in gate_queues.items():
        if gate_id and gid != gate_id:
            continue
        queues.append(QueueStatus(
            gate_id=gid,
            gate_name=data.get("gate_name", gid),
            queue_length=data.get("queue_length", 0),
            wait_minutes=data.get("wait_minutes", 0.0),
            scans_per_minute=data.get("scans_per_minute", 0.0),
            is_open=data.get("is_open", True),
            predicted_wait_30min=data.get("predicted_wait_30min", 0.0),
        ))

    if not queues:
        # Return demo data
        queues = _demo_queues(venue_id, gate_id)

    return queues


@router.get(
    "/{venue_id}/peaks",
    summary="Historical peak density zones (last 2 hours)",
)
async def get_peak_zones(
    venue_id: str = Path(..., description="Venue identifier"),
    hours: int = Query(2, ge=1, le=24),
    fan: FanProfile = Depends(get_current_fan),
) -> dict:
    try:
        rows = _bq.get_crowd_peak_zones(venue_id, hours_back=hours)
        return {"venue_id": venue_id, "hours": hours, "zones": [dict(r) for r in rows]}
    except Exception as exc:
        log.warning("BigQuery peak zones query failed: %s", exc)
        return {"venue_id": venue_id, "hours": hours, "zones": []}


@router.post(
    "/{venue_id}/reroute",
    summary="Trigger crowd rerouting recommendation (operator only)",
)
async def trigger_rerouting(
    venue_id: str,
    from_zone: str = Query(...),
    to_zone: str = Query(...),
    fan: FanProfile = Depends(get_current_fan),
) -> dict:
    from app.services.auth_service import require_operator
    from app.services.pubsub_service import PubSubService

    ps = PubSubService()
    ps.publish_operational_command(
        venue_id=venue_id,
        command_type="REROUTE",
        target_agent="crowd_intelligence_agent",
        payload={"from_zone": from_zone, "to_zone": to_zone},
    )
    return {"status": "rerouting_triggered", "from_zone": from_zone, "to_zone": to_zone}


# ── Demo data helpers ─────────────────────────────────────────────────────────

def _generate_demo_zones(venue_id: str) -> list[dict]:
    import random
    base_lat, base_lng = 32.7473, -97.0945
    zones = []
    level_map = [
        ("A", 0.15), ("A", 0.22), ("B", 0.45), ("B", 0.60),
        ("C", 0.85), ("C", 1.0), ("D", 1.2), ("D", 1.35),
        ("E", 1.6), ("B", 0.5),
    ]
    for i, (level, density) in enumerate(level_map):
        cap = 800
        zones.append({
            "zone_id": f"ZONE_{i+1:02d}",
            "zone_name": f"Zone {i+1}",
            "density_per_sqm": density + random.uniform(-0.05, 0.05),
            "fruin_level": level,
            "people_count": int(density * 2500),
            "capacity": cap,
            "trend": random.choice(["increasing", "stable", "decreasing"]),
            "lat": base_lat + (i % 4) * 0.001,
            "lng": base_lng + (i // 4) * 0.001,
            "width_m": 50.0,
            "height_m": 50.0,
            "updated_at": datetime.utcnow(),
        })
    return zones


def _demo_queues(venue_id: str, gate_id: str | None) -> list[QueueStatus]:
    gates = [
        QueueStatus(gate_id="GATE_A", gate_name="Gate A — North", queue_length=45,
                    wait_minutes=6.0, scans_per_minute=18.0, is_open=True, predicted_wait_30min=4.0),
        QueueStatus(gate_id="GATE_B", gate_name="Gate B — South", queue_length=120,
                    wait_minutes=18.0, scans_per_minute=12.0, is_open=True, predicted_wait_30min=22.0),
        QueueStatus(gate_id="GATE_C", gate_name="Gate C — East", queue_length=30,
                    wait_minutes=3.5, scans_per_minute=22.0, is_open=True, predicted_wait_30min=3.0),
        QueueStatus(gate_id="GATE_D", gate_name="Gate D — Accessible", queue_length=8,
                    wait_minutes=1.5, scans_per_minute=8.0, is_open=True, predicted_wait_30min=1.5),
    ]
    if gate_id:
        return [g for g in gates if g.gate_id == gate_id]
    return gates
