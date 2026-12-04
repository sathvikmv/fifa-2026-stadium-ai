"""
StadiumIQ — Tournament Operations Agent (Master Orchestrator)
Built with LangGraph for stateful, cyclical multi-agent coordination.

Responsibilities:
  - Ingest events from all 9 domain agents via Pub/Sub
  - Triage alerts: INFO / WARNING / HIGH / CRITICAL / EMERGENCY
  - Route to relevant domain agents for cross-domain incidents
  - Synthesise unified action plans
  - Generate executive AI briefings every 15 minutes
  - Maintain the master incident log
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from typing import Annotated, Any, TypedDict
import operator

from langgraph.graph import END, StateGraph

from app.agents.base_agent import AgentContext, AgentResult, BaseAgent
from app.agents.crowd_agent import CrowdIntelligenceAgent
from app.agents.energy_agent import EnergyOptimizationAgent
from app.agents.maintenance_agent import MaintenanceAgent
from app.agents.medical_agent import MedicalAgent
from app.agents.security_agent import SecurityAgent
from app.config import get_settings
from app.services.firestore_service import FirestoreService
from app.services.pubsub_service import PubSubService

log = logging.getLogger(__name__)
settings = get_settings()

# ── LangGraph State Definition ─────────────────────────────────────────────────

class TournamentState(TypedDict):
    """Shared state passed through every LangGraph node."""
    venue_id: str
    run_id: str
    timestamp: str

    # Accumulated lists (operator.add = append-only)
    incoming_alerts: Annotated[list[dict], operator.add]
    active_incidents: Annotated[list[dict], operator.add]
    agent_responses: Annotated[list[dict], operator.add]

    # Current-state dicts (overwrite on each update)
    venue_risk_levels: dict
    crowd_status: dict
    transport_status: dict
    energy_status: dict
    security_status: dict
    medical_status: dict

    # Outputs
    triage_results: list[dict]
    action_plan: str
    executive_brief: str
    last_brief_timestamp: str
    should_generate_brief: bool
    emergency_active: bool


# ── Orchestrator Agent ─────────────────────────────────────────────────────────

class TournamentOperationsAgent(BaseAgent):
    """Master orchestrator using LangGraph for multi-agent coordination."""

    temperature = 0.15
    max_output_tokens = 2048

    def __init__(self):
        super().__init__()
        self._db = FirestoreService()
        self._ps = PubSubService()

        # Instantiate all domain agents
        self.security = SecurityAgent()
        self.medical = MedicalAgent()
        self.crowd = CrowdIntelligenceAgent()
        self.energy = EnergyOptimizationAgent()
        self.maintenance = MaintenanceAgent()

        # Build and compile the LangGraph workflow
        self._graph = self._build_graph()
        log.info("TournamentOperationsAgent ready — LangGraph compiled.")

    @property
    def system_prompt(self) -> str:
        return """You are the Tournament Operations Agent for StadiumIQ — the master
orchestrator for FIFA World Cup 2026. You oversee all venues and all domain agents.

RESPONSIBILITIES:
- Synthesise cross-domain intelligence into unified action plans
- Generate executive briefings (15-minute cadence during active windows)
- Resolve conflicts between domain agent recommendations
- Escalate emergencies to the appropriate authorities

EXECUTIVE BRIEFING FORMAT:
STADIUMIQ EXECUTIVE BRIEF | {venue} | {time}
STATUS: [NOMINAL/ELEVATED/CRITICAL]
ATTENDANCE: {count}/{capacity} ({pct}%)

ACTIVE ALERTS ({n}):
{list}

DOMAIN SUMMARIES:
  Transport: ...
  Energy: ...
  Medical: ...
  Security: ...
  Crowd: ...

AI RECOMMENDATION:
[Specific, actionable recommendation — 2–3 sentences max]

