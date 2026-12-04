# Section 3 — AI Agents: Multi-Agent Collaboration Architecture

## Overview

StadiumIQ operates a **10-agent collaborative AI system** built on Google's Agent Development Kit (ADK) and LangGraph, orchestrated through Vertex AI Agent Builder. Each agent is a specialized Gemini 2.5 Pro instance with a domain-specific system prompt, dedicated tool set, and private memory — but all agents share a real-time event bus (Cloud Pub/Sub) and a common operational state store (Firestore) that enables seamless cross-agent coordination.

The architecture follows a **hub-and-spoke orchestration model**:
- The **Tournament Operations Agent** acts as the master orchestrator
- Domain agents operate autonomously within their scope
- When an event crosses domain boundaries, the orchestrator routes tasks to the relevant agents and synthesizes a unified response

---

## Agent Topology Diagram

```
                        ┌──────────────────────────────────┐
                        │   TOURNAMENT OPERATIONS AGENT    │
                        │      (Master Orchestrator)       │
                        └──────────────┬───────────────────┘
                                       │ Pub/Sub Event Bus
          ┌──────────────┬─────────────┼─────────────┬──────────────┐
          │              │             │             │              │
   ┌──────▼─────┐ ┌──────▼─────┐ ┌────▼──────┐ ┌───▼───────┐ ┌───▼──────────┐
   │    FAN     │ │  SECURITY  │ │  MEDICAL  │ │  CROWD    │ │  PARKING &   │
   │ ASSISTANT  │ │   AGENT    │ │   AGENT   │ │INTELLIGENCE│ │TRANSPORTATION│
   └──────┬─────┘ └──────┬─────┘ └────┬──────┘ └───┬───────┘ └───┬──────────┘
          │              │             │             │              │
          └──────────────┼─────────────┼─────────────┼──────────────┘
                         │  Shared Operational State (Firestore)  │
          ┌──────────────┼─────────────┼─────────────┼──────────────┐
          │              │             │             │              │
   ┌──────▼─────┐ ┌──────▼──────┐ ┌───▼───────┐ ┌──▼────────────┐ │
   │  ENERGY    │ │ MAINTENANCE │ │SUSTAINABILITY│ │  (All agents  │ │
   │OPTIMIZATION│ │    AGENT    │ │    AGENT   │ │ read/write to │ │
   └────────────┘ └─────────────┘ └───────────┘ └───────────────┘ │
                                                                    │
                              ARIA (Fan-facing interface) ──────────┘
```

---

## Agent 1 — Fan Assistant Agent (ARIA)

### Role
Primary fan-facing interface. Handles all fan interactions: navigation, Q&A, recommendations, emergency guidance, accessibility support, and entertainment.

### Responsibilities
- Answer fan questions in real time (50+ languages)
- Provide indoor navigation to seats, facilities, exits
- Deliver personalized match-day recommendations
- Relay emergency instructions during incidents
- Collect fan feedback and sentiment signals
- Escalate unresolved queries to human staff

### Tools Available
```
- navigate(fan_id, destination) → route_instructions
- get_match_info(match_id) → live_match_data
- get_queue_status(facility_id) → wait_time_minutes
- get_concession_menu(stand_id, dietary_filters) → menu_items
- submit_feedback(fan_id, rating, comment) → confirmation
- trigger_emergency_guidance(fan_id, incident_id) → evacuation_instructions
- translate(text, target_language) → translated_text
- search_rag(query, corpus) → grounded_context
```

### System Prompt Core
```
You are ARIA, the official AI assistant for FIFA World Cup 2026 at {venue_name}.
The current time is {timestamp}. The match today is {home_team} vs {away_team},
kickoff at {kickoff_time}. The fan you are speaking with is {fan_name}, seated
in Section {section}, Row {row}, Seat {seat}. Their preferred language is
{language}. Current crowd density in their zone is {density_level}.
Always be warm, concise, and helpful. In emergencies, be calm and directive.
Ground all venue-specific answers in the RAG corpus before responding.
```

