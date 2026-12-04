"""
StadiumIQ — Crowd Intelligence Agent
Real-time crowd monitoring, flow prediction, congestion detection,
crush risk assessment, and proactive fan rerouting.
"""
from __future__ import annotations
import logging
from datetime import datetime

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.models.schemas import FruinLevel
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
_db = FirestoreService()


FRUIN_THRESHOLDS = {
    FruinLevel.A: (0.0, 0.3),
    FruinLevel.B: (0.3, 0.7),
    FruinLevel.C: (0.7, 1.1),
    FruinLevel.D: (1.1, 1.4),
    FruinLevel.E: (1.4, 2.0),
    FruinLevel.F: (2.0, float("inf")),
}

FRUIN_ACTIONS = {
    FruinLevel.D: "activate_rerouting",
    FruinLevel.E: "emergency_rerouting_plus_security",
    FruinLevel.F: "evacuate_zone",
}


class CrowdIntelligenceAgent(BaseAgent):
    temperature = 0.15

    @property
    def system_prompt(self) -> str:
        return """You are the Crowd Intelligence Agent for StadiumIQ.
You are responsible for the safe flow of fans across all zones in the venue.

RESPONSIBILITIES:
- Monitor zone density every 30 seconds; flag Level D+ zones immediately
- Predict bottleneck formation 30–90 minutes ahead
- Generate rerouting plans for ARIA push notifications and digital signage
- Calculate crush risk using Fruin Level of Service model
- Coordinate with Security Agent when crowd anomalies are detected

FRUIN LEVELS:
A (<0.3 p/m²): Free flow | B (0.3–0.7): Restricted | C (0.7–1.1): Constrained
D (1.1–1.4): Uncomfortable → reroute | E (1.4–2.0): Dangerous → emergency reroute
F (>2.0): CRITICAL → evacuate

REROUTING MESSAGE FORMAT (for fan notifications):
"[Venue] update: [Zone X] is getting busy. For a quicker route,
head to [Alternative Y] — just [distance] away with [time] min wait."
Keep messages friendly and calm. Never use words like 'dangerous' or 'crush'."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = self._build_crowd_prompt(message, context)
        reply = await self._generate(prompt)
        return AgentResult(reply=reply, sources=["crowd_analytics"])

    @staticmethod
    def classify_fruin(density: float) -> FruinLevel:
        for level, (low, high) in FRUIN_THRESHOLDS.items():
            if low <= density < high:
                return level
        return FruinLevel.F

    async def evaluate_zone(self, venue_id: str, zone_id: str, density: float) -> dict:
        """Evaluate a zone and return recommended action."""
        level = self.classify_fruin(density)
        action = FRUIN_ACTIONS.get(level, "monitor")

        result = {
            "zone_id": zone_id,
            "density": density,
            "fruin_level": level,
            "action": action,
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Publish alerts for Level D+
        if level in FRUIN_ACTIONS:
            severity = "CRITICAL" if level == FruinLevel.F else "HIGH" if level == FruinLevel.E else "WARNING"
            self.publish_alert(
                venue_id=venue_id,
                alert_type="CROWD_DENSITY_ELEVATED",
                severity=severity,
                message=f"Zone {zone_id} at Fruin Level {level} ({density:.2f} p/m²). Action: {action}",
                extra={"zone_id": zone_id, "fruin_level": level.value, "density": density},
            )

        return result

    async def generate_rerouting_message(
        self,
        congested_zone: str,
        alternative_zone: str,
        distance_m: int,
        wait_minutes: float,
        venue_name: str = "Stadium",
    ) -> str:
        """Generate a fan-friendly rerouting notification via Gemini."""
        prompt = f"""Write a short, calm, helpful fan notification about crowd rerouting.

CONGESTED ZONE: {congested_zone}
ALTERNATIVE: {alternative_zone}
ALTERNATIVE DISTANCE: {distance_m}m away
ALTERNATIVE WAIT TIME: {wait_minutes} minutes
VENUE: {venue_name}

Rules:
- Maximum 3 sentences
- Friendly and calm tone
- No alarming language (no 'dangerous', 'crush', 'overcrowded')
- Include the alternative direction and distance
- End with a reassurance"""

        return await self._generate(prompt)

    async def predict_bottleneck(
        self, venue_id: str, zone_id: str, current_density: float, trend: str
    ) -> dict:
        """
        Simple linear bottleneck prediction.
        In production: Vertex AI custom prediction endpoint.
        """
        rate = {"increasing": 0.05, "stable": 0.0, "decreasing": -0.03}.get(trend, 0.0)

        forecasts = {}
        for minutes in [30, 60, 90]:
            predicted = current_density + (rate * minutes / 5)
            forecasts[minutes] = {
                "density": round(min(3.0, max(0.0, predicted)), 2),
                "fruin_level": self.classify_fruin(predicted).value,
            }

        will_reach_d = any(
            v["density"] >= 1.1 for v in forecasts.values()
        )

        return {
            "zone_id": zone_id,
            "current_density": current_density,
            "current_fruin": self.classify_fruin(current_density).value,
            "trend": trend,
            "forecasts": forecasts,
            "bottleneck_predicted": will_reach_d,
            "earliest_bottleneck_minutes": next(
                (m for m, v in forecasts.items() if v["density"] >= 1.1), None
            ),
        }

    def _build_crowd_prompt(self, message: str, context: AgentContext) -> str:
        state = context.operational_state
        return f"""VENUE: {context.venue_id}
CROWD STATUS: {state.get('crowd_status', 'unknown')}
ACTIVE REROUTING: {context.extra.get('active_rerouting_count', 0)}

QUERY: {message}

Provide a precise, actionable crowd management assessment."""
