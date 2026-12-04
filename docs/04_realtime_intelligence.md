# Section 4 — Real-Time Intelligence

## Overview

StadiumIQ's intelligence layer ingests data from **12 distinct real-time source categories** across every venue, processes it through a streaming analytics pipeline, and produces six classes of live operational outputs — all within sub-second to 30-second latency windows depending on the criticality of each signal.

The architecture is built on a **Lambda + Kappa hybrid streaming model**: Cloud Pub/Sub handles all event ingestion, Cloud Dataflow handles streaming aggregation and enrichment, BigQuery handles both real-time analytical queries and historical model training, and Firestore serves as the live operational state store that all agents and frontends read from.

---

## Data Source Architecture

```
╔══════════════════════════════════════════════════════════════════════╗
║                  REAL-TIME DATA INGESTION LAYER                     ║
╠══════════════════════════════════════════════════════════════════════╣
║                                                                      ║
║  SOURCE CATEGORY         DEVICE/API              PROTOCOL  RATE     ║
║  ────────────────────    ───────────────────────  ────────  ──────── ║
║  IoT Crowd Sensors       2,000 per venue          MQTT      30s      ║
║  CCTV Feeds              400 cameras per venue    RTSP      15fps    ║
║  Ticket Scanners         All entry gates          REST      per scan ║
║  Parking Sensors         All bays + lot gates     MQTT      60s      ║
║  Weather API             OpenWeatherMap + NWS     REST      5min     ║
║  Traffic API             Google Maps Roads API    REST      2min     ║
║  Transit APIs            City transit systems     REST      1min     ║
║  Social Media            X/Twitter, Instagram     Firehose  real-time║
║  Energy Smart Meters     Per zone, per system     MQTT      5min     ║
║  Equipment IoT           10,000 assets/venue      MQTT      5min     ║
║  FIFA Match Data         Official FIFA Data API   WebSocket real-time║
║  Acoustic Sensors        64 per venue (crowd)     MQTT      30s      ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝
                              │
                              ▼
╔══════════════════════════════════════════════════════════════════════╗
║              CLOUD PUB/SUB — 18 TOPICS ACROSS ALL VENUES            ║
╚══════════════════════════════════════════════════════════════════════╝
                              │
                              ▼
╔══════════════════════════════════════════════════════════════════════╗
║         CLOUD DATAFLOW — STREAMING PROCESSING PIPELINES             ║
║                                                                      ║
║  Pipeline 1: Crowd Density Aggregation (30s windows)                ║
║  Pipeline 2: CCTV Frame Analysis Dispatch (Vision AI)               ║
║  Pipeline 3: Ticket Scan Event Stream (per-gate throughput)          ║
║  Pipeline 4: Parking Occupancy Aggregation (60s windows)            ║
║  Pipeline 5: Energy Telemetry Aggregation (5min windows)            ║
║  Pipeline 6: Social Media Threat Signal Extraction                  ║
║  Pipeline 7: Cross-source Event Correlation Engine                  ║
╚══════════════════════════════════════════════════════════════════════╝
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
            ┌───────────────┐   ┌───────────────┐
            │   BigQuery    │   │   Firestore   │
            │  (Analytics & │   │ (Live Op.     │
            │  ML Training) │   │  State Store) │
            └───────────────┘   └───────────────┘
```

---

## 1. IoT Sensor Network

### Sensor Types Per Venue