### Performance Targets
- Response latency: < 1.2s (text), < 2.0s (voice)
- Concurrent fans served: 500,000+ via Cloud Run auto-scaling
- Availability: 99.99% SLA during match windows

---

## Agent 2 — Security Agent

### Role
Real-time threat intelligence, crowd risk monitoring, access control anomaly detection, and security staff coordination.

### Responsibilities
- Monitor CCTV feeds via Gemini multimodal video analysis for behavioral anomalies
- Score crowd zones by risk level (Low / Elevated / High / Critical)
- Generate AI-powered threat briefs for security commanders
- Detect unauthorized area access from ticket scanner data
- Coordinate with Medical Agent when security incidents involve injuries
- Issue staff deployment recommendations based on crowd distribution and threat signals

### Tools Available
```
- analyze_cctv_feed(camera_id, time_window) → anomaly_report
- get_zone_risk_score(zone_id) → risk_level, contributing_factors
- flag_access_anomaly(gate_id, ticket_id) → anomaly_details
- dispatch_security_team(zone_id, team_size, priority) → dispatch_confirmation
- generate_threat_brief(venue_id, time_window) → threat_summary_markdown
- escalate_to_commander(incident_id, severity) → escalation_confirmation
- correlate_social_signals(venue_id, keywords) → social_threat_indicators
```

### Collaboration Triggers
| Trigger | Action | Collaborates With |
|---|---|---|
| Zone risk → CRITICAL | Auto-escalate to commander + dispatch teams | Tournament Ops Agent |
| Fight detected in CCTV | Alert security + pre-position medical | Medical Agent |
| Unauthorized area access | Lock zone, alert perimeter teams | Crowd Intelligence Agent |
| Social media threat keyword spike | Raise alert level, notify police liaison | Tournament Ops Agent |

### AI Capability: Behavioral Anomaly Detection
Gemini 2.5 Pro analyzes 15-second CCTV clip windows for:
- Crowd panic patterns (rapid directional scatter)
- Stationary objects in high-traffic corridors
- Person-on-ground events
- Aggressive physical interaction
- Queue-jumping or gate-rushing behavior

False positive rate target: < 2% (achieved via ensemble with IoT crowd counter data)

---

## Agent 3 — Medical Agent

### Role
Predictive medical incident prevention, real-time triage support, ambulance routing, and medical staff coordination.

### Responsibilities
- Predict medical incident likelihood by zone using crowd density + temperature + historical data
- Receive emergency reports from fans (via ARIA) or security teams
- Guide first responders to incident locations via optimal routes
- Pre-position medical staff and AED units based on predictive risk scores
- Generate post-match medical incident summary reports
- Monitor heat stress risk during outdoor queuing (weather API integration)

### Tools Available
```
- get_medical_risk_score(zone_id, conditions) → risk_score, risk_factors
- route_ambulance(incident_location, hospital_id) → optimal_route, eta
- locate_nearest_aed(incident_location) → aed_location, distance
- dispatch_medic(zone_id, incident_type, urgency) → dispatch_confirmation
- log_incident(location, type, severity, fan_id) → incident_id
- get_weather_heat_stress(venue_id) → heat_index, risk_level
- generate_medical_summary(venue_id, match_id) → summary_report
```

### Predictive Model Inputs
- Crowd density per zone (IoT sensors)
- Ambient temperature + humidity (Weather API)
- Match excitement level (derived from crowd audio decibel sensor + match event stream)
- Historical incident rate per zone per match type
- Demographics signal (family zones vs general admission)
- Alcohol sales volume by zone (concession data)

### Critical Response Protocol
When a medical emergency is reported:
1. Incident logged in < 5 seconds with GPS coordinates
2. Nearest certified first responder dispatched with turn-by-turn navigation
3. Nearest AED location sent to all responders within 50m radius
4. Ambulance route pre-cleared via Traffic Agent
5. Receiving hospital notified with preliminary incident data
6. ARIA feeds calm guidance to the reporting fan
7. Medical commander receives AI-generated triage brief in 30 seconds

