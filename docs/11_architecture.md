# Section 11 — System Architecture

## Architecture Diagram

```
═══════════════════════════════════════════════════════════════════════════════
                     STADIUMIQ SYSTEM ARCHITECTURE
═══════════════════════════════════════════════════════════════════════════════

USERS
─────
  📱 5.2M Fans           🖥️  Stadium Operators      🔐 FIFA Directors
  (Fan PWA App)          (Command Center)           (Executive Portal)
       │                        │                           │
       └──────────────┬─────────┘                           │
                      ▼                                      ▼
─────────────────────────────────────────────────────────────────────────
EDGE / CDN LAYER
  Firebase Hosting + Cloud CDN (< 50ms TTFB globally)
  └── Fan App PWA        └── Command Center SPA
─────────────────────────────────────────────────────────────────────────
                      │
                      ▼
─────────────────────────────────────────────────────────────────────────
API GATEWAY LAYER
  Apigee API Gateway
  ├── Rate limiting (60/300/3000 req/min by tier)
  ├── OAuth2 / Firebase token validation
  ├── Request logging + analytics
  └── Routes all /api/v1/* to backend Cloud Run
─────────────────────────────────────────────────────────────────────────
                      │
                      ▼
─────────────────────────────────────────────────────────────────────────
BACKEND / API LAYER   [Cloud Run — auto-scale 2→200 instances]
  FastAPI (Python 3.11, uvicorn, uvloop)
  ├── /api/v1/chat          → ARIA Fan Agent
  ├── /api/v1/crowd         → Crowd Intelligence Service
  ├── /api/v1/incidents     → Incident Management
  ├── /api/v1/match         → Match Data + Weather
  ├── /api/v1/parking       → Parking Service
  ├── /api/v1/alerts        → Alert Management
  ├── /api/v1/sustainability → Sustainability Metrics
  ├── /api/v1/navigation    → Indoor Navigation
  └── /api/v1/operations    → Tournament Operations Agent
─────────────────────────────────────────────────────────────────────────
          │                          │
          ▼                          ▼
─────────────────────     ─────────────────────────────────────
AI AGENT LAYER            RAG PIPELINE
[Cloud Run services]      ─────────────────────────────────────
                          Vertex AI Search (8 corpora)
├── ARIA Fan Agent           ├── Stadium maps
├── Security Agent           ├── Emergency procedures
├── Medical Agent            ├── Tournament regulations
├── Crowd Intelligence       ├── Venue FAQ
├── Parking Agent            ├── Food menus
├── Transport Agent          ├── Medical SOPs
├── Energy Agent             ├── Transport schedules
├── Maintenance Agent        └── Accessibility guides
├── Sustainability Agent         │
└── Tournament Ops Agent         ▼ (embeddings)
        │               Vertex AI Vector Search
        │               (semantic similarity, 768-dim)
        ▼
─────────────────────────────────────────────────────────────────────────
GEMINI / VERTEX AI LAYER
  Gemini 2.5 Pro (all agents)
  ├── Tool calling (function declarations per agent)
  ├── Grounded generation (Vertex AI Grounding)
  ├── Multilingual (50+ languages natively)
  └── Multimodal (text + image + audio)

  Vertex AI Prediction Endpoints (8 ML models)
  ├── Crowd congestion (LightGBM)
  ├── Medical incident risk (AutoML)
  ├── Equipment failure (XGBoost + Isolation Forest)
  ├── Energy demand (Prophet + LSTM)
  ├── Traffic congestion (Prophet)
  ├── Ticket demand (LightGBM)
  ├── Food demand (AutoML Forecasting)
  └── Fan sentiment (CNN + NLP ensemble)
─────────────────────────────────────────────────────────────────────────
          │                          │
          ▼                          ▼
─────────────────────     ─────────────────────────────────────
REAL-TIME MESSAGING       DATABASES
Cloud Pub/Sub             ─────────────────────────────────────
(18 topics)               Firestore (real-time operational state)
├── crowd-density-events  ├── venues/{id}/operational_state
├── cctv-anomaly-alerts   ├── venues/{id}/zones/{zone_id}
├── ticket-scan-events    ├── venues/{id}/incidents/{id}
├── parking-sensor-events ├── venues/{id}/alerts/{id}
├── agent-alerts          ├── venues/{id}/parking/{lot_id}
├── operational-commands  ├── venues/{id}/match/current
├── emergency-broadcasts  ├── venues/{id}/equipment/{asset}
└── match-events          └── fan_sessions/{session_id}

Cloud Dataflow            BigQuery (analytics + ML training)
(7 streaming pipelines)   ├── crowd_analytics (7 tables)
├── Crowd aggregation     ├── incident_log (2 tables)
├── CCTV dispatch         ├── energy_telemetry (2 tables)
├── Ticket scan ETL       ├── fan_sessions (2 tables)
├── Parking aggregation   ├── sustainability_metrics
├── Energy ETL            ├── parking_events
├── Social signal         └── maintenance_history
└── Cross-source fusion
─────────────────────────────────────────────────────────────────────────
          │
          ▼
─────────────────────────────────────────────────────────────────────────
IOT / EDGE LAYER
  Google Distributed Cloud (on-venue hardware)
  ├── CCTV frame analysis (MobileNet anomaly detection)
  ├── BLE beacon triangulation (fan indoor positioning)
  └── IoT aggregation (MQTT → Pub/Sub bridge)

  External Data Sources
  ├── OpenWeatherMap API (5-min weather polling)
  ├── Google Maps Roads API (2-min traffic polling)
  ├── GTFS-RT transit APIs (1-min transit polling)
  ├── X/Twitter Filtered Stream (social signals)
  └── FIFA Official Data API (WebSocket, match events)
─────────────────────────────────────────────────────────────────────────
          │
          ▼
─────────────────────────────────────────────────────────────────────────
ANALYTICS & REPORTING
  Looker Studio (15+ live dashboards)
  ├── Executive operations dashboard
  ├── Sustainability reporting
  ├── Fan engagement analytics
  └── Post-match operational summary

  Vertex AI Experiments + Model Registry (MLOps)
  Vertex AI Pipelines (automated post-match retraining)
─────────────────────────────────────────────────────────────────────────
          │
          ▼
─────────────────────────────────────────────────────────────────────────
SECURITY & OPERATIONS
  Cloud Armor (WAF + DDoS protection)
  Cloud IAM + Workload Identity (least-privilege)
  Secret Manager (all credentials)
  Security Command Center (posture monitoring)
  Cloud Monitoring + Logging + Trace (observability)
─────────────────────────────────────────────────────════════════════════
```