| Sensor Type | Quantity | Location | Measurement | Refresh |
|---|---|---|---|---|
| Infrared crowd counters | 800 | Corridors, gates, concourses | People count per 30s | 30s |
| Pressure/weight floor sensors | 400 | High-risk zones | People density (kg/m²) | 30s |
| CO₂ sensors | 300 | Enclosed areas, concourses | ppm | 60s |
| Temperature/humidity sensors | 200 | All zones | °C, %RH | 60s |
| Sound level meters (acoustic) | 64 | All bowl sections | dB, frequency spectrum | 30s |
| BLE beacon nodes | 2,000 | All zones (5m grid) | Fan device proximity | passive |
| Structural vibration sensors | 100 | Critical structural points | mm/s vibration | 5min |
| Water flow meters | 50 | All water mains, restrooms | Liters/min | 5min |
| Smart power meters | 120 | All electrical panels | kW, kWh | 5min |
| Waste bin fill sensors | 150 | All bins | Fill % | 30min |
| AED status monitors | 30–60 | All AED locations | Available/In-use | real-time |
| Turnstile/gate sensors | 80–120 | All entry/exit gates | State, cycle count | per event |

### IoT Data Pipeline

```
Venue IoT Devices
    │  MQTT over TLS (port 8883)
    ▼
Cloud IoT Core → Pub/Sub topic: {venue_id}-iot-telemetry
    │
    ▼
Cloud Dataflow: CrowdDensityPipeline
    ├── Filter by sensor_type
    ├── Aggregate by zone_id (50m × 50m grid)
    ├── Apply Kalman filter (smooth noisy readings)
    ├── Calculate density (people/m²)
    ├── Classify Fruin Level of Service (A–F)
    └── Output:
        ├── BigQuery table: crowd_density_events (append-only)
        └── Firestore document: venues/{id}/zones/{zone_id}/live_density
```

### Simulated Sensor Data Schema

```json
{
  "sensor_id": "VENUE_ATL_CORRIDOR_B_COUNTER_047",
  "venue_id": "atlanta_mercedes_benz",
  "zone_id": "LEVEL_2_CORRIDOR_B",
  "sensor_type": "infrared_counter",
  "timestamp": "2026-06-14T19:43:30Z",
  "measurement": {
    "count_in_last_30s": 87,
    "cumulative_in": 4231,
    "cumulative_out": 3890,
    "net_occupancy": 341,
    "density_per_sqm": 1.12,
    "fruin_level": "D"
  },
  "signal_quality": 0.98,
  "battery_pct": 94
}
```

---

## 2. CCTV Integration and Vision AI Pipeline

### Camera Network
- **400 cameras per venue** (mix of fixed, PTZ, and fisheye)
- Video streams transmitted over dedicated fiber to on-site edge processing nodes
- Edge nodes run **Google Distributed Cloud** with pre-deployed Vision AI models for low-latency inference
- Only anomaly clips (not full streams) uploaded to Cloud for Gemini multimodal analysis

### CCTV Analysis Pipeline

```
400 CCTV Streams (RTSP/H.264)
    │
    ▼
Edge Node (Google Distributed Cloud)
    ├── Video Preprocessing: 15fps → 1fps keyframe extraction
    ├── MobileNet-based scene classifier (on-device):
    │     Crowd / Empty / Queue / Incident?
    ├── If "Incident?" confidence > 0.6:
    │     → Upload 15s clip to Cloud Storage
    │     → Publish to Pub/Sub: cctv-anomaly-clips
    └── Publish per-camera occupancy count every 30s to:
          Pub/Sub: {venue_id}-iot-telemetry

Cloud Processing (Anomaly Clips Only):
    ├── Gemini 2.5 Pro multimodal analysis:
    │     Input: 15s video clip + camera location metadata
    │     Output: {anomaly_type, severity, description, bbox, recommended_action}
    ├── Result published to: Pub/Sub: cctv-anomaly-alerts
    └── Security Agent consumes alert within < 5 seconds of clip upload
```

### Detected Anomaly Categories

| Category | Trigger | Severity | Agent Notified |
|---|---|---|---|
| Person on ground | Individual stationary > 30s in traffic zone | HIGH | Medical + Security |
| Crowd scatter | Sudden directional divergence, velocity spike | CRITICAL | Security + Crowd + Medical |
| Queue obstruction | Stationary crowd blocking exit/entry | MEDIUM | Crowd Intelligence |
| Aggressive behavior | Rapid body movement, group convergence | HIGH | Security |
| Abandoned object | Stationary unattended bag > 5 minutes | CRITICAL | Security |
| Gate rush | Throughput spike 5× normal rate | HIGH | Security + Crowd |
| Fire/smoke | Colour and optical flow anomaly | EMERGENCY | All agents |