---

## Agent 4 — Crowd Intelligence Agent

### Role
Real-time crowd monitoring, flow prediction, congestion detection, and proactive fan rerouting.

### Responsibilities
- Aggregate crowd density data from 2,000+ IoT sensors per venue in real time
- Generate live crowd heatmaps refreshed every 30 seconds
- Predict bottleneck formation 30–90 minutes in advance
- Issue rerouting recommendations to ARIA (fan-side) and to digital signage systems
- Model crush risk using crowd pressure simulation
- Monitor entry gate throughput and predict queue wait times

### Tools Available
```
- get_crowd_heatmap(venue_id, timestamp) → heatmap_data_geojson
- predict_bottleneck(zone_id, minutes_ahead) → congestion_probability, peak_time
- trigger_rerouting(from_zone, to_zone, fan_count_estimate) → reroute_message
- get_gate_throughput(gate_id, window_minutes) → fans_per_minute, queue_length
- calculate_crush_risk(zone_id) → pressure_score, recommended_action
- update_digital_signage(sign_id, message, duration) → confirmation
- get_entry_prediction(match_id, minutes_to_kickoff) → expected_entry_surge
```

### Heatmap Generation Pipeline
```
IoT Sensors (2,000/venue)
        ↓ (every 30s)
Cloud Pub/Sub topic: crowd-density-events
        ↓
Cloud Dataflow streaming pipeline
        ↓
Aggregation by zone_id (50m × 50m grid cells)
        ↓
BigQuery streaming insert
        ↓
Vertex AI prediction: congestion model inference
        ↓
Firestore: live heatmap document update
        ↓
Frontend: Firebase real-time listener → map re-render
```

### Crush Risk Algorithm
Uses a modified Fruin Level of Service model combined with a Vertex AI-trained gradient boosting classifier:
- **Level A** (< 0.3 p/m²): Free flow — no action
- **Level B** (0.3–0.7 p/m²): Restricted flow — monitor
- **Level C** (0.7–1.1 p/m²): Constrained — alert staff
- **Level D** (1.1–1.4 p/m²): Uncomfortable — activate rerouting
- **Level E** (1.4–2.0 p/m²): Dangerous — emergency rerouting + security deployment
- **Level F** (> 2.0 p/m²): CRITICAL — immediate evacuation of zone

---

## Agent 5 — Parking Agent

### Role
Real-time parking guidance, pre-arrival space prediction, dynamic pricing recommendations, and post-match traffic flow optimization.

### Responsibilities
- Monitor occupancy across all designated parking structures and lots (IoT parking sensors)
- Provide fans with real-time space availability and navigation to optimal lot
- Predict post-match parking lot exit times
- Recommend parking structures based on fan's seat location and mobility needs
- Coordinate with Transportation Agent for park-and-ride integration
- Generate parking revenue optimization reports for venue operators

### Tools Available
```
- get_parking_availability(venue_id) → lots[], spaces_available, occupancy_pct
- navigate_to_parking(fan_location, preferred_lot) → route_instructions
- predict_exit_time(lot_id, match_end_time) → estimated_clearance_time
- recommend_parking(fan_seat, mobility_requirements) → ranked_lot_list
- reserve_accessible_space(fan_id, lot_id) → reservation_confirmation
- update_dynamic_pricing(lot_id, price) → confirmation  [operator only]
- get_parking_revenue_report(venue_id, match_id) → revenue_summary
```

### Real-Time Data Sources
- Inductive loop sensors at lot entrances/exits (vehicle count)
- Camera-based space detection in covered structures (Google Cloud Vision API)
- License plate recognition for pre-booked spaces
- GPS telemetry from fan mobile app (opt-in) for arrival time prediction

---

