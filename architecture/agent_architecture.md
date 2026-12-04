# StadiumIQ — Agent Architecture

## Overview

The StadiumIQ multi-agent system uses a **hub-and-spoke topology with event-driven collaboration**, implemented on Google Agent Development Kit (ADK) and LangGraph, hosted on Cloud Run.

---

## Full Agent Collaboration Map

```
╔══════════════════════════════════════════════════════════════════════════════════╗
║                    STADIUMIQ MULTI-AGENT ARCHITECTURE                          ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  EXTERNAL DATA SOURCES              STADIUMIQ AGENTS              CONSUMERS     ║
║  ─────────────────────              ────────────────              ─────────     ║
║                                                                                  ║
║  📡 IoT Sensors ──────────────→  ┌─────────────────────┐                        ║
║  📹 CCTV Feeds  ──────────────→  │  CROWD INTELLIGENCE │──→ 🗺️  Heatmaps        ║
║  🎫 Ticket Scanners ──────────→  │       AGENT         │──→ 📲 Fan Rerouting    ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  🔐 Access Control ───────────→  ┌──────────▼──────────┐                        ║
║  📹 CCTV Behavioral ──────────→  │    SECURITY AGENT   │──→ 👮 Staff Dispatch   ║
║  📱 Social Signals ───────────→  │                     │──→ 🚨 Threat Briefs    ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  🌡️  Weather API ──────────────→  ┌──────────▼──────────┐                        ║
║  🏥 Hospital APIs ─────────────→  │   MEDICAL AGENT     │──→ 🚑 Ambulance Route ║
║  🍺 Concession Data ──────────→  │                     │──→ 💊 Staff Pre-pos.   ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  🅿️  Parking Sensors ──────────→  ┌──────────▼──────────┐                        ║
║  📍 GPS (opt-in) ──────────────→  │   PARKING AGENT     │──→ 📲 Parking Guide   ║
║                                  │                     │──→ 💰 Dynamic Pricing  ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  🚆 Transit APIs ──────────────→  ┌──────────▼──────────┐                        ║
║  🚦 Traffic APIs ──────────────→  │  TRANSPORTATION     │──→ 🚌 Shuttle Dispatch ║
║  🚗 Ride-share APIs ──────────→  │      AGENT          │──→ 📲 Departure Plans  ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  ⚡ Smart Meters ─────────────→  ┌──────────▼──────────┐                        ║
║  ☀️  Solar Output ─────────────→  │  ENERGY AGENT       │──→ 🌡️  HVAC Control    ║
║  💨 HVAC Sensors ──────────────→  │                     │──→ 💡 Smart Lighting  ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  🔧 Equipment IoT ─────────────→  ┌──────────▼──────────┐                        ║
║  📊 Maintenance History ──────→  │  MAINTENANCE AGENT  │──→ 📋 Work Orders      ║
║                                  │                     │──→ 👷 Tech Dispatch    ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║  ♻️  Waste Sensors ────────────→  ┌──────────▼──────────┐                        ║
║  💧 Water Meters ──────────────→  │ SUSTAINABILITY AGENT│──→ 📊 Carbon Reports  ║
║  🔋 Renewable Data ───────────→  │                     │──→ 🌍 Public Score     ║
║                                  └──────────┬──────────┘                        ║
║                                             │                                   ║
║                         ╔═══════════════════▼════════════════════╗               ║
║                         ║   TOURNAMENT OPERATIONS AGENT         ║               ║
║                         ║        (Master Orchestrator)          ║               ║
║                         ║                                       ║               ║
║                         ║  • Cross-domain event synthesis       ║               ║
║                         ║  • Executive AI briefings             ║               ║
║                         ║  • Multi-agent incident coordination  ║               ║
║                         ║  • All-venues status monitoring       ║               ║
║                         ╚═══════════════════════════════════════╝               ║
║                                             │                                   ║
║                         ┌───────────────────▼──────────────────┐                ║
║                         │          FAN ASSISTANT (ARIA)        │                ║
║                         │  (Receives synthesized context from  │                ║
║                         │   all agents to enrich fan responses)│                ║
║                         └──────────────────────────────────────┘                ║
║                                             │                                   ║
║                           ┌─────────────────▼─────────────────┐                 ║
║                           │  5.2M FANS  |  10,000 OPERATORS   │                 ║
║                           └───────────────────────────────────┘                 ║
╚══════════════════════════════════════════════════════════════════════════════════╝
```

---

## Message Flow: Pub/Sub Topic Design