---

## 3. Ticket Scanner Events

### Event Stream
Every ticket scan generates a real-time event:

```json
{
  "event_type": "ticket_scan",
  "gate_id": "GATE_C3",
  "venue_id": "dallas_at_and_t",
  "timestamp": "2026-07-04T17:23:11.432Z",
  "ticket_id": "TKT_2026_HASH_7fa3b2",
  "fan_tier": "Category2",
  "scan_result": "VALID",
  "cumulative_scans_this_gate": 1847,
  "queue_length_estimate": 42,
  "scans_per_minute_current": 22,
  "minutes_to_kickoff": 67
}
```

### Derived Intelligence
- **Gate throughput rate** → queue length estimate → predicted gate clearance time
- **Anomaly**: scan result DUPLICATE → Security Agent alert
- **Anomaly**: scan result INVALID repeated at same gate → Security escalation
- **Aggregate**: total entry count → attendance milestone notifications
- **Prediction**: entry surge model ingests scan rate + minutes to kickoff → predicts peak gate load 30 min ahead

---

## 4. Parking Sensor Data

### Sensor Network
- **Inductive loop sensors** at every lot entrance/exit lane (vehicle in/out count)
- **Ultrasonic bay sensors** in covered structures (individual space occupancy)
- **LPR cameras** (License Plate Recognition) at premium and accessible parking zones
- **EV charging station monitors** (occupancy + charge state)

### Parking Data Schema

```json
{
  "lot_id": "PARKING_LOT_D_NORTH",
  "venue_id": "nyc_metlife",
  "timestamp": "2026-07-10T16:45:00Z",
  "total_spaces": 1200,
  "occupied_spaces": 1138,
  "available_spaces": 62,
  "occupancy_pct": 94.8,
  "accessible_spaces_available": 4,
  "ev_chargers_available": 3,
  "current_entry_rate": 8,
  "current_exit_rate": 2,
  "estimated_full_time": "2026-07-10T17:12:00Z",
  "walking_distance_to_gate_a_minutes": 7
}
```

---

## 5. Weather API Integration

### Data Sources
- **OpenWeatherMap One Call API 3.0** — hourly forecasts per venue lat/long
- **National Weather Service (US)** — severe weather alerts for US venues
- **Environment Canada** — alerts for Vancouver venue
- **SMN Mexico** — alerts for Guadalajara, Mexico City venues

### Weather-Triggered Actions

| Condition | Threshold | Action |
|---|---|---|
| Heat index | > 35°C | Medical Agent raises outdoor fan zone risk; ARIA pushes hydration reminders |
| Lightning detected | Within 15km | Security + Tournament Ops: consider halting outdoor operations |
| Heavy rain | > 10mm/hr | Transportation Agent updates route guidance (flooding risk); Parking Agent monitors drainage sensors |
| Extreme wind | > 80 km/h | Maintenance Agent flags suspended signage; stadium closure protocol considered |
| Air quality (AQI) | > 150 | ARIA notifies fans with respiratory conditions; HVAC adjusted |

---

## 6. Traffic API Integration

### Data Sources
- **Google Maps Roads API** — real-time traffic speed and flow on all approach routes
- **Google Maps Distance Matrix API** — dynamic ETA calculations for all parking lots
- **Waze Data for Cities** partner feed — incident reports, road closures
- **City Traffic Management Systems** — signal timing data (where available via API)

### Traffic Intelligence Pipeline

