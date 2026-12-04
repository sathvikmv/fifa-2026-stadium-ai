"""
StadiumIQ — /api/v1/navigation  router
Indoor stadium navigation and accessibility routing.
"""
from __future__ import annotations
import logging

from fastapi import APIRouter, Depends, Path

from app.models.schemas import FanProfile, NavigationRequest, NavigationResponse, NavigationStep
from app.services.auth_service import get_current_fan

log = logging.getLogger(__name__)
router = APIRouter(prefix="/navigation", tags=["Navigation"])


@router.post(
    "/{venue_id}",
    response_model=NavigationResponse,
    summary="Get turn-by-turn indoor navigation",
)
async def navigate(
    body: NavigationRequest,
    venue_id: str = Path(...),
    fan: FanProfile = Depends(get_current_fan),
) -> NavigationResponse:
    """
    Returns step-by-step indoor navigation instructions.
    In production this queries the stadium_maps RAG corpus and Google Maps Indoor SDK.
    The demo returns a realistic sample route.
    """
    # In production: query RAG for spatial graph → compute shortest path
    # considering accessibility requirements and live crowd density.
    steps = _build_demo_route(body.from_location, body.to_location, body.accessibility_required)

    total_distance = sum(s.distance_m for s in steps)
    walk_speed_mpm = 60 if body.accessibility_required else 80  # metres per minute
    estimated_minutes = total_distance / walk_speed_mpm

    crowd_warning = None
    if not body.avoid_crowds:
        crowd_warning = None
    else:
        crowd_warning = "Route avoids Corridor B (currently at Level D density)."

    return NavigationResponse(
        venue_id=venue_id,
        from_location=body.from_location,
        to_location=body.to_location,
        steps=steps,
        total_distance_m=total_distance,
        estimated_minutes=round(estimated_minutes, 1),
        crowd_warning=crowd_warning,
    )


def _build_demo_route(
    from_loc: str,
    to_loc: str,
    accessible: bool,
) -> list[NavigationStep]:
    steps = [
        NavigationStep(
            step_number=1,
            instruction=f"From {from_loc}, head through the main concourse heading north.",
            distance_m=45.0,
            landmark="Look for the large FIFA 2026 banner on your left.",
        ),
        NavigationStep(
            step_number=2,
            instruction="Take the escalator (or accessible lift on your right) up to Level 2.",
            distance_m=12.0,
            landmark="Escalator bank near Concession Stand 8.",
            accessibility_note="Lift E-4 is 8m to your right — operational." if accessible else None,
        ),
        NavigationStep(
            step_number=3,
            instruction="At the top of the escalator, turn left and follow the green signs for Sections 200–250.",
            distance_m=60.0,
            landmark="Pass Restroom Block R-7 on your right.",
        ),
        NavigationStep(
            step_number=4,
            instruction=f"Your destination {to_loc} is on the left. Look for the aisle number above the entrance.",
            distance_m=20.0,
            landmark="Staff steward in yellow vest at the aisle entrance.",
        ),
    ]
    return steps