---

## Component Responsibility Map

| Layer | Technology | Responsibility |
|---|---|---|
| CDN | Firebase Hosting + Cloud CDN | Static assets, < 50ms global TTFB |
| API Gateway | Apigee | Auth, rate limiting, routing |
| Backend | FastAPI on Cloud Run | All business logic, 9 domain routers |
| Agent Framework | ADK + LangGraph | Agent lifecycle, tool orchestration |
| LLM | Gemini 2.5 Pro | All text/vision/audio generation |
| RAG Retrieval | Vertex AI Search | Document chunk retrieval |
| Vector Search | Vertex AI Vector Search | Semantic similarity matching |
| ML Predictions | Vertex AI Endpoints | 8 domain prediction models |
| Live State | Firestore | Real-time data (30s refresh cycles) |
| Analytics | BigQuery | Historical queries, ML training data |
| Streaming ETL | Cloud Dataflow | IoT ingestion, aggregation, enrichment |
| Messaging | Cloud Pub/Sub | All async inter-service communication |
| Edge | Google Distributed Cloud | CCTV analysis, BLE positioning |
| Maps | Google Maps Platform | Navigation, heatmap overlay, traffic |
| Push | Firebase Cloud Messaging | Fan notifications, emergency broadcasts |
| Auth | Firebase Auth | Fan + operator identity |
| Storage | Cloud Storage | RAG documents, models, reports |
| Observability | Cloud Monitoring/Logging/Trace | Performance, errors, latency |

---

## Scalability Analysis

### Peak load: Match-day entry surge (90 minutes pre-kickoff, single venue)
- Fans entering per minute: ~750
- ARIA interactions: ~15,000/minute (1 per 3 fans entering)
- IoT events: ~4,000 messages/minute
- Pub/Sub throughput: ~20,000 messages/minute

### Cloud Run scaling response
ARIA fan agent scales from 10 warm instances to 200 instances in < 90 seconds (triggered when CPU > 70% or concurrency > 64 per instance). Each instance handles 80 concurrent requests. Peak capacity: 16,000 concurrent ARIA conversations per venue.

### Multi-venue peak (all 16 venues simultaneously)
Not all 16 venues have matches on the same day — maximum simultaneous matches is 8 (group stage day 3). At 8 venues simultaneously: ~128,000 concurrent ARIA conversations. Cloud Run handles this with zero configuration — it scales per-service across Google's global infrastructure.

---

*Next: [Section 12 — Technology Stack](12_technology_stack.md)*