```
Google Maps Roads API (poll every 2 min)
    │
    ▼
Cloud Function: traffic-poller
    ├── Fetch speed/flow for all venue approach segments
    ├── Compare vs. free-flow baseline
    ├── Calculate congestion index per road segment
    ├── Publish to: Pub/Sub: traffic-updates
    │
    ▼
Transportation Agent
    ├── Detect early congestion buildup (> 40% delay vs. free flow)
    ├── Predict peak congestion window
    ├── Generate rerouting recommendations
    └── Push to: ARIA fan notifications, operator dashboard, dynamic roadside signs (via city API)
```

---

## 7. Public Transportation Integration

### Transit APIs

| City | System | API Type | Data |
|---|---|---|---|
| Atlanta | MARTA | GTFS-RT | Train/bus positions, occupancy |
| Dallas | DART | GTFS-RT | Train positions, passenger load |
| New York | MTA | GTFS-RT | Subway/bus real-time |
| Los Angeles | Metro | GTFS-RT | Rail/bus positions |
| Seattle | Sound Transit | GTFS-RT | Link light rail |
| Kansas City | The Streetcar | REST | Real-time |
| San Francisco | BART | GTFS-RT | Train positions |
| Vancouver | TransLink | GTFS-RT | SkyTrain, bus |
| Guadalajara | SITREN | REST | Light rail |
| Mexico City | Metro CDMX | REST | Metro/Metrobús |

### Transit Load Prediction
- GTFS-RT passenger load data combined with ticket scan projections → predict transit saturation
- Threshold: > 85% load on lines serving the venue → Transportation Agent activates shuttle supplementation
- Post-match: staggered exodus strategy computed to spread transit load across 45-minute departure window

---

## 8. Social Media Signal Processing

### Sources & Ingestion
- **X (Twitter) Filtered Stream API** — keywords: venue names, team names, FIFA2026, emergency keywords
- **Instagram Graph API** — venue location tagged posts (volume and sentiment)
- **Reddit push notifications** — FIFA subreddit monitoring

### Processing Pipeline

```
Social Media Firehoses
    │
    ▼
Cloud Dataflow: SocialSignalPipeline
    ├── Language detection + translation (Google Cloud Translation API)
    ├── Sentiment analysis (Vertex AI NLP)
    ├── Keyword extraction (security threat keywords, emergency terms)
    ├── Volume anomaly detection (spike in negative sentiment or threat terms)
    └── Output:
        ├── Social sentiment score per venue (0–100) → Firestore
        ├── Threat keyword alerts → Pub/Sub: security-threat-signals
        └── Trending fan topics → ARIA proactive notification engine
```

### Security Threat Signal Detection
Keyword clusters monitored (in 50 languages):
- Violence / weapon / attack terminology
- Specific threats mentioning venues, teams, or officials
- Crowd panic descriptors from within venues
- Coordinated disruption language

Alert thresholds:
- Single high-confidence threat mention → Security Agent INFO alert
- 3+ mentions in 5 minutes from different accounts → Security Agent WARNING
- Cluster of 10+ with venue-specific context → CRITICAL escalation to security commander + law enforcement liaison

---

## Real-Time Output 1 — Crowd Heatmap

### Generation Pipeline
```
IoT density data (per zone, every 30s)
    │
    ▼
Firestore: venues/{id}/zones/* (live documents)
    │
    ▼
Firebase Real-Time Listener → Frontend map renderer
    │
    ▼
Google Maps Platform custom overlay
    ├── GeoJSON polygon per zone
    ├── Color coded: Green(A) → Yellow(B/C) → Orange(D) → Red(E) → Purple(F)
    ├── Animated transitions between density states
    └── Tooltips: zone_name, density level, estimated people count, trend arrow
```

### Heatmap Specification
- **Spatial resolution**: 50m × 50m grid cells (entire venue)
- **Refresh rate**: 30 seconds
- **Trend indicator**: ↑ increasing, ↓ decreasing, → stable (30-min moving average)
- **Prediction overlay**: toggle to show predicted density in 30/60/90 minutes
- **Historical playback**: operators can scrub through past 4 hours of heatmap data

