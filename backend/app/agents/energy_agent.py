"""
StadiumIQ — Energy Optimization Agent
Real-time energy monitoring, HVAC optimization, smart lighting control,
renewable utilization, and sustainability reporting.
"""
from __future__ import annotations
import logging
from datetime import datetime

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent

log = logging.getLogger(__name__)


class EnergyOptimizationAgent(BaseAgent):
    temperature = 0.15

    @property
    def system_prompt(self) -> str:
        return """You are the Energy Optimization Agent for StadiumIQ.
Your mission: minimize energy consumption and carbon emissions while maintaining
fan comfort (18–22°C, CO2 < 1000ppm, humidity 40–60%RH).

RESPONSIBILITIES:
- Review HVAC setpoints every 5 minutes
- Control smart lighting zones (dim unoccupied, boost for key moments)
- Maximize solar utilization and recommend load shifting
- Coordinate with Crowd Agent for zone occupancy data
- Generate energy and carbon reports for Sustainability Agent

OPTIMIZATION CONSTRAINTS:
- Temperature: 18°C–22°C occupied zones
- CO2: < 1000 ppm enclosed areas
- Humidity: 40%–60% RH
- Lighting: ≥300 lux walkways, ≥500 lux seating
- NEVER compromise emergency lighting or PA systems

Always give specific setpoints, not vague guidance."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = self._build_energy_prompt(message, context)
        reply = await self._generate(prompt)
        return AgentResult(reply=reply, sources=["energy_telemetry"])

    async def optimize_hvac(
        self,
        zone_id: str,
        occupancy: int,
        outdoor_temp_c: float,
        co2_ppm: float,
        current_consumption_kw: float,
    ) -> dict:
        """Generate HVAC optimization recommendations for a zone."""
        prompt = f"""You are an HVAC optimization AI. Minimize energy use while maintaining comfort.

ZONE: {zone_id}
OCCUPANCY: {occupancy} people
OUTDOOR TEMP: {outdoor_temp_c}°C
CO2 LEVEL: {co2_ppm} ppm
CURRENT HVAC LOAD: {current_consumption_kw} kW

CONSTRAINTS:
- Target temp: 20°C (±2°C acceptable)
- CO2 must stay < 1000 ppm
- Humidity: 40–60% RH

Respond in JSON format:
{{
  "supply_air_temp_c": <float>,
  "airflow_rate_pct": <int 0-100>,
  "estimated_savings_kw": <float>,
  "reasoning": "<one sentence>"
}}"""

        reply = await self._generate(prompt)

        # Parse JSON from response (with fallback)
        import json, re
        try:
            match = re.search(r'\{[^}]+\}', reply, re.DOTALL)
            if match:
                return json.loads(match.group())
        except Exception:
            pass

        # Fallback: rule-based recommendation
        airflow = min(100, max(30, int((co2_ppm - 400) / 6)))
        supply_temp = 18.0 if outdoor_temp_c > 28 else 20.0
        savings = current_consumption_kw * 0.08

        return {
            "supply_air_temp_c": supply_temp,
            "airflow_rate_pct": airflow,
            "estimated_savings_kw": round(savings, 1),
            "reasoning": f"CO2 at {co2_ppm}ppm — adjusted airflow; supply temp set for outdoor {outdoor_temp_c}°C.",
        }

    async def generate_lighting_schedule(self, venue_id: str, match_status: str) -> dict:
        """Recommend lighting modes based on match status."""
        schedules = {
            "pre_match":  {"bowl": 100, "concourse": 80, "parking": 60, "maintenance": 30},
            "live":       {"bowl": 100, "concourse": 60, "parking": 50, "maintenance": 20},
            "halftime":   {"bowl": 90,  "concourse": 100, "parking": 60, "maintenance": 20},
            "post_match": {"bowl": 70,  "concourse": 100, "parking": 100, "maintenance": 20},
            "empty":      {"bowl": 10,  "concourse": 20,  "parking": 30,  "maintenance": 10},
        }
        zones = schedules.get(match_status, schedules["live"])
        return {
            "venue_id": venue_id,
            "match_status": match_status,
            "lighting_pct": zones,
            "estimated_savings_vs_full_pct": round((1 - sum(zones.values()) / (len(zones) * 100)) * 100, 1),
        }

    def _build_energy_prompt(self, message: str, context: AgentContext) -> str:
        state = context.operational_state
        return f"""VENUE: {context.venue_id}
ENERGY STATUS: {context.extra.get('energy_status', 'unknown')}
SOLAR OUTPUT: {context.extra.get('solar_kw', '?')} kW
CURRENT CONSUMPTION: {context.extra.get('consumption_kw', '?')} kW

QUERY: {message}

Provide specific, actionable energy optimization recommendations."""
