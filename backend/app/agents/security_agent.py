"""
StadiumIQ — Security Agent
Real-time threat intelligence, CCTV anomaly triage, risk scoring,
and security staff coordination.
"""
from __future__ import annotations
import logging
from datetime import datetime

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.config import get_settings
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
settings = get_settings()
_db = FirestoreService()


class SecurityAgent(BaseAgent):
    temperature = 0.1   # Strictly factual for security outputs

    @property
    def system_prompt(self) -> str:
        return """You are the Security Intelligence Agent for StadiumIQ.
Your role is to protect fans and staff through proactive threat detection and rapid response coordination.

RESPONSIBILITIES:
- Analyse incoming crowd and CCTV anomaly data
- Score zone security risk levels (NORMAL / ELEVATED / HIGH / CRITICAL)
- Generate concise, factual threat briefs for security commanders
- Recommend staff deployment based on risk distribution
- Coordinate with Medical Agent when incidents involve potential injuries

OUTPUT FORMAT for threat briefs:
Observation → Assessment → Recommendation

TONE: Professional, precise, factual. No speculation. No hedging.
For CRITICAL threats: be direct and actionable.
Always include specific zone IDs, timestamps, and recommended team sizes."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = self._build_security_prompt(message, context)
        reply = await self._generate(prompt)
        return AgentResult(reply=reply, sources=["security_sops", "venue_maps"])

    async def generate_threat_brief(self, venue_id: str, incidents: list[dict]) -> str:
        """Generate an AI-powered threat brief for the security commander."""
        incident_summary = "\n".join([
            f"- {i.get('incident_type')}: {i.get('description', '')} at {i.get('location_description', '')}"
            for i in incidents[:10]
        ]) or "No active incidents."

        prompt = f"""Generate a concise security threat brief for venue {venue_id}.

ACTIVE INCIDENTS:
{incident_summary}

Time: {datetime.utcnow().isoformat()}Z

Format:
THREAT LEVEL: [NORMAL/ELEVATED/HIGH/CRITICAL]
SUMMARY: [2-sentence summary]
KEY CONCERNS:
- [concern 1]
- [concern 2]
RECOMMENDATIONS:
- [action 1]
- [action 2]"""

        return await self._generate(prompt)

    async def score_zone_risk(self, zone_id: str, density: float, anomalies: list[str]) -> dict:
        """Return a risk score and level for a given zone."""
        # Rule-based scoring with AI narrative
        risk_score = 0.0
        if density >= 1.4:
            risk_score += 0.5
        elif density >= 1.1:
            risk_score += 0.3
        elif density >= 0.7:
            risk_score += 0.1

        risk_score += len(anomalies) * 0.15
        risk_score = min(1.0, risk_score)

        if risk_score >= 0.8:
            level = "CRITICAL"
        elif risk_score >= 0.6:
            level = "HIGH"
        elif risk_score >= 0.3:
            level = "ELEVATED"
        else:
            level = "NORMAL"

        return {"zone_id": zone_id, "risk_score": round(risk_score, 2), "risk_level": level}

    def _build_security_prompt(self, message: str, context: AgentContext) -> str:
        state = context.operational_state
        return f"""VENUE: {context.venue_id}
ACTIVE INCIDENTS: {state.get('active_incident_count', 0)}
OVERALL STATUS: {state.get('overall_status', 'NOMINAL')}

QUERY: {message}

Provide a precise, actionable security assessment."""