---

## Real-Time Output 2 — Queue Predictions

### Model
Input features → **LightGBM regressor** deployed on Vertex AI:

| Feature | Source |
|---|---|
| Current gate scan rate (fans/min) | Ticket scanner events |
| Queue length estimate (current) | IoT people counter at gate queuing area |
| Minutes to kickoff | Match schedule |
| Cumulative entry (% of attendance) | Ticket scan aggregate |
| Weather conditions | Weather API |
| Day of week + match type (group/knockout) | Static features |
| Historical queue data (same gate, similar conditions) | BigQuery training data |

Output: `predicted_wait_minutes` + `confidence_interval` per gate, every 60 seconds.

Displayed on:
- Operator dashboard (all gates overview)
- ARIA (fans ask "how long is the queue at Gate A?")
- Physical LED displays at gate queuing areas (dynamic countdown)

---

## Real-Time Output 3 — Risk Alerts

### Alert Generation Rules Engine

All incoming Pub/Sub events pass through a **Cloud Functions-based rules engine** before reaching agents:

```python
def evaluate_alert_rules(event: dict) -> list[Alert]:
    alerts = []
    
    # Rule 1: Crowd crush risk
    if event["density_per_sqm"] >= 1.4:  # Fruin Level E
        alerts.append(Alert(
            type="CROWD_CRUSH_RISK",
            severity="CRITICAL",
            zone=event["zone_id"],
            message=f"Dangerous crowd density detected in {event['zone_id']}: "
                    f"{event['density_per_sqm']:.1f} p/m² (Level E). "
                    f"Immediate rerouting required.",
            agents=["crowd_intelligence", "security", "tournament_ops"]
        ))
    
    # Rule 2: Gate queue excessive
    if event.get("predicted_wait_minutes", 0) > 25:
        alerts.append(Alert(
            type="GATE_QUEUE_EXCESSIVE",
            severity="WARNING",
            zone=event["gate_id"],
            message=f"Gate {event['gate_id']} queue estimated at "
                    f"{event['predicted_wait_minutes']} minutes.",
            agents=["crowd_intelligence", "fan_assistant"]
        ))
    
    # Rule 3: Medical heat risk
    if event.get("heat_index_c", 0) > 38:
        alerts.append(Alert(
            type="HEAT_STRESS_RISK",
            severity="WARNING",
            zone="outdoor_all",
            message=f"Heat index {event['heat_index_c']}°C. Medical incident risk elevated.",
            agents=["medical", "fan_assistant", "energy"]
        ))
    
    # Rule 4: Equipment critical failure imminent
    if event.get("failure_probability_4h", 0) > 0.85:
        alerts.append(Alert(
            type="EQUIPMENT_FAILURE_IMMINENT",
            severity="HIGH" if event["is_safety_critical"] else "MEDIUM",
            zone=event["asset_location"],
            message=f"Asset {event['asset_id']} showing {event['failure_probability_4h']*100:.0f}% "
                    f"failure probability within 4 hours.",
            agents=["maintenance", "tournament_ops"]
        ))
    
    return alerts
```

---

## Real-Time Output 4 — Incident Summaries

Every incident triggers an AI-generated summary within 60 seconds, produced by the Tournament Operations Agent using Gemini 2.5 Pro:

```
INCIDENT SUMMARY — AUTO-GENERATED
ID: INC-2026-ATL-00847
Venue: Atlanta | Time: 19:47:23 UTC | Match: Brazil vs Mexico

TYPE: Medical Emergency
LOCATION: Section 215, Row K (Level 2 South Stand)
DETECTED BY: Fan-reported via ARIA voice call

SITUATION:
Fan (ticket ref: *****8f2a) reported a companion is unresponsive.
Location confirmed via BLE beacon: Zone L2-S-215.

RESPONSE INITIATED:
• First Responder (FR-14) dispatched — ETA 2m 30s
• AED Unit AED-L2-S-09 located 35m from incident
• Ambulance Bay 3 placed on standby
• Section crowd density: Level B (low risk of access obstruction)
• ARIA providing first aid guidance to reporting fan

STATUS: ACTIVE — Response in progress
LAST UPDATED: 19:48:01 UTC
NEXT UPDATE: 19:53:00 UTC or on status change
```