TONE: Authoritative, precise, calm. Executives need decisions, not caveats."""

    async def respond(self, message: str, context: AgentContext, **kwargs) -> AgentResult:
        prompt = f"VENUE: {context.venue_id}\n\nQUERY: {message}\n\nProvide an executive operational assessment."
        reply = await self._generate(prompt)
        return AgentResult(reply=reply)

    # ── LangGraph Graph ────────────────────────────────────────────────────────

    def _build_graph(self) -> Any:
        """Build the LangGraph StateGraph for tournament operations."""
        workflow = StateGraph(TournamentState)

        # Add all nodes
        workflow.add_node("ingest_events",         self._node_ingest_events)
        workflow.add_node("triage_alerts",          self._node_triage_alerts)
        workflow.add_node("route_to_agents",        self._node_route_to_agents)
        workflow.add_node("synthesise_response",    self._node_synthesise_response)
        workflow.add_node("notify_stakeholders",    self._node_notify_stakeholders)
        workflow.add_node("generate_exec_brief",    self._node_generate_exec_brief)
        workflow.add_node("log_and_learn",          self._node_log_and_learn)

        # Entry point
        workflow.set_entry_point("ingest_events")

        # Linear flow: ingest → triage
        workflow.add_edge("ingest_events", "triage_alerts")

        # Conditional: critical alerts → route; otherwise → log
        workflow.add_conditional_edges(
            "triage_alerts",
            self._route_by_severity,
            {
                "critical": "route_to_agents",
                "normal":   "log_and_learn",
            }
        )

        workflow.add_edge("route_to_agents",     "synthesise_response")
        workflow.add_edge("synthesise_response", "notify_stakeholders")

        # Conditional: time for executive brief?
        workflow.add_conditional_edges(
            "notify_stakeholders",
            lambda s: "brief" if s.get("should_generate_brief") else "log",
            {
                "brief": "generate_exec_brief",
                "log":   "log_and_learn",
            }
        )
        workflow.add_edge("generate_exec_brief", "log_and_learn")
        workflow.add_edge("log_and_learn",        END)

        return workflow.compile()

    async def run_cycle(self, venue_id: str, incoming_alerts: list[dict]) -> TournamentState:
        """Execute one orchestration cycle for a venue."""
        now = datetime.utcnow().isoformat()

        initial_state = TournamentState(
            venue_id=venue_id,
            run_id=str(uuid.uuid4())[:8],
            timestamp=now,
            incoming_alerts=incoming_alerts,
            active_incidents=[],
            agent_responses=[],
            venue_risk_levels={},
            crowd_status={},
            transport_status={},
            energy_status={},
            security_status={},
            medical_status={},
            triage_results=[],
            action_plan="",
            executive_brief="",
            last_brief_timestamp=now,
            should_generate_brief=False,
            emergency_active=False,
        )

        result = await asyncio.get_event_loop().run_in_executor(
            None, lambda: self._graph.invoke(initial_state)
        )
        return result

    # ── Graph Node Implementations ─────────────────────────────────────────────

    def _node_ingest_events(self, state: TournamentState) -> dict:
        """Pull latest events from Firestore operational state."""
        log.debug("Orchestrator: ingesting events for venue=%s", state["venue_id"])
        return {}  # incoming_alerts already populated in initial state

    def _node_triage_alerts(self, state: TournamentState) -> dict:
        """Classify each alert by severity."""
        triage_results = []
        emergency_active = False

        for alert in state.get("incoming_alerts", []):
            severity = alert.get("severity", "INFO")
            is_critical = severity in ("CRITICAL", "EMERGENCY", "HIGH")

            if severity == "EMERGENCY":
                emergency_active = True

            triage_results.append({
                **alert,
                "triage_category": "critical" if is_critical else "normal",
                "triaged_at": datetime.utcnow().isoformat(),
            })

        log.debug("Triaged %d alerts — %d critical",
                  len(triage_results),
                  sum(1 for t in triage_results if t["triage_category"] == "critical"))

        return {
            "triage_results": triage_results,
            "emergency_active": emergency_active,
        }

    def _route_by_severity(self, state: TournamentState) -> str:
        """Routing function: critical alerts go to agent routing, others just log."""
        critical_count = sum(
            1 for t in state.get("triage_results", [])
            if t.get("triage_category") == "critical"
        )
        return "critical" if critical_count > 0 else "normal"

    def _node_route_to_agents(self, state: TournamentState) -> dict:
        """Determine which domain agents need to respond to each critical alert."""
        routing_map = {
            "CROWD_DENSITY_ELEVATED": ["crowd_intelligence", "security"],
            "MEDICAL_EMERGENCY":      ["medical", "security", "transportation"],
            "SECURITY_EMERGENCY":     ["security", "medical", "crowd_intelligence"],
            "EQUIPMENT_FAILURE":      ["maintenance"],
            "GATE_QUEUE_EXCESSIVE":   ["crowd_intelligence", "fan_assistant"],
            "HEAT_STRESS_RISK":       ["medical", "energy"],
            "FIRE":                   ["security", "medical", "crowd_intelligence"],
        }

        agent_tasks = {}
        for alert in state["triage_results"]:
            if alert.get("triage_category") != "critical":
                continue
            alert_type = alert.get("alert_type", "UNKNOWN")
            agents = routing_map.get(alert_type, ["tournament_ops"])
            for agent in agents:
                agent_tasks.setdefault(agent, []).append(alert)

        log.info("Routing to agents: %s", list(agent_tasks.keys()))
        return {"agent_responses": [{"routing": agent_tasks}]}

    def _node_synthesise_response(self, state: TournamentState) -> dict:
        """Use Gemini to synthesise a unified action plan from agent responses."""
        critical_alerts = [
            t for t in state.get("triage_results", [])
            if t.get("triage_category") == "critical"
        ]

        if not critical_alerts:
            return {"action_plan": "No critical alerts — normal monitoring."}

        alert_descriptions = "\n".join([
            f"- [{a['severity']}] {a.get('alert_type')}: {a.get('message', '')}"
            for a in critical_alerts[:5]
        ])

        prompt = f"""As the Tournament Operations Agent, synthesise a unified action plan.

