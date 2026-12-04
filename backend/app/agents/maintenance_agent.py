"""
StadiumIQ — Maintenance Agent
Predictive equipment monitoring, fault detection, autonomous work order generation,
and maintenance crew coordination.
"""
from __future__ import annotations
import logging
from datetime import datetime

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.services.firestore_service import FirestoreService

log = logging.getLogger(__name__)
_db = FirestoreService()


# Simple anomaly thresholds per sensor type
ANOMALY_THRESHOLDS = {
    "temperature_c": {"min": -10, "max": 85, "critical": 95},
    "vibration_mm_s": {"warn": 2.5, "critical": 5.0},
    "current_draw_a": {"warn_factor": 1.3, "critical_factor": 1.6},  # × nominal
    "cycle_count": {},  # handled by age model
}


class MaintenanceAgent(BaseAgent):
    temperature = 0.15

    @property
    def system_prompt(self) -> str:
        return """You are the Maintenance Intelligence Agent for StadiumIQ.
You monitor all venue equipment and ensure operational reliability.

RESPONSIBILITIES:
- Detect anomalies in IoT sensor telemetry
- Predict failures before they impact fans
- Generate clear, actionable work orders for technicians
- Prioritise by safety criticality and fan impact
- Schedule maintenance during low-traffic windows

WORK ORDER FORMAT:
Asset: [name] ([ID]) at [precise location with landmark]
Issue: [specific problem description]
Evidence: [sensor readings that indicate the issue]
Predicted failure window: [time range]
Action required: [specific repair steps]
Parts needed: [part names and quantities]
Estimated time: [minutes]
Priority: [SAFETY CRITICAL / HIGH / MEDIUM / LOW]

Write for technicians — clear, specific, no jargon. Include exact locations."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = self._build_maintenance_prompt(message, context)
        reply = await self._generate(prompt)
        return AgentResult(reply=reply, sources=["maintenance_history"])

    async def analyse_asset_telemetry(self, asset: dict) -> dict:
        """
        Analyse an asset's telemetry readings and return anomaly assessment.
        Uses rule-based detection + calls Gemini for the narrative.
        """
        asset_id = asset.get("asset_id", "UNKNOWN")
        asset_type = asset.get("asset_type", "generic")
        readings = asset.get("readings", {})
        history = asset.get("anomaly_history", [])

        anomalies = []
        severity = "NONE"

        # Temperature check
        temp = readings.get("temperature_c")
        if temp is not None:
            t = ANOMALY_THRESHOLDS["temperature_c"]
            if temp >= t["critical"]:
                anomalies.append(f"CRITICAL temp: {temp}°C (threshold {t['critical']}°C)")
                severity = "CRITICAL"
            elif temp >= t["max"]:
                anomalies.append(f"High temp: {temp}°C (max {t['max']}°C)")
                severity = severity or "HIGH"

        # Vibration check
        vib = readings.get("vibration_mm_s")
        if vib is not None:
            t = ANOMALY_THRESHOLDS["vibration_mm_s"]
            if vib >= t["critical"]:
                anomalies.append(f"CRITICAL vibration: {vib} mm/s")
                severity = "CRITICAL"
            elif vib >= t["warn"]:
                anomalies.append(f"Elevated vibration: {vib} mm/s")
                severity = severity or "HIGH"

        # Estimate failure probability from anomaly count + history
        failure_prob = min(0.95, len(anomalies) * 0.2 + len(history) * 0.05)

        result = {
            "asset_id": asset_id,
            "asset_type": asset_type,
            "location": asset.get("location", "Unknown"),
            "anomalies": anomalies,
            "severity": severity,
            "failure_probability_4h": round(failure_prob, 2),
            "is_safety_critical": asset.get("is_safety_critical", False),
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Auto-generate work order if failure probability > 0.7
        if failure_prob > 0.7:
            result["work_order"] = await self.generate_work_order(asset, anomalies)

        return result

    async def generate_work_order(self, asset: dict, anomalies: list[str]) -> str:
        """Generate a natural-language work order via Gemini."""
        prompt = f"""Generate a maintenance work order for the following equipment issue.

ASSET: {asset.get('asset_name', asset.get('asset_id'))} ({asset.get('asset_id')})
TYPE: {asset.get('asset_type', 'equipment')}
LOCATION: {asset.get('location', 'venue floor')}
IS SAFETY CRITICAL: {asset.get('is_safety_critical', False)}

DETECTED ANOMALIES:
{chr(10).join(f'- {a}' for a in anomalies) or '- Multiple sensor deviations'}

RECENT READINGS:
{asset.get('readings', {})}

MAINTENANCE HISTORY: {asset.get('last_maintenance', 'unknown')}

Write a clear work order for a maintenance technician. Include:
1. Precise location with a landmark reference
2. Specific problem description
3. Required parts (realistic part names)
4. Step-by-step repair procedure
5. Estimated time
6. Priority level (justify it)

Keep it practical and specific."""

        return await self._generate(prompt)

    def _build_maintenance_prompt(self, message: str, context: AgentContext) -> str:
        return f"""VENUE: {context.venue_id}
ASSETS WITH ANOMALIES: {context.extra.get('anomaly_count', 0)}
OPEN WORK ORDERS: {context.extra.get('open_work_orders', 0)}

QUERY: {message}

Provide a specific, actionable maintenance assessment."""
