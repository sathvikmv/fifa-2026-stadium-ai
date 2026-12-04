"""
StadiumIQ — Firestore Service
Centralises all Firestore read/write operations.
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime
from functools import lru_cache
from typing import Any

from google.cloud import firestore
from google.cloud.firestore_v1.async_client import AsyncClient

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


@lru_cache
def get_firestore_client() -> AsyncClient:
    return firestore.AsyncClient(
        project=settings.google_cloud_project,
        database=settings.firestore_database,
    )


class FirestoreService:
    """High-level Firestore operations for StadiumIQ."""

    def __init__(self):
        self.db = get_firestore_client()

    # ── Venue Operational State ───────────────────────────────────────────────

    async def get_operational_state(self, venue_id: str) -> dict[str, Any]:
        """Fetch the master operational state document for a venue."""
        doc = await self.db.collection("venues").document(venue_id)\
            .collection("operational_state").document("current").get()
        if doc.exists:
            return doc.to_dict()
        return self._default_operational_state(venue_id)

    async def update_operational_state(self, venue_id: str, updates: dict) -> None:
        updates["last_updated"] = datetime.utcnow()
        await self.db.collection("venues").document(venue_id)\
            .collection("operational_state").document("current").set(updates, merge=True)

    # ── Zone Density ─────────────────────────────────────────────────────────

    async def update_zone_density(self, venue_id: str, zone_id: str, data: dict) -> None:
        await self.db.collection("venues").document(venue_id)\
            .collection("zones").document(zone_id).set(data, merge=True)

    async def get_all_zones(self, venue_id: str) -> list[dict]:
        docs = await self.db.collection("venues").document(venue_id)\
            .collection("zones").get()
        return [d.to_dict() for d in docs if d.exists]

    async def get_zone(self, venue_id: str, zone_id: str) -> dict | None:
        doc = await self.db.collection("venues").document(venue_id)\
            .collection("zones").document(zone_id).get()
        return doc.to_dict() if doc.exists else None

    # ── Incidents ─────────────────────────────────────────────────────────────

    async def create_incident(self, venue_id: str, incident: dict) -> str:
        ref = self.db.collection("venues").document(venue_id)\
            .collection("incidents").document()
        incident["incident_id"] = ref.id
        incident["created_at"] = datetime.utcnow()
        incident["updated_at"] = datetime.utcnow()
        await ref.set(incident)
        log.info("Created incident %s at venue %s", ref.id, venue_id)
        return ref.id

    async def get_incident(self, venue_id: str, incident_id: str) -> dict | None:
        doc = await self.db.collection("venues").document(venue_id)\
            .collection("incidents").document(incident_id).get()
        return doc.to_dict() if doc.exists else None

    async def update_incident(self, venue_id: str, incident_id: str, updates: dict) -> None:
        updates["updated_at"] = datetime.utcnow()
        await self.db.collection("venues").document(venue_id)\
            .collection("incidents").document(incident_id).update(updates)

    async def get_active_incidents(self, venue_id: str) -> list[dict]:
        query = self.db.collection("venues").document(venue_id)\
            .collection("incidents")\
            .where("status", "in", ["OPEN", "RESPONDING"])\
            .order_by("created_at", direction=firestore.Query.DESCENDING)
        docs = await query.get()
        return [d.to_dict() for d in docs]

    # ── Parking ───────────────────────────────────────────────────────────────

    async def get_parking_lots(self, venue_id: str) -> list[dict]:
        docs = await self.db.collection("venues").document(venue_id)\
            .collection("parking").get()
        return [d.to_dict() for d in docs if d.exists]

    async def update_parking_lot(self, venue_id: str, lot_id: str, data: dict) -> None:
        data["updated_at"] = datetime.utcnow()
        await self.db.collection("venues").document(venue_id)\
            .collection("parking").document(lot_id).set(data, merge=True)

    # ── Fan Sessions ─────────────────────────────────────────────────────────

    async def get_fan_session(self, session_id: str) -> dict | None:
        doc = await self.db.collection("fan_sessions").document(session_id).get()
        return doc.to_dict() if doc.exists else None

    async def upsert_fan_session(self, session_id: str, data: dict) -> None:
        data["updated_at"] = datetime.utcnow()
        await self.db.collection("fan_sessions").document(session_id).set(data, merge=True)

    async def append_chat_message(self, session_id: str, message: dict) -> None:
        message["timestamp"] = datetime.utcnow()
        await self.db.collection("fan_sessions").document(session_id).update({
            "messages": firestore.ArrayUnion([message]),
            "updated_at": datetime.utcnow(),
        })

    # ── Alerts ────────────────────────────────────────────────────────────────

    async def create_alert(self, venue_id: str, alert: dict) -> str:
        ref = self.db.collection("venues").document(venue_id)\
            .collection("alerts").document()
        alert["alert_id"] = ref.id
        alert["created_at"] = datetime.utcnow()
        alert["acknowledged"] = False
        await ref.set(alert)
        return ref.id

    async def get_active_alerts(self, venue_id: str) -> list[dict]:
        query = self.db.collection("venues").document(venue_id)\
            .collection("alerts")\
            .where("acknowledged", "==", False)\
            .order_by("created_at", direction=firestore.Query.DESCENDING)\
            .limit(50)
        docs = await query.get()
        return [d.to_dict() for d in docs]

    async def acknowledge_alert(self, venue_id: str, alert_id: str, by: str) -> None:
        await self.db.collection("venues").document(venue_id)\
            .collection("alerts").document(alert_id).update({
                "acknowledged": True,
                "acknowledged_by": by,
                "acknowledged_at": datetime.utcnow(),
            })

    # ── Match Live Data ───────────────────────────────────────────────────────

    async def get_live_match(self, venue_id: str) -> dict | None:
        doc = await self.db.collection("venues").document(venue_id)\
            .collection("match").document("current").get()
        return doc.to_dict() if doc.exists else None

    async def update_match(self, venue_id: str, data: dict) -> None:
        data["updated_at"] = datetime.utcnow()
        await self.db.collection("venues").document(venue_id)\
            .collection("match").document("current").set(data, merge=True)

    # ── Equipment / Maintenance ───────────────────────────────────────────────

    async def update_equipment_health(self, venue_id: str, asset_id: str, data: dict) -> None:
        data["updated_at"] = datetime.utcnow()
        await self.db.collection("venues").document(venue_id)\
            .collection("equipment").document(asset_id).set(data, merge=True)

    async def get_equipment_anomalies(self, venue_id: str) -> list[dict]:
        query = self.db.collection("venues").document(venue_id)\
            .collection("equipment")\
            .where("has_anomaly", "==", True)
        docs = await query.get()
        return [d.to_dict() for d in docs]

    # ── Digital Signage ───────────────────────────────────────────────────────

    async def update_signage(self, venue_id: str, sign_id: str, message: str,
                              duration_seconds: int = 30) -> None:
        await self.db.collection("venues").document(venue_id)\
            .collection("signage").document(sign_id).set({
                "message": message,
                "duration_seconds": duration_seconds,
                "updated_at": datetime.utcnow(),
            })

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _default_operational_state(self, venue_id: str) -> dict:
        return {
            "venue_id": venue_id,
            "overall_status": "NOMINAL",
            "active_incident_count": 0,
            "open_gates": [],
            "closed_areas": [],
            "gate_queues": {},
            "elevators": {},
            "match": {"status": "scheduled", "score": "0–0"},
            "last_updated": datetime.utcnow(),
        }