---

## Real-Time Output 5 — Traffic Forecasts

### Traffic Forecast Model
- **Input**: current traffic speeds, historical post-match traffic patterns, attendance, match end time
- **Model**: Facebook Prophet + LSTM hybrid, deployed on Vertex AI
- **Output**: predicted congestion level per road segment at T+15, T+30, T+45, T+60 minutes post-match

### Fan-Facing Traffic Alert (via ARIA)
*Sent 20 minutes before predicted full-time:*

> "Heads up — post-match traffic around Gate E exits is expected to be heavy tonight. For the quickest journey, consider:
> 🚆 Metro Line 3 from Stadium North Station — next train in 8 minutes, currently 60% full
> 🅿️ Lot B exit via Service Road W expected to clear 30 minutes faster than Main Road
> 🚶 Walking to Central Park & Ride (12 min walk) currently has zero queue
> We'll update you as conditions change."

---

## Real-Time Output 6 — Parking Recommendations

### Dynamic Parking Guidance System

```
Fan opens ARIA / Parking screen
    │
    ▼
System pulls: fan_seat, fan_mobility_needs, all_lots_current_status
    │
    ▼
Parking Agent scores each lot:
    Score = (availability_score × 0.4) + (proximity_to_seat_score × 0.3)
          + (exit_clearance_score × 0.2) + (accessibility_score × 0.1)
    │
    ▼
Top 3 lots returned to fan with:
    - Current availability (spaces / total)
    - Walking distance to their gate (minutes)
    - Predicted exit clearance time (post-match)
    - Dynamic price (operator-set)
    - Turn-by-turn navigation route
    │
    ▼
Fan selects lot → Google Maps navigation launched
    │
    ▼
As match day progresses:
    - Real-time availability updates pushed every 5 minutes
    - Lot closure alert pushed immediately when lot hits 98% capacity
    - Alternative lot recommended with re-navigation prompt
```

---

## Data Volume Estimates (Single Venue, Match Day)

| Data Source | Events/Day | GB/Day |
|---|---|---|
| IoT sensor readings | 5,760,000 | 2.8 |
| Ticket scans | 70,000 | 0.05 |
| CCTV keyframe metadata | 8,640,000 | 12.0 |
| CCTV anomaly clips | ~200 | 4.0 |
| Parking sensor updates | 432,000 | 0.2 |
| Traffic API polls | 2,160 | 0.01 |
| Transit API polls | 4,320 | 0.02 |
| Social media signals | 500,000 | 0.8 |
| Weather updates | 288 | 0.001 |
| Equipment telemetry | 2,880,000 | 1.4 |
| Match event stream | 500 | 0.001 |
| **Total (single venue)** | **~20M** | **~21 GB** |
| **Total (all 16 venues, peak day)** | **~320M** | **~336 GB** |

BigQuery streaming inserts handle this volume with zero configuration scaling.

---

## Edge Computing Strategy

For latency-critical processing (CCTV anomaly detection, BLE positioning):
- **Google Distributed Cloud (GDC) Hosted** nodes deployed in each venue's server room
- Edge processes: video frame analysis, BLE triangulation, IoT aggregation
- Edge → Cloud sync: only derived data and anomaly clips (not raw video) sent to Cloud
- Reduces backbone bandwidth by ~94% vs. sending raw CCTV streams
- Provides offline resilience: core safety functions continue if internet link degrades

---

*Next: [Section 5 — Google AI Stack](05_google_ai_stack.md)*
