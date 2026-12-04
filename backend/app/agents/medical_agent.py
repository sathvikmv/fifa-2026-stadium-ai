"""
StadiumIQ — Medical Agent
Predictive incident prevention, triage support, ambulance routing,
and medical staff coordination.
"""
from __future__ import annotations
import logging
from datetime import datetime

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
_db = FirestoreService()


# Zone-level medical risk scoring weights
DENSITY_WEIGHT = 0.35
HEAT_WEIGHT = 0.25
ALCOHOL_WEIGHT = 0.20
HISTORY_WEIGHT = 0.20


class MedicalAgent(BaseAgent):
    temperature = 0.1

    @property
    def system_prompt(self) -> str:
        return """You are the Medical Intelligence Agent for StadiumIQ.
Your mission is to prevent medical emergencies through predictive positioning
and coordinate rapid, effective responses when incidents occur.

RESPONSIBILITIES:
- Assess medical risk per zone using density, heat, and historical data
- Pre-position staff and AED units to high-risk zones proactively
- When an incident is reported: log, dispatch, locate AED, notify hospital
- Coordinate ambulance routing with the Transportation Agent
- Generate post-match medical summaries

INCIDENT RESPONSE PROTOCOL (SBAR format):
S (Situation): What happened, where, when
B (Background): Relevant context (crowd density, weather, known conditions)
A (Assessment): Severity, likely diagnosis, immediate risk
R (Recommendation): Specific actions with priorities and ETAs

TONE: Clinical and calm for staff communications.
Fan-facing language (via ARIA) should be reassuring, not clinical."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = self._build_medical_prompt(message, context)
        reply = await self._generate(prompt)
        return AgentResult(reply=reply, sources=["medical_sops", "emergency_procedures"])

    async def calculate_zone_risk(
        self,
        venue_id: str,
        zone_id: str,
        density: float,
        heat_index_c: float,
        alcohol_sales_relative: float = 0.5,
    ) -> dict:
        """
        Calculate medical risk score for a zone (0.0 – 1.0).
        Returns score, level, and contributing factors.
        """
        density_risk = min(1.0, density / 2.0)
        heat_risk = max(0.0, (heat_index_c - 25) / 30)  # 0 at 25°C, 1.0 at 55°C
        alcohol_risk = alcohol_sales_relative
        history_risk = 0.15  # baseline historical risk (replace with BQ lookup in prod)

        score = (
            density_risk * DENSITY_WEIGHT
            + heat_risk * HEAT_WEIGHT
            + alcohol_risk * ALCOHOL_WEIGHT
            + history_risk * HISTORY_WEIGHT
        )
        score = round(min(1.0, score), 3)

        if score >= 0.75:
            level = "HIGH"
        elif score >= 0.45:
            level = "MODERATE"
        else:
            level = "LOW"

        factors = []
        if density >= 1.1:
            factors.append(f"High crowd density ({density:.1f} p/m²)")
        if heat_index_c >= 35:
            factors.append(f"Elevated heat index ({heat_index_c:.1f}°C)")
        if alcohol_sales_relative >= 0.7:
            factors.append("High alcohol consumption detected")

        return {
            "venue_id": venue_id,
            "zone_id": zone_id,
            "risk_score": score,
            "risk_level": level,
            "contributing_factors": factors,
            "recommended_staff_count": max(1, int(score * 4)),
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def generate_incident_response(
        self,
        venue_id: str,
        incident_id: str,
        description: str,
        location: str,
        crowd_density: float,
        heat_index_c: float,
    ) -> str:
        """Generate an SBAR medical response brief."""
        prompt = f"""Generate a medical incident response brief using SBAR format.

INCIDENT ID: {incident_id}
VENUE: {venue_id}
LOCATION: {location}
DESCRIPTION: {description}
CROWD DENSITY: {crowd_density} p/m²
HEAT INDEX: {heat_index_c}°C
TIME: {datetime.utcnow().strftime('%H:%M:%S')} UTC

Provide:
1. SBAR assessment
2. Immediate actions (numbered, with time targets)
3. AED/ambulance guidance
4. Staff communication summary (2 sentences)"""

        return await self._generate(prompt)

    def _build_medical_prompt(self, message: str, context: AgentContext) -> str:
        state = context.operational_state
        return f"""VENUE: {context.venue_id}
ACTIVE MEDICAL INCIDENTS: {state.get('active_incident_count', 0)}
OUTDOOR TEMP: {context.extra.get('temperature_c', '?')}°C
HEAT INDEX: {context.extra.get('heat_index_c', '?')}°C

QUERY: {message}

Respond with a precise, actionable medical assessment."""
