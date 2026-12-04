"""
StadiumIQ — Cloud Pub/Sub Service
Handles publishing events to all Pub/Sub topics.
"""
from __future__ import annotations
import json
import logging
from datetime import datetime
from functools import lru_cache

from google.cloud import pubsub_v1

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


@lru_cache
def get_publisher() -> pubsub_v1.PublisherClient:
    return pubsub_v1.PublisherClient()


class PubSubService:
    """Publish events to Pub/Sub topics."""

    def __init__(self):
        self.publisher = get_publisher()
        self.project = settings.google_cloud_project

    def _topic_path(self, topic_name: str) -> str:
        return self.publisher.topic_path(self.project, topic_name)

    def _publish(self, topic_name: str, data: dict, **attributes: str) -> str | None:
        """Serialize and publish a message. Returns message ID on success."""
        try:
            payload = json.dumps(data, default=str).encode("utf-8")
            topic_path = self._topic_path(topic_name)
            future = self.publisher.publish(topic_path, payload, **attributes)
            msg_id = future.result(timeout=5)
            log.debug("Published to %s → msg_id=%s", topic_name, msg_id)
            return msg_id
        except Exception as exc:
            log.error("Failed to publish to %s: %s", topic_name, exc)
            return None

    # ── Domain-specific publish helpers ──────────────────────────────────────

    def publish_agent_alert(
        self,
        venue_id: str,
        alert_type: str,
        severity: str,
        message: str,
        source_agent: str,
        extra: dict | None = None,
    ) -> str | None:
        return self._publish(
            settings.pubsub_agent_alerts_topic,
            {
                "venue_id": venue_id,
                "alert_type": alert_type,
                "severity": severity,
                "message": message,
                "source_agent": source_agent,
                "timestamp": datetime.utcnow().isoformat(),
                **(extra or {}),
            },
            venue_id=venue_id,
            severity=severity,
        )

    def publish_emergency_broadcast(
        self,
        venue_id: str,
        incident_id: str,
        message: str,
        affected_zones: list[str],
    ) -> str | None:
        return self._publish(
            settings.pubsub_emergency_topic,
            {
                "venue_id": venue_id,
                "incident_id": incident_id,
                "message": message,
                "affected_zones": affected_zones,
                "timestamp": datetime.utcnow().isoformat(),
            },
            venue_id=venue_id,
            priority="EMERGENCY",
        )

    def publish_operational_command(
        self,
        venue_id: str,
        command_type: str,
        target_agent: str,
        payload: dict,
    ) -> str | None:
        return self._publish(
            settings.pubsub_commands_topic,
            {
                "venue_id": venue_id,
                "command_type": command_type,
                "target_agent": target_agent,
                "payload": payload,
                "timestamp": datetime.utcnow().isoformat(),
            },
            target_agent=target_agent,
        )

    def publish_crowd_event(self, events: list[dict]) -> None:
        for event in events:
            self._publish(settings.pubsub_iot_topic, event,
                          venue_id=event.get("venue_id", ""),
                          sensor_type="crowd_counter")

    def publish_ticket_scan(self, event: dict) -> None:
        self._publish(settings.pubsub_ticket_topic, event,
                      venue_id=event.get("venue_id", ""),
                      gate_id=event.get("gate_id", ""))