## Agent 6 — Transportation Agent

### Role
Multimodal transportation coordination — public transit, ride-share, shuttle buses, pedestrian flows, and traffic signal optimization.

### Responsibilities
- Monitor real-time transit loads (metro, bus, light rail) serving each venue
- Predict overcrowding on transit lines and issue early-departure recommendations to fans
- Coordinate shuttle bus deployment with venue operators
- Provide traffic signal priority recommendations to city traffic management systems
- Issue post-match exodus strategy to fans (staggered departure by section)
- Track ride-share surge pricing and recommend optimal departure windows

### Tools Available
```
- get_transit_load(line_id, station_id) → current_load, next_train_eta
- predict_transit_surge(venue_id, event_end_time) → surge_timeline, peak_load
- recommend_departure(fan_id, destination) → optimal_departure_time, mode
- get_traffic_forecast(road_id, time_window) → congestion_level, eta
- dispatch_shuttle(origin, destination, capacity) → dispatch_confirmation
- get_rideshare_surge(pickup_zone) → surge_multiplier, wait_time
- generate_exodus_strategy(venue_id, match_id) → phased_departure_plan
```

### Post-Match Exodus Strategy
A Gemini-generated, section-by-section phased departure recommendation is pushed to all fans 15 minutes before full-time, stating:
> *"Based on current transit loads and traffic, we recommend fans in Sections 100–150 depart at 90'+5 minutes for the shortest journey. Sections 200–250 can take Gate C for the express shuttle with zero current queue. The Metro Line 2 (stadium stop) has 40% capacity available right now."*

---

## Agent 7 — Energy Optimization Agent

### Role
Real-time energy consumption monitoring, demand forecasting, smart load balancing, and sustainability reporting.

### Responsibilities
- Monitor energy consumption across all venue systems: HVAC, lighting, screens, concessions, EV charging
- Predict energy demand spikes (kickoff, halftime, post-match) and pre-optimize load
- Issue HVAC setpoint recommendations based on crowd density + weather + CO₂ sensor data
- Control smart lighting zones (dim non-occupied areas, boost fan-facing displays during key moments)
- Maximize renewable energy utilization from on-site solar panels
- Report real-time carbon intensity of each venue to the Sustainability Agent

### Tools Available
```
- get_energy_consumption(venue_id, system_type) → kWh_current, kWh_forecast
- optimize_hvac(zone_id, occupancy, outdoor_temp) → recommended_setpoints
- control_lighting(zone_id, mode, brightness_pct) → confirmation
- get_solar_output(venue_id) → kW_current, daily_total_kWh
- shift_load(system_id, defer_minutes) → load_shift_plan
- get_carbon_intensity(venue_id) → gCO2_per_kWh, source_mix
- generate_energy_report(venue_id, match_id) → energy_summary_pdf
```

### AI-Driven HVAC Optimization
Every 5 minutes, the Energy Agent runs:
```python
# Pseudocode for HVAC optimization loop
zone_occupancy = crowd_intelligence_agent.get_zone_density(zone_id)
outdoor_temp   = weather_api.get_current(venue_id)
co2_level      = iot_sensors.get_co2(zone_id)
current_kw     = energy_monitor.get_hvac_load(zone_id)

gemini_recommendation = gemini.generate({
    "system": "You are an HVAC optimization AI. Minimize energy use while maintaining
               CO2 < 1000ppm and temperature within 18-22°C comfort range.",
    "context": f"Zone {zone_id}: {zone_occupancy} people, {outdoor_temp}°C outside,
                CO2={co2_level}ppm, current HVAC load={current_kw}kW",
    "task": "Recommend new setpoints for supply air temperature and airflow rate."
})

hvac_controller.apply(zone_id, gemini_recommendation.setpoints)
```

---

## Agent 8 — Maintenance Agent

### Role
Predictive equipment monitoring, fault detection, autonomous work order generation, and maintenance crew coordination.

