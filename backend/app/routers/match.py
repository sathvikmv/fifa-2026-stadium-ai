"""
StadiumIQ — /api/v1/match  router
Live match data, schedule, and weather conditions.
"""
from __future__ import annotations
import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.config import get_settings
from app.models.schemas import FanProfile, MatchInfo, MatchEvent, WeatherConditions
from app.services.auth_service import get_current_fan
from app.services.firestore_service import FirestoreService
from app.services.weather_service import get_weather

log = logging.getLogger(__name__)
router = APIRouter(prefix="/match", tags=["Match & Weather"])
settings = get_settings()

_db = FirestoreService()


@router.get(
    "/{venue_id}/current",
    response_model=MatchInfo,
    summary="Live match data for the current match at a venue",
)
async def get_current_match(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(get_current_fan),
) -> MatchInfo:
    """
    Returns live match state from Firestore (synced from FIFA Data API via Pub/Sub).
    Falls back to demo data when no live match is configured.
    """
    data = await _db.get_live_match(venue_id)
    if data:
        return MatchInfo(
            match_id=data.get("match_id", ""),
            venue_id=venue_id,
            home_team=data.get("home_team", "Team A"),
            away_team=data.get("away_team", "Team B"),
            home_score=data.get("home_score", 0),
            away_score=data.get("away_score", 0),
            status=data.get("status", "scheduled"),
            minute=data.get("minute"),
            kickoff_time=data.get("kickoff_time", datetime.utcnow()),
            events=[
                MatchEvent(**e) for e in data.get("events", [])
            ],
            attendance=data.get("attendance"),
        )

    # Demo match
    return _demo_match(venue_id)


@router.get(
    "/{venue_id}/weather",
    response_model=WeatherConditions,
    summary="Current weather conditions at venue",
)
async def get_venue_weather(
    venue_id: str = Path(...),
    fan: FanProfile = Depends(get_current_fan),
) -> WeatherConditions:
    return await get_weather(venue_id)


@router.get(
    "/schedule",
    summary="Full tournament match schedule",
)
async def get_schedule(
    venue_id: str | None = Query(None, description="Filter by venue"),
    team: str | None = Query(None, description="Filter by team name"),
    fan: FanProfile = Depends(get_current_fan),
) -> dict:
    """Returns the FIFA 2026 tournament schedule (from RAG corpus / static data)."""
    # In production this reads from the tournament-regulations Vertex AI Search corpus.
    # For now we return a structured demo schedule.
    schedule = _demo_schedule()
    if venue_id:
        schedule = [m for m in schedule if m["venue_id"] == venue_id]
    if team:
        schedule = [
            m for m in schedule
            if team.lower() in m["home_team"].lower() or team.lower() in m["away_team"].lower()
        ]
    return {"matches": schedule, "total": len(schedule)}


# ── Demo data ──────────────────────────────────────────────────────────────────

def _demo_match(venue_id: str) -> MatchInfo:
    return MatchInfo(
        match_id="MATCH_2026_GRP_001",
        venue_id=venue_id,
        home_team="Brazil",
        away_team="Mexico",
        home_score=2,
        away_score=1,
        status="live",
        minute=67,
        kickoff_time=datetime(2026, 6, 14, 19, 0, tzinfo=timezone.utc),
        events=[
            MatchEvent(event_id="EVT001", minute=23, event_type="goal",
                       team="Brazil", player_name="Vinícius Jr.",
                       description="Vinícius Jr. opens the scoring with a left-foot finish."),
            MatchEvent(event_id="EVT002", minute=41, event_type="goal",
                       team="Mexico", player_name="Raúl Jiménez",
                       description="Jiménez equalises from the penalty spot."),
            MatchEvent(event_id="EVT003", minute=58, event_type="goal",
                       team="Brazil", player_name="Rodrygo",
                       description="Rodrygo puts Brazil back in front with a header."),
        ],
        attendance=67240,
    )


def _demo_schedule() -> list[dict]:
    return [
        {
            "match_id": "MATCH_2026_GRP_001", "venue_id": "dallas_att",
            "home_team": "Brazil", "away_team": "Mexico",
            "kickoff_utc": "2026-06-14T19:00:00Z", "stage": "Group Stage",
            "group": "C", "match_number": 1,
        },
        {
            "match_id": "MATCH_2026_GRP_002", "venue_id": "new_york_metlife",
            "home_team": "USA", "away_team": "England",
            "kickoff_utc": "2026-06-15T17:00:00Z", "stage": "Group Stage",
            "group": "B", "match_number": 2,
        },
        {
            "match_id": "MATCH_2026_GRP_003", "venue_id": "los_angeles_sofi",
            "home_team": "Argentina", "away_team": "Canada",
            "kickoff_utc": "2026-06-15T21:00:00Z", "stage": "Group Stage",
            "group": "A", "match_number": 3,
        },
    ]
