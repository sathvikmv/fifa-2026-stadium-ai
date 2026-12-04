"""
StadiumIQ — FIFA Match Data Feed Poller
Polls the FIFA Data API and syncs live match state to Firestore + Pub/Sub.
Runs on a 15-second polling cycle during active matches.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import httpx

from app.config import get_settings
from app.services.firestore_service import FirestoreService
from app.services.pubsub_service import PubSubService

log = logging.getLogger(__name__)
settings = get_settings()

_db = FirestoreService()
_ps = PubSubService()


class MatchFeedPoller:
    """Polls FIFA Data API and syncs to Firestore."""

    def __init__(self, venue_id: str, match_id: str):
        self.venue_id = venue_id
        self.match_id = match_id
        self._last_event_ids: set[str] = set()

    async def run(self, interval_seconds: float = 15.0) -> None:
        log.info("Match feed poller started: venue=%s match=%s", self.venue_id, self.match_id)
        while True:
            try:
                await self._poll()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                log.info("Match feed poller stopped.")
                break
            except Exception as exc:
                log.error("Match feed poll error: %s", exc)
                await asyncio.sleep(5)

    async def _poll(self) -> None:
        """Fetch latest match data and sync to Firestore."""
        match_data = await self._fetch_match_data()
        if match_data:
            await _db.update_match(self.venue_id, match_data)

            # Publish new events to Pub/Sub
            for event in match_data.get("events", []):
                if event["event_id"] not in self._last_event_ids:
                    self._last_event_ids.add(event["event_id"])
                    _ps._publish(settings.pubsub_match_events_topic, {
                        **event,
                        "venue_id": self.venue_id,
                        "match_id": self.match_id,
                    })

    async def _fetch_match_data(self) -> dict | None:
        """Fetch live match data from FIFA Data API."""
        if not settings.fifa_data_api_key:
            # Return demo data
            return _demo_match_data(self.venue_id, self.match_id)

        url = f"{settings.fifa_data_api_url}/matches/{self.match_id}/live"
        headers = {"X-API-Key": settings.fifa_data_api_key}

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            log.warning("FIFA API fetch failed: %s", exc)
            return _demo_match_data(self.venue_id, self.match_id)


def _demo_match_data(venue_id: str, match_id: str) -> dict:
    """Demo live match data."""
    import random
    minute = (int(datetime.utcnow().timestamp()) // 60) % 90 + 1
    return {
        "match_id": match_id,
        "venue_id": venue_id,
        "home_team": "Brazil",
        "away_team": "Mexico",
        "home_score": 2,
        "away_score": 1,
        "status": "live",
        "minute": minute,
        "kickoff_time": "2026-06-14T19:00:00Z",
        "attendance": 67240,
        "events": [
            {"event_id": "EVT001", "minute": 23, "event_type": "goal",
             "team": "Brazil", "player_name": "Vinícius Jr.",
             "description": "Vinícius Jr. opens the scoring."},
            {"event_id": "EVT002", "minute": 41, "event_type": "goal",
             "team": "Mexico", "player_name": "Raúl Jiménez",
             "description": "Jiménez equalises from the spot."},
            {"event_id": "EVT003", "minute": 58, "event_type": "goal",
             "team": "Brazil", "player_name": "Rodrygo",
             "description": "Rodrygo puts Brazil back in front."},
        ],
        "updated_at": datetime.utcnow(),
    }