### Responsibilities
- Monitor IoT telemetry from 10,000+ equipment data points per venue (turnstiles, escalators, HVAC, generators, screens, PA system)
- Detect anomalous sensor readings that precede equipment failure
- Generate natural-language work orders dispatched to maintenance crew tablets
- Prioritize repairs by fan-impact and safety criticality
- Coordinate maintenance windows during low-traffic periods (e.g., between matches)
- Track Mean Time to Repair (MTTR) and flag chronic failure patterns

### Tools Available
```
- get_equipment_health(asset_id) → health_score, anomaly_flags, last_maintenance
- predict_failure(asset_id) → failure_probability, recommended_action, urgency
- create_work_order(asset_id, issue_description, priority) → work_order_id
- assign_technician(work_order_id, technician_id) → assignment_confirmation
- get_maintenance_schedule(venue_id, time_window) → scheduled_tasks[]
- escalate_critical_failure(asset_id, impact_description) → escalation_id
- generate_maintenance_report(venue_id, match_id) → mttr, incidents_summary
```

### Predictive Maintenance Model
- Input features: vibration (accelerometers), temperature, current draw, cycle count, age, historical failure logs
- Model: Isolation Forest for anomaly detection + XGBoost for failure time prediction
- Deployed on Vertex AI as a custom prediction endpoint
- Alert threshold: > 70% failure probability within 4 hours → immediate work order
- Work order text generated by Gemini: *"Turnstile T-47 at Gate B2 is showing irregular current spikes consistent with worn drive gear. Recommend inspection and gear replacement before next match. Parts: TG-Series Drive Gear (x2), Bearing Set. Estimated repair time: 45 minutes."*

---

## Agent 9 — Sustainability Agent

### Role
Carbon footprint tracking, water conservation monitoring, waste management optimization, and tournament-wide sustainability reporting.

### Responsibilities
- Aggregate energy, water, and waste data from all 16 venues in real time
- Calculate carbon footprint per match and per fan
- Generate AI-powered sustainability recommendations for operators
- Track progress against FIFA's Net Zero 2026 commitment
- Issue real-time sustainability scores visible to executives and the public
- Coordinate with Energy Agent for demand response optimization

### Tools Available
```
- get_carbon_footprint(venue_id, scope) → tCO2e_current, tCO2e_forecast
- get_water_consumption(venue_id) → liters_current, liters_per_fan
- get_waste_metrics(venue_id) → kg_waste, recycling_rate, landfill_rate
- generate_sustainability_score(venue_id, match_id) → score_0_100, breakdown
- recommend_sustainability_action(venue_id, metric) → action_list
- get_tournament_carbon_total() → tCO2e_running_total, vs_target
- generate_public_sustainability_report(tournament_id) → report_pdf
```

---

## Agent 10 — Tournament Operations Agent (Master Orchestrator)

### Role
Cross-domain intelligence synthesis, executive decision support, cross-venue coordination, and the single source of truth for tournament-wide operational status.

### Responsibilities
- Receive event streams from all 9 domain agents and synthesize into operational intelligence
- Generate executive AI briefings every 15 minutes during active match windows
- Identify cross-domain conflicts (e.g., emergency evacuation during heavy traffic) and orchestrate multi-agent responses
- Manage the master incident log across all venues
- Produce post-match operational retrospectives
- Interface directly with FIFA leadership, city governments, and law enforcement command

### Orchestration Logic (LangGraph Workflow)
```
State: tournament_operational_state {
    active_incidents: [],
    venue_risk_levels: {},
    crowd_status: {},
    transport_status: {},
    energy_status: {},
    active_alerts: []
}

Nodes:
  - IngestEvents: Consume Pub/Sub event streams from all agents
  - TriageIncidents: Classify severity (INFO / WARNING / CRITICAL / EMERGENCY)
  - RouteToAgents: Determine which agents must respond
  - SynthesizeResponse: Gemini generates unified action plan
  - NotifyStakeholders: Push to executive dashboard + relevant teams
  - LogAndLearn: Write to BigQuery for post-event analysis

Edges:
  CRITICAL or EMERGENCY → RouteToAgents (parallel, all relevant) → SynthesizeResponse
  WARNING → RouteToAgents (targeted) → SynthesizeResponse
  INFO → Log
```