| Topic | Publishers | Subscribers |
|---|---|---|
| `crowd-density-events` | IoT ingestion pipeline | Crowd Intelligence Agent, Security Agent |
| `cctv-anomaly-alerts` | Vision AI pipeline | Security Agent, Medical Agent |
| `ticket-scan-events` | Gate scanner API | Crowd Intelligence Agent, Security Agent |
| `parking-sensor-events` | Parking IoT pipeline | Parking Agent |
| `transit-load-events` | Transit API poller | Transportation Agent |
| `energy-telemetry` | Smart meter pipeline | Energy Optimization Agent |
| `equipment-telemetry` | Equipment IoT pipeline | Maintenance Agent |
| `weather-updates` | Weather API poller | Medical Agent, Energy Agent, Crowd Agent |
| `agent-alerts` | All domain agents | Tournament Operations Agent |
| `operational-commands` | Tournament Operations Agent | All domain agents |
| `fan-assistant-context` | All domain agents | Fan Assistant (ARIA) |
| `emergency-broadcasts` | Tournament Operations Agent | All agents + ARIA + Signage |
| `match-events` | FIFA Data API | ARIA, Tournament Ops Agent |

---

## LangGraph State Machine (Tournament Ops Agent)

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, List, Annotated
import operator

class TournamentState(TypedDict):
    active_incidents: Annotated[List[dict], operator.add]
    venue_risk_levels: dict
    crowd_status: dict
    transport_status: dict
    energy_status: dict
    agent_alerts: Annotated[List[dict], operator.add]
    executive_brief: str
    last_brief_timestamp: str
    
def ingest_events(state: TournamentState) -> TournamentState:
    """Pull latest events from all agent Pub/Sub subscriptions"""
    ...

def triage_incidents(state: TournamentState) -> TournamentState:
    """Classify each new alert: INFO / WARNING / CRITICAL / EMERGENCY"""
    ...

def route_to_agents(state: TournamentState) -> TournamentState:
    """For CRITICAL/EMERGENCY: dispatch tasks to relevant domain agents"""
    ...

def synthesize_response(state: TournamentState) -> TournamentState:
    """Gemini generates unified action plan for cross-domain incidents"""
    ...

def notify_stakeholders(state: TournamentState) -> TournamentState:
    """Push to executive dashboard + relevant team channels"""
    ...

def generate_executive_brief(state: TournamentState) -> TournamentState:
    """Every 15 minutes: Gemini generates executive operational brief"""
    ...

def log_and_learn(state: TournamentState) -> TournamentState:
    """Write incident data and agent decisions to BigQuery for analysis"""
    ...

def should_brief(state: TournamentState) -> str:
    """Determine if executive brief should be generated now"""
    minutes_since_last = get_minutes_since(state["last_brief_timestamp"])
    if minutes_since_last >= 15:
        return "generate_brief"
    return "log_only"

# Build graph
graph = StateGraph(TournamentState)
graph.add_node("ingest_events", ingest_events)
graph.add_node("triage_incidents", triage_incidents)
graph.add_node("route_to_agents", route_to_agents)
graph.add_node("synthesize_response", synthesize_response)
graph.add_node("notify_stakeholders", notify_stakeholders)
graph.add_node("generate_executive_brief", generate_executive_brief)
graph.add_node("log_and_learn", log_and_learn)

graph.set_entry_point("ingest_events")
graph.add_edge("ingest_events", "triage_incidents")
graph.add_conditional_edges(
    "triage_incidents",
    lambda s: "critical" if any(i["severity"] in ["CRITICAL","EMERGENCY"] 
                                for i in s["agent_alerts"]) else "normal",
    {
        "critical": "route_to_agents",
        "normal": "log_and_learn"
    }
)
graph.add_edge("route_to_agents", "synthesize_response")
graph.add_edge("synthesize_response", "notify_stakeholders")
graph.add_conditional_edges("notify_stakeholders", should_brief, {
    "generate_brief": "generate_executive_brief",
    "log_only": "log_and_learn"
})
graph.add_edge("generate_executive_brief", "log_and_learn")
graph.add_edge("log_and_learn", END)

app = graph.compile()
```

---

## Agent Hosting: Cloud Run Services

| Service Name | Replicas (match day) | CPU | Memory | Concurrency |
|---|---|---|---|---|
| `aria-fan-agent` | 200–2000 (auto-scale) | 2 vCPU | 4 GB | 80 |
| `security-agent` | 5–20 | 4 vCPU | 8 GB | 20 |
| `medical-agent` | 3–10 | 2 vCPU | 4 GB | 20 |
| `crowd-intelligence-agent` | 5–20 | 4 vCPU | 8 GB | 10 |
| `parking-agent` | 3–10 | 2 vCPU | 4 GB | 20 |
| `transportation-agent` | 3–10 | 2 vCPU | 4 GB | 20 |
| `energy-agent` | 2–5 | 2 vCPU | 4 GB | 10 |
| `maintenance-agent` | 2–5 | 2 vCPU | 4 GB | 10 |
| `sustainability-agent` | 2–5 | 2 vCPU | 4 GB | 10 |
| `tournament-ops-agent` | 5–15 | 8 vCPU | 16 GB | 5 |

ARIA scales to 2,000 Cloud Run instances during peak entry periods (90 minutes pre-kickoff),
serving up to 160,000 concurrent fan conversations across a single venue.
