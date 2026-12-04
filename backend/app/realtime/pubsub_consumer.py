"""
StadiumIQ — Pub/Sub Consumer
Subscribes to all incoming event topics and routes them to the
appropriate domain agents for processing.

In production this runs as a separate Cloud Run service (always-on).
In development it runs as a background task within the FastAPI app.
"""
from __future__ import annotations

import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from google.cloud import pubsub_v1

from app.agents.crowd_agent import CrowdIntelligenceAgent
from app.agents.medical_agent import MedicalAgent
from app.agents.security_agent import SecurityAgent
from app.agents.energy_agent import EnergyOptimizationAgent
from app.agents.maintenance_agent import MaintenanceAgent
from app.config import get_settings
from app.services.firestore_service import FirestoreService
from app.services.pubsub_service import PubSubService

log = logging.getLogger(__name__)
settings = get_settings()

# Alert rules engine thresholds
DENSITY_ALERT_THRESHOLD = 1.1   # Fruin Level D
DENSITY_CRITICAL_THRESHOLD = 1.4  # Fruin Level E
QUEUE_WARN_MINUTES = 20.0
QUEUE_CRITICAL_MINUTES = 35.0


class PubSubConsumer:
    """
    Subscribes to Pub/Sub topics and dispatches events to domain agents.
    Applies the alert rules engine to detect threshold violations.
    """

    def __init__(self):
        self._subscriber = pubsub_v1.SubscriberClient()
        self._db = FirestoreService()
        self._ps = PubSubService()
        self._project = settings.google_cloud_project

        # Agent instances (shared per consumer process)
        self._crowd_agent = CrowdIntelligenceAgent()
        self._medical_agent = MedicalAgent()
        self._security_agent = SecurityAgent()
        self._energy_agent = EnergyOptimizationAgent()
        self._maintenance_agent = MaintenanceAgent()

        self._executor = ThreadPoolExecutor(max_workers=4)
        self._running = False

    def _subscription_path(self, topic: str) -> str:
        return self._subscriber.subscription_path(
            self._project, f"{topic}-sub"
        )

    # ── Crowd density consumer ────────────────────────────────────────────────

    async def process_crowd_event(self, event: dict) -> None:
        """Process a crowd density reading from IoT sensors."""
        venue_id = event.get("venue_id", "")
        zone_id = event.get("zone_id", "")
        density = float(event.get("density_per_sqm", 0))

        # Update Firestore
        await self._db.update_zone_density(venue_id, zone_id, {
            "zone_id": zone_id,
            "density_per_sqm": density,
            "fruin_level": event.get("fruin_level", "A"),
            "people_count": event.get("net_occupancy", 0),
            "updated_at": __import__("datetime").datetime.utcnow(),
        })

        # Evaluate zone via Crowd Agent (fires alerts if Level D+)
        if density >= DENSITY_ALERT_THRESHOLD:
            result = await self._crowd_agent.evaluate_zone(venue_id, zone_id, density)
            log.info("Crowd alert: zone=%s  level=%s  action=%s",
                     zone_id, result["fruin_level"], result["action"])

    # ── Ticket scan consumer ──────────────────────────────────────────────────

    async def process_ticket_scan(self, event: dict) -> None:
        """Process a gate ticket scan event."""
        venue_id = event.get("venue_id", "")
        gate_id = event.get("gate_id", "")
        queue_est = float(event.get("queue_length_estimate", 0))
        scans_per_min = float(event.get("scans_per_minute", 1))

        wait_minutes = queue_est / max(scans_per_min, 1)

        # Update gate queue status in operational state
        await self._db.update_operational_state(venue_id, {
            f"gate_queues.{gate_id}": {
                "gate_name": f"Gate {gate_id.split('_')[-1]}",
                "queue_length": int(queue_est),
                "wait_minutes": round(wait_minutes, 1),
                "scans_per_minute": scans_per_min,
                "is_open": True,
                "predicted_wait_30min": round(wait_minutes * 1.1, 1),
            }
        })

        # Publish alert if queue is excessive
        if wait_minutes >= QUEUE_CRITICAL_MINUTES:
            self._ps.publish_agent_alert(
                venue_id=venue_id,
                alert_type="GATE_QUEUE_EXCESSIVE",
                severity="CRITICAL",
                message=f"Gate {gate_id} queue at {wait_minutes:.0f} minutes. Immediate action required.",
                source_agent="ticket_scan_consumer",
                extra={"gate_id": gate_id, "wait_minutes": wait_minutes},
            )
        elif wait_minutes >= QUEUE_WARN_MINUTES:
            self._ps.publish_agent_alert(
                venue_id=venue_id,
                alert_type="GATE_QUEUE_EXCESSIVE",
                severity="WARNING",
                message=f"Gate {gate_id} queue at {wait_minutes:.0f} minutes.",
                source_agent="ticket_scan_consumer",
                extra={"gate_id": gate_id, "wait_minutes": wait_minutes},
            )

    # ── Agent alert consumer ──────────────────────────────────────────────────

    async def process_agent_alert(self, event: dict) -> None:
        """Receive alerts from domain agents and store in Firestore."""
        venue_id = event.get("venue_id", "")
        if not venue_id:
            return

        await self._db.create_alert(venue_id, {
            "venue_id": venue_id,
            "severity": event.get("severity", "INFO"),
            "alert_type": event.get("alert_type", "UNKNOWN"),
            "title": event.get("alert_type", "Alert").replace("_", " ").title(),
            "message": event.get("message", ""),
            "zone_id": event.get("zone_id"),
        })

        log.info(
            "Alert stored: venue=%s  type=%s  severity=%s",
            venue_id, event.get("alert_type"), event.get("severity"),
        )

    # ── Match event consumer ──────────────────────────────────────────────────

    async def process_match_event(self, event: dict) -> None:
        """Update live match state in Firestore from FIFA Data API feed."""
        venue_id = event.get("venue_id", "")
        if not venue_id:
            return
        await self._db.update_match(venue_id, event)
        log.debug("Match event processed: %s", event.get("event_type"))

    # ── Pull-based polling (development mode) ────────────────────────────────

    async def poll_simulation_data(self, venue_id: str, interval: float = 30.0) -> None:
        """
        In development: poll the IoT simulator directly instead of Pub/Sub.
        Runs as a background asyncio task.
        """
        from app.realtime.iot_simulator import IoTSimulator
        simulator = IoTSimulator(venue_id=venue_id, speed=2.0)
        log.info("Starting IoT simulation loop for venue=%s", venue_id)

        while True:
            try:
                # Process crowd events
                crowd_events = simulator.generate_crowd_events()
                for event in crowd_events:
                    await self.process_crowd_event(event)

                # Process a ticket scan
                scan = simulator.generate_ticket_scan()
                await self.process_ticket_scan(scan)

                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                log.info("Simulation polling stopped.")
                break
            except Exception as exc:
                log.error("Simulation poll error: %s", exc)
                await asyncio.sleep(5)

    # ── Pub/Sub streaming pull (production mode) ─────────────────────────────

    def start_streaming_pull(self, topic: str, handler: Callable) -> None:
        """Start a streaming Pub/Sub pull subscription in a background thread."""
        sub_path = self._subscription_path(topic)

        def callback(message: pubsub_v1.types.PubsubMessage):
            try:
                data = json.loads(message.data.decode("utf-8"))
                # Run async handler in the event loop
                loop = asyncio.new_event_loop()
                loop.run_until_complete(handler(data))
                loop.close()
                message.ack()
            except Exception as exc:
                log.error("Message processing error (topic=%s): %s", topic, exc)
                message.nack()

        streaming_pull_future = self._subscriber.subscribe(sub_path, callback=callback)
        log.info("Streaming pull started for subscription: %s", sub_path)

        try:
            streaming_pull_future.result()
        except Exception as exc:
            log.error("Streaming pull error: %s", exc)
            streaming_pull_future.cancel()