### Executive AI Briefing Format (Generated every 15 min)
```
STADIUMIQ EXECUTIVE BRIEF — [VENUE] — [TIMESTAMP]
Generated by: Tournament Operations Agent (Gemini 2.5 Pro)

OPERATIONAL STATUS: NOMINAL / ELEVATED / CRITICAL
Current attendance: 67,240 / 68,000 capacity (98.9%)

ACTIVE ALERTS (2):
  ⚠️  Gate C queue: 340 fans, est. 18-min wait — Crowd Agent activated rerouting
  ⚠️  Parking Lot D: 95% full — Transportation Agent redirecting to Lot F

TRANSPORT: Metro Line 2 at 87% capacity. Shuttle Bus 4 added (15-min freq).
ENERGY: 2.3 MW consumed (94% of forecast). Solar contributing 18%.
MEDICAL: No active incidents. Heat index elevated — Medical Agent pre-positioned
         2 additional first aid teams in outdoor fan zones.
SECURITY: Zone risk levels — all NORMAL. No anomalies detected.
SUSTAINABILITY: Match carbon intensity: 142 tCO2e (vs 160 tCO2e target).

AI RECOMMENDATION:
  Open Gate E overflow entry in the next 12 minutes to absorb the Gate C queue.
  Notify Sections 300–350 fans of Lot D closure via ARIA push notification.

Next brief in 15 minutes.
```

---

## Cross-Agent Collaboration Scenarios

### Scenario A: Medical Emergency in a Crowded Zone
```
1. Fan collapses in Zone 7 (density: Level D)
2. ARIA Fan Agent receives "help" voice trigger → logs incident → notifies Medical Agent
3. Medical Agent dispatches nearest first responder + locates AED
4. Crowd Intelligence Agent detects density spike around incident → triggers gentle crowd dispersal message via ARIA to surrounding fans
5. Security Agent clears a path for first responders
6. Transportation Agent pre-clears ambulance route to City Hospital
7. Tournament Ops Agent logs incident, notifies stadium commander, generates initial brief
8. Medical Agent updates Tournament Ops Agent with triage outcome
Total response orchestration time: < 45 seconds
```

### Scenario B: Post-Match Exodus Surge
```
1. Match ends (90' + injury time)
2. Tournament Ops Agent triggers "post-match" event broadcast
3. Transportation Agent calculates exit load across all gate/transit/road combinations
4. Crowd Intelligence Agent models fan exit flow from all sections simultaneously
5. Parking Agent updates lot status and expected clearance times
6. ARIA pushes personalized departure plan to each fan's phone
7. Energy Agent dims lighting in cleared zones (5 min after zone clears)
8. Sustainability Agent logs final match energy and water consumption
Total coordination time from final whistle to all-agents-engaged: < 90 seconds
```

---

## Agent Infrastructure

| Component | Technology |
|---|---|
| Agent framework | Google Agent Development Kit (ADK) + LangGraph |
| Agent hosting | Cloud Run (auto-scaling, per-agent service) |
| Inter-agent messaging | Cloud Pub/Sub (sub-10ms delivery) |
| Shared state store | Firestore (real-time sync) |
| Agent memory | Vertex AI Memory Bank (per-agent, persistent across match days) |
| Tool execution | Cloud Functions (serverless, triggered by agent tool calls) |
| Agent monitoring | Cloud Monitoring + custom Gemini reasoning trace dashboard |
| Model | Gemini 2.5 Pro (all agents) — different system prompts per agent |

---

*Next: [Section 4 — Real-Time Intelligence](04_realtime_intelligence.md)*
