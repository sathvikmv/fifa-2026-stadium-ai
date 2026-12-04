"""
StadiumIQ — /api/v1/parking  router
Real-time parking availability and recommendations.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Path, Query

from app.models.schemas import FanProfile, ParkingLot, ParkingRecommendation
from app.services.auth_service import get_current_fan
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/parking", tags=["Parking"])

_db = FirestoreService()


@router.get(
    "/{venue_id}",
    response_model=list[ParkingLot],
    summary="Real-time parking lot availability",
)
async def get_parking(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(get_current_fan),
) -> list[ParkingLot]:
    raw_lots = await _db.get_parking_lots(venue_id)
    if raw_lots:
        return [_to_lot(l) for l in raw_lots]
    return _demo_lots(venue_id)


@router.get(
    "/{venue_id}/recommend",
    response_model=ParkingRecommendation,
    summary="AI parking recommendation based on fan seat and needs",
)
async def recommend_parking(
    venue_id: str = Path(...),
    section: str | None = Query(None),
    accessible: bool = Query(False),
    ev_charging: bool = Query(False),
    fan: FanProfile = Depends(get_current_fan),
) -> ParkingRecommendation:
    """
    Ranks parking lots using a scoring model:
    availability (40%) + proximity to gate (30%) + exit clearance (20%) + accessibility (10%)
    """
    raw_lots = await _db.get_parking_lots(venue_id) or []
    lots = [_to_lot(l) for l in raw_lots] if raw_lots else _demo_lots(venue_id)

    # Filter by requirements
    if accessible:
        lots = [l for l in lots if l.accessible_spaces_available > 0]
    if ev_charging:
        lots = [l for l in lots if l.ev_chargers_available > 0]

    # Score each lot
    def score(lot: ParkingLot) -> float:
        avail_score = max(0, 1 - lot.occupancy_pct / 100) * 0.4
        proximity_score = max(0, 1 - lot.walking_minutes_to_gate / 20) * 0.3
        clearance_score = 0.2  # placeholder — real model uses post-match traffic data
        access_score = (0.1 if lot.accessible_spaces_available > 0 else 0)
        return avail_score + proximity_score + clearance_score + access_score

    ranked = sorted(lots, key=score, reverse=True)

    reason = (
        f"Lot {ranked[0].lot_name} is recommended: "
        f"{ranked[0].available_spaces} spaces available, "
        f"{ranked[0].walking_minutes_to_gate:.0f} min walk to your gate."
    )

    return ParkingRecommendation(
        ranked_lots=ranked[:3],
        recommendation_reason=reason,
        predicted_clearance_minutes=25.0,
    )


# ── Helpers ────────────────────────────────────────────────────────────────────

def _to_lot(d: dict) -> ParkingLot:
    return ParkingLot(
        lot_id=d.get("lot_id", ""),
        lot_name=d.get("lot_name", ""),
        venue_id=d.get("venue_id", ""),
        total_spaces=d.get("total_spaces", 1000),
        occupied_spaces=d.get("occupied_spaces", 0),
        available_spaces=d.get("available_spaces", 1000),
        occupancy_pct=d.get("occupancy_pct", 0.0),
        accessible_spaces_available=d.get("accessible_spaces_available", 0),
        ev_chargers_available=d.get("ev_chargers_available", 0),
        walking_minutes_to_gate=d.get("walking_minutes_to_gate", 5.0),
        current_entry_rate=d.get("current_entry_rate", 0),
        estimated_full_time=d.get("estimated_full_time"),
        price_per_day=d.get("price_per_day"),
        lat=d.get("lat", 0.0),
        lng=d.get("lng", 0.0),
    )


def _demo_lots(venue_id: str) -> list[ParkingLot]:
    now = datetime.utcnow()
    return [
        ParkingLot(lot_id="LOT_A", lot_name="Lot A — North (Premium)", venue_id=venue_id,
                   total_spaces=800, occupied_spaces=712, available_spaces=88,
                   occupancy_pct=89.0, accessible_spaces_available=6,
                   ev_chargers_available=12, walking_minutes_to_gate=5.0,
                   current_entry_rate=4, estimated_full_time=now + timedelta(minutes=22),
                   price_per_day=45.0, lat=32.749, lng=-97.094),
        ParkingLot(lot_id="LOT_B", lot_name="Lot B — East", venue_id=venue_id,
                   total_spaces=1200, occupied_spaces=684, available_spaces=516,
                   occupancy_pct=57.0, accessible_spaces_available=14,
                   ev_chargers_available=8, walking_minutes_to_gate=9.0,
                   current_entry_rate=11, price_per_day=30.0, lat=32.748, lng=-97.092),
        ParkingLot(lot_id="LOT_C", lot_name="Lot C — South (Budget)", venue_id=venue_id,
                   total_spaces=2000, occupied_spaces=890, available_spaces=1110,
                   occupancy_pct=44.5, accessible_spaces_available=20,
                   ev_chargers_available=4, walking_minutes_to_gate=14.0,
                   current_entry_rate=18, price_per_day=20.0, lat=32.745, lng=-97.095),
        ParkingLot(lot_id="LOT_D", lot_name="Lot D — Accessible Only", venue_id=venue_id,
                   total_spaces=120, occupied_spaces=48, available_spaces=72,
                   occupancy_pct=40.0, accessible_spaces_available=72,
                   ev_chargers_available=6, walking_minutes_to_gate=3.0,
                   current_entry_rate=2, price_per_day=0.0, lat=32.747, lng=-97.096),
    ]