VENUE: {state['venue_id']}
TIME: {state['timestamp']}

CRITICAL ALERTS:
{alert_descriptions}

Provide:
1. Immediate actions (next 5 minutes) — numbered, specific, assigned to named teams
2. Short-term actions (next 30 minutes)
3. Any cross-domain coordination needed

Be decisive. No hedging."""

        # Synchronous Gemini call (we're inside a thread pool executor context)
        try:
            response = self.model.generate_content(prompt)
            action_plan = response.text
        except Exception as exc:
            log.error("Orchestrator synthesis failed: %s", exc)
            action_plan = f"Manual review required for {len(critical_alerts)} critical alerts."

        return {"action_plan": action_plan}

    def _node_notify_stakeholders(self, state: TournamentState) -> dict:
        """Push action plan to Firestore and Pub/Sub for downstream consumption."""
        if state.get("action_plan"):
            try:
                # Async write via sync Pub/Sub publish
                self._ps.publish_operational_command(
                    venue_id=state["venue_id"],
                    command_type="ACTION_PLAN",
                    target_agent="all",
                    payload={"action_plan": state["action_plan"], "run_id": state["run_id"]},
                )
            except Exception as exc:
                log.error("Failed to notify stakeholders: %s", exc)

        # Check if it's time to generate an executive brief (every 15 minutes)
        should_brief = False
        try:
            last = datetime.fromisoformat(state.get("last_brief_timestamp", "2000-01-01"))
            should_brief = (datetime.utcnow() - last) >= timedelta(minutes=15)
        except Exception:
            should_brief = True

        return {"should_generate_brief": should_brief}

    def _node_generate_exec_brief(self, state: TournamentState) -> dict:
        """Generate the 15-minute executive AI brief."""
        alert_list = "\n".join([
            f"  ⚠️  {a.get('title', a.get('alert_type'))}: {a.get('message', '')[:80]}"
            for a in state.get("incoming_alerts", [])[:5]
        ]) or "  No active alerts."

        prompt = f"""Generate an executive operational brief.

VENUE: {state['venue_id']}
TIME: {state['timestamp']}
EMERGENCY ACTIVE: {state.get('emergency_active', False)}

ACTIVE ALERTS:
{alert_list}

ACTION PLAN SUMMARY:
{state.get('action_plan', 'No critical actions required.')[:300]}

Format the brief exactly as:
STADIUMIQ EXECUTIVE BRIEF | [venue] | [time]
STATUS: [NOMINAL/ELEVATED/CRITICAL]

ACTIVE ALERTS ([n]):
[list]

DOMAIN SUMMARIES:
  Security: [1 line]
  Medical: [1 line]
  Crowd: [1 line]
  Energy: [1 line]
  Transport: [1 line]

AI RECOMMENDATION:
[2–3 specific, actionable sentences]

Next brief in 15 minutes."""

        try:
            response = self.model.generate_content(prompt)
            brief = response.text
        except Exception as exc:
            log.error("Executive brief generation failed: %s", exc)
            brief = f"Brief generation failed at {state['timestamp']}. Manual review required."

        log.info("Executive brief generated for venue=%s", state["venue_id"])
        return {
            "executive_brief": brief,
            "last_brief_timestamp": datetime.utcnow().isoformat(),
        }

    def _node_log_and_learn(self, state: TournamentState) -> dict:
        """Write cycle data to Firestore for audit and model improvement."""
        try:
            # Fire-and-forget — write brief and action plan to Firestore
            if state.get("executive_brief"):
                import asyncio as _asyncio
                loop = _asyncio.new_event_loop()
                loop.run_until_complete(
                    self._db.update_operational_state(state["venue_id"], {
                        "last_executive_brief": state["executive_brief"],
                        "last_brief_timestamp": state.get("last_brief_timestamp"),
                        "last_action_plan": state.get("action_plan"),
                    })
                )
                loop.close()
        except Exception as exc:
            log.debug("Log-and-learn write skipped: %s", exc)

        log.debug("Orchestrator cycle complete  run_id=%s", state.get("run_id"))
        return {}

    # ── Public API ─────────────────────────────────────────────────────────────

    async def get_executive_brief(self, venue_id: str) -> str:
        """Return the latest executive brief from Firestore."""
        try:
            state = await self._db.get_operational_state(venue_id)
            return state.get("last_executive_brief", "No brief available yet.")
        except Exception:
            return "Brief unavailable — system initialising."

    async def process_emergency(self, venue_id: str, incident: dict) -> str:
        """Immediately process an emergency — bypass the 15-minute brief cycle."""
        alerts = [{
            "severity": "EMERGENCY",
            "alert_type": incident.get("incident_type", "EMERGENCY"),
            "message": incident.get("description", "Emergency declared"),
            "zone_id": incident.get("zone_id"),
            "venue_id": venue_id,
        }]
        result = await self.run_cycle(venue_id, alerts)
        return result.get("action_plan", "Emergency response initiated.")
