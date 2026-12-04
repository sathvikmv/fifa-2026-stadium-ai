# Section 5 — Google AI Stack

## Philosophy

Every technology choice in StadiumIQ follows three principles:
1. **Right tool, right job** — each Google Cloud service is used where it has a genuine performance or capability advantage, not to pad a logo slide.
2. **Composable, not coupled** — services communicate through standard APIs and Pub/Sub, so any component can be upgraded or swapped without cascading changes.
3. **Google-native where it matters most** — AI, data, and real-time infrastructure all use Google services to maximise integration depth, latency, and operational simplicity. Third-party tools are used only where Google has no equivalent offering.

---

## Complete Google AI & Cloud Stack

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                    STADIUMIQ — GOOGLE CLOUD SERVICE MAP                     ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  ┌──────────────────────────────────────────────────────────────────────┐   ║
║  │                        AI / ML LAYER                                 │   ║
║  │  Gemini 2.5 Pro  │  Vertex AI  │  Agent Builder  │  Gemini Live API  │   ║
║  │  Vertex AI Search │  Vector Search │  Vertex AI Grounding           │   ║
║  └──────────────────────────────────────────────────────────────────────┘   ║
║                                                                              ║
║  ┌──────────────────────────────────────────────────────────────────────┐   ║
║  │                      DATA & ANALYTICS LAYER                          │   ║
║  │  BigQuery  │  Cloud Dataflow  │  Pub/Sub  │  Firestore  │  Looker    │   ║
║  │  Cloud Storage  │  Vertex AI Feature Store                          │   ║
║  └──────────────────────────────────────────────────────────────────────┘   ║
║                                                                              ║
║  ┌──────────────────────────────────────────────────────────────────────┐   ║
║  │                      COMPUTE & SERVING LAYER                         │   ║
║  │  Cloud Run  │  Cloud Functions  │  Google Distributed Cloud          │   ║
║  │  Apigee API Gateway  │  Cloud Load Balancing  │  Cloud CDN           │   ║
║  └──────────────────────────────────────────────────────────────────────┘   ║
║                                                                              ║
║  ┌──────────────────────────────────────────────────────────────────────┐   ║
║  │                  DEVELOPER & APP SERVICES LAYER                      │   ║
║  │  Firebase Auth  │  Firebase Hosting  │  Firebase Cloud Messaging     │   ║
║  │  Firebase Realtime DB  │  Firebase App Check  │  Google Maps Platform│   ║
║  └──────────────────────────────────────────────────────────────────────┘   ║
║                                                                              ║
║  ┌──────────────────────────────────────────────────────────────────────┐   ║
║  │                  SECURITY & OPERATIONS LAYER                         │   ║
║  │  Cloud IAM  │  Secret Manager  │  Cloud Armor  │  Cloud Monitoring   │   ║
║  │  Cloud Logging  │  Cloud Trace  │  Security Command Center           │   ║
║  └──────────────────────────────────────────────────────────────────────┘   ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

---

## AI / ML Layer

### 1. Gemini 2.5 Pro

**Why:** Gemini 2.5 Pro is the foundation model for all 10 StadiumIQ agents and the ARIA fan assistant. No other model combines 1M-token context, native multimodality (text + vision + audio), 50+ language fluency, and sub-second generation latency at this quality level.

**How StadiumIQ uses it:**
- **Agent reasoning**: every agent decision is a Gemini 2.5 Pro generation, grounded by RAG and tool calls
- **ARIA conversations**: all fan-facing chat and voice interactions
- **Executive brief generation**: natural language synthesis of cross-domain operational data
- **Work order generation**: translating equipment anomaly data into actionable maintenance instructions
- **Incident summary generation**: structured medical and security incident reports from raw event data
- **CCTV anomaly analysis**: multimodal video understanding of uploaded anomaly clips
- **Evacuation route reasoning**: synthesizing spatial and crowd data into plain-language evacuation instructions

**Configuration per agent:**
```python
from google.cloud import aiplatform
from vertexai.generative_models import GenerativeModel, GenerationConfig

model = GenerativeModel(
    model_name="gemini-2.5-pro",
    system_instruction=AGENT_SYSTEM_PROMPT,  # per-agent prompt from agent_prompts.md
    generation_config=GenerationConfig(
        temperature=0.2,           # Low temperature: consistent, factual operational outputs
        top_p=0.8,
        max_output_tokens=2048,
        response_mime_type="text/plain"
    ),
    safety_settings={              # Strict safety for public-facing outputs
        HarmCategory.HARASSMENT: HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
        HarmCategory.DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
    }
)
```

**Scale:** Vertex AI manages Gemini API quotas and auto-scaling. Peak load: ~50,000 Gemini calls/minute across all venues during match-day entry surge.

---

### 2. Vertex AI

**Why:** Vertex AI is the unified MLOps platform for all custom machine learning models in StadiumIQ — training, evaluation, deployment, monitoring, and retraining. Using Vertex AI instead of self-managed infrastructure eliminates the need to manage GPU clusters, model serving infrastructure, and experiment tracking systems.

**How StadiumIQ uses it:**

| Use Case | Vertex AI Service | Model Type |
|---|---|---|
| Crowd congestion prediction | Custom Training + Prediction | LightGBM |
| Medical incident prediction | AutoML Tables | Gradient Boosting |
| Equipment failure prediction | Custom Training + Prediction | XGBoost + Isolation Forest |
| Fan sentiment classification | AutoML NLP | BERT fine-tune |
| Ticket demand forecasting | Custom Training (Prophet+LSTM) | Time series |
| Energy demand forecasting | AutoML Forecasting | Time series |
| Traffic congestion prediction | Custom Training (Prophet+LSTM) | Time series |
| Parking occupancy prediction | AutoML Tables | Gradient Boosting |

**Pipeline:**
```
Training data (BigQuery)
    │
    ▼
Vertex AI Pipelines (Kubeflow Pipelines)
    ├── Data validation (TFX ExampleValidator)
    ├── Feature engineering (Dataflow)
    ├── Model training (Vertex AI Training Job)
    ├── Evaluation (Vertex AI Experiments)
    ├── Model registration (Vertex AI Model Registry)
    └── Deployment (Vertex AI Endpoint, online prediction)
    
Prediction Latency Targets:
    - Crowd prediction: < 100ms
    - Medical risk: < 200ms
    - Equipment failure: < 150ms
    - Energy forecast: < 500ms (batch, 5-min windows)
```

**Continuous retraining:**
- Models retrained after every match day with fresh labeled data
- Vertex AI Pipelines triggered automatically via Cloud Scheduler post-match
- A/B testing via Vertex AI Endpoints traffic splitting (champion/challenger)

---

### 3. Vertex AI Agent Builder

**Why:** Agent Builder provides the managed infrastructure for deploying, running, and monitoring the 10 StadiumIQ agents without managing agent orchestration servers. It integrates natively with Gemini, provides built-in tool calling, and offers a test console for agent development.

**How StadiumIQ uses it:**
- Each of the 10 agents is registered as an **Agent Builder agent** with its dedicated system prompt, tool set, and data store connections
- Tool schemas defined in OpenAPI 3.0 format — Agent Builder handles tool call parsing and response injection automatically
- **Grounding configuration**: each agent is connected to its relevant Vertex AI Search data stores (see Section 6)
- **Session management**: Agent Builder maintains conversation sessions per fan_id for ARIA
- **Agent evaluation**: built-in conversation testing and quality scoring via Agent Builder Evaluations

**Agent Builder Data Store connections per agent:**

| Agent | Connected Data Stores |
|---|---|
| ARIA (Fan Assistant) | venue-maps, tournament-schedule, faq, menus, emergency-procedures |
| Security Agent | emergency-procedures, venue-maps, security-sops |
| Medical Agent | medical-sops, emergency-procedures, venue-maps |
| Crowd Intelligence Agent | venue-maps, crowd-history-analytics |
| Tournament Ops Agent | all-data-stores |

---

### 4. Vertex AI Search

**Why:** Vertex AI Search provides enterprise-grade semantic search over unstructured documents (PDFs, HTML, plain text) with built-in chunking, embedding, and hybrid retrieval. It handles the "retrieval" half of RAG without requiring custom embedding pipelines or vector database management.

**How StadiumIQ uses it:**

| Search Corpus | Source Documents | Use Case |
|---|---|---|
| `stadium-maps-corpus` | PDF floor plans, indoor map GeoJSON | Navigation queries |
| `emergency-procedures-corpus` | PDF evacuation plans, SOP documents | Emergency guidance |
| `tournament-regulations-corpus` | FIFA rulebook PDF, tournament schedule | Rules & schedule Q&A |
| `venue-manuals-corpus` | Facility management guides, FAQ docs | Venue operations |
| `medical-sops-corpus` | Medical response SOPs, triage guides | Medical agent |
| `transport-schedules-corpus` | Transit timetables, route maps | Journey planning |
| `food-menus-corpus` | Concession stand menus, allergen info | Food recommendations |
| `accessibility-corpus` | Venue accessibility guides, routes | Accessibility queries |

**Ingestion:** Documents uploaded to Cloud Storage → Vertex AI Search auto-crawls, chunks, embeds, and indexes. Refresh scheduled daily + on-demand when documents are updated.

---

### 5. Vertex AI Vector Search

**Why:** Vertex AI Vector Search (formerly Matching Engine) provides the highest-performance approximate nearest-neighbor (ANN) search available on Google Cloud — handling billions of vectors with < 10ms query latency at scale. Used for semantic similarity searches beyond what Vertex AI Search's document retrieval handles.

**How StadiumIQ uses it:**

1. **Fan preference matching**: fan preference embeddings (from interaction history) matched against venue activity embeddings to produce personalized recommendations
2. **Incident similarity**: new incident descriptions embedded and matched against historical incident database to surface relevant precedents for the Medical/Security agents
3. **Venue spatial queries**: stadium location embeddings (every POI, gate, facility) queried by fan's natural language location description ("the big food court near the south entrance")
4. **Social media clustering**: real-time post embeddings clustered to detect emerging topics and threats before keyword matching would catch them

**Index configuration:**
```python
my_index = aiplatform.MatchingEngineIndex.create_tree_ah_index(
    display_name="stadiumiq-vector-index",
    contents_delta_uri="gs://stadiumiq-vectors/",
    dimensions=768,              # text-embedding-004 output dimension
    approximate_neighbors_count=50,
    distance_measure_type="COSINE_DISTANCE",
    leaf_node_embedding_count=500,
    leaf_nodes_to_search_percent=10
)
```

---

### 6. Gemini Live API

**Why:** Gemini Live API enables real-time, bidirectional audio streaming with full conversational AI capabilities — not just speech-to-text + LLM + TTS in sequence, but a unified streaming pipeline with interrupt handling, turn detection, and sub-2-second end-to-end latency. This is the only API that makes ARIA's voice-first experience feel natural in a noisy stadium environment.

**How StadiumIQ uses it:**
- ARIA voice conversations in the mobile app (Flutter WebRTC integration)
- Stadium kiosk voice interfaces (always-on ambient mode)
- Staff voice commands to agent tools (hands-free operation)
- Emergency broadcast voice generation

**Implementation:**
```javascript
// Flutter app - Gemini Live API WebRTC integration
const session = await GeminiLive.connect({
  model: 'gemini-2.5-pro-live',
  systemInstruction: ARIA_SYSTEM_PROMPT,
  realtimeInputConfig: {
    speechConfig: {
      voiceConfig: { prebuiltVoiceConfig: { voiceName: 'Aria' } }
    },
    automaticActivityDetection: {
      disabled: false,
      startOfSpeechSensitivity: 'START_SENSITIVITY_HIGH',
      endOfSpeechSensitivity: 'END_SENSITIVITY_HIGH'
    }
  },
  tools: ARIA_TOOL_DECLARATIONS,
  noiseSuppressionConfig: { enabled: true }  // Critical for stadium crowds
});
```

**Noise handling:** Gemini Live API's built-in noise suppression is supplemented by client-side band-pass filtering tuned to the 80–100 dB crowd noise spectrum typical of match-day stadiums.

---

## Data & Analytics Layer

### 7. BigQuery

**Why:** BigQuery is the analytical backbone of StadiumIQ — petabyte-scale, serverless, and capable of both streaming inserts (sub-second latency) and complex analytical queries without infrastructure management. Its native integration with Vertex AI allows ML model training directly on BigQuery data without data export.

**How StadiumIQ uses it:**

| Dataset | Purpose | Tables | Row Volume |
|---|---|---|---|
| `crowd_analytics` | Crowd density history, flow analysis | 8 | ~500M/tournament |
| `incident_log` | All incidents, responses, outcomes | 5 | ~50K/tournament |
| `ticket_events` | All scan events, anomalies | 3 | ~7M/tournament |
| `energy_telemetry` | Energy consumption history | 6 | ~200M/tournament |
| `fan_sessions` | Anonymized ARIA interaction logs | 4 | ~50M/tournament |
| `parking_events` | Parking occupancy history | 4 | ~100M/tournament |
| `sustainability_metrics` | Carbon, water, waste per match | 3 | ~1M/tournament |
| `maintenance_history` | Equipment health, work orders | 5 | ~5M/tournament |

**Key BigQuery capabilities used:**
- **Streaming inserts**: IoT and event data written in real time (< 1s latency)
- **Materialized views**: pre-aggregated crowd density and energy summaries for dashboard queries
- **BigQuery ML**: model training and inference for simpler models (logistic regression, k-means) directly in SQL
- **BigQuery Omni**: cross-cloud data access (for partner data sources on AWS/Azure)
- **Connected Sheets**: executive-accessible dashboards without SQL knowledge
- **Looker integration**: native data source for all Looker Studio dashboards

---

### 8. Cloud Dataflow

**Why:** Dataflow (managed Apache Beam) provides the streaming ETL backbone — ingesting events from Pub/Sub, applying transformations and aggregations, and writing to BigQuery and Firestore simultaneously. Fully managed, auto-scaling, exactly-once processing semantics.

**How StadiumIQ uses it:**
- Crowd density aggregation pipeline (30s tumbling windows)
- CCTV frame metadata aggregation and anomaly clip routing
- IoT telemetry normalization (unit conversion, sensor calibration correction)
- Social media signal processing (translation, sentiment scoring, keyword extraction)
- Cross-source event correlation (linking ticket scans + crowd density + gate throughput)

**Pipeline example (Crowd Density):**
```python
with beam.Pipeline(options=pipeline_options) as p:
    crowd_events = (
        p
        | 'ReadFromPubSub' >> beam.io.ReadFromPubSub(
            subscription='projects/stadiumiq/subscriptions/crowd-density-sub')
        | 'ParseJSON' >> beam.Map(json.loads)
        | 'AddTimestamp' >> beam.Map(add_event_timestamp)
        | 'Window30s' >> beam.WindowInto(
            beam.window.FixedWindows(30))
        | 'AggregateByZone' >> beam.CombinePerKey(
            CrowdDensityAggregator())
        | 'EnrichWithFruinLevel' >> beam.Map(add_fruin_level)
        | 'WriteToBigQuery' >> beam.io.WriteToBigQuery(
            'stadiumiq:crowd_analytics.density_events',
            write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND)
    )
    
    # Branch: write hotspots to Firestore for real-time frontend
    (
        crowd_events
        | 'FilterHotspots' >> beam.Filter(
            lambda r: r['fruin_level'] in ['D', 'E', 'F'])
        | 'WriteToFirestore' >> WriteToFirestore(
            project='stadiumiq',
            collection='venues/{venue_id}/hotspots')
    )
```

---

### 9. Cloud Pub/Sub

**Why:** Pub/Sub is the nervous system of StadiumIQ — decoupling all producers (sensors, APIs, agents) from all consumers (agents, pipelines, frontends) with guaranteed delivery, ordered messages within partitions, and auto-scaling to millions of messages per second. The alternative (direct REST calls between services) would create a fragile, tightly-coupled system that collapses under peak load.

**How StadiumIQ uses it:**
- 18 topics covering all inter-service communication (see Section 4 topic list)
- **Push subscriptions** for Cloud Functions triggers (low-latency alerting)
- **Pull subscriptions** for Dataflow streaming pipelines (batch consumption)
- **Exactly-once delivery** for ticket and payment events (no duplicate processing)
- **Message ordering** for crowd density events (per-zone sequence maintained)
- **Dead letter topics** for failed message processing with alerting

**Throughput at peak (all 16 venues, match-day entry surge):**
- Estimated: ~180,000 messages/second total
- Pub/Sub handles this with zero configuration — designed for >1M msg/s

---

### 10. Firestore

**Why:** Firestore provides the real-time operational state store — the single source of truth for what is happening right now at each venue. Its real-time listeners mean the frontend updates instantly when the backend writes new data, without polling. Its hierarchical document model maps naturally to the venue → zone → sensor hierarchy.

**How StadiumIQ uses it:**
- Live crowd density per zone (updated every 30s)
- Active incidents and their status
- Parking lot real-time occupancy
- Agent operational state and alert queue
- Fan session data (ARIA conversation context)
- Equipment health current status
- Match live data (score, minute, events)
- Digital signage message queue

**Data model:**
```
Firestore
└── venues/
    └── {venue_id}/
        ├── operational_state          ← master venue status document
        ├── zones/
        │   └── {zone_id}/
        │       ├── live_density       ← updated every 30s by Dataflow
        │       └── hotspot_alert      ← written by rules engine
        ├── incidents/
        │   └── {incident_id}/         ← full incident lifecycle
        ├── parking/
        │   └── {lot_id}/              ← real-time lot status
        ├── equipment/
        │   └── {asset_id}/            ← current health + active work order
        └── signage/
            └── {sign_id}/             ← current displayed message
```

---

### 11. Cloud Storage

**Why:** Cost-effective, durable, globally accessible object storage for all binary and large-text data that doesn't need real-time querying.

**How StadiumIQ uses it:**
- CCTV anomaly clip storage (temp, 24-hour retention)
- RAG document corpus (venue PDFs, manuals, schedules, menus)
- Vertex AI training datasets (CSV, TFRecord)
- Model artifacts and checkpoints
- Generated reports (energy, sustainability, incident PDF exports)
- Static assets for the web frontend (CDN origin)
- BigQuery export archives

---

### 12. Vertex AI Feature Store

**Why:** Centralizes feature computation and serving for all ML models — preventing training/serving skew, enabling feature reuse across models, and providing point-in-time lookups for training data.

**How StadiumIQ uses it:**
- Fan behavior features (interaction frequency, preferred language, accessibility needs)
- Zone-level crowd features (rolling averages, peak patterns by match type)
- Equipment health features (recent anomaly count, days since maintenance, age)
- Weather-venue features (historical incident rate by weather conditions)

---

## Developer & App Services Layer

### 13. Firebase Authentication

**Why:** Provides secure, standards-compliant identity management with support for anonymous auth (for fans who don't want to create accounts), email/password, Google Sign-In, and custom tokens for staff and operator roles — all in a single SDK.

**How StadiumIQ uses it:**
- Fan authentication (anonymous for casual users, email/Google for personalized experience)
- Staff and operator authentication with custom claims (role: security_commander, medical_chief, etc.)
- Custom JWT claims control which agent tools are accessible per user role
- Firebase App Check prevents abuse of the ARIA API from unauthorized apps

**Role hierarchy:**
```
anonymous_fan < registered_fan < venue_staff < zone_supervisor
  < security_commander < medical_chief < venue_director < tournament_director
```

---

### 14. Firebase Cloud Messaging (FCM)

**Why:** The most reliable, battery-efficient push notification system for both iOS and Android at scale — handles millions of concurrent notifications with delivery receipts and topic-based fan segmentation.

**How StadiumIQ uses it:**
- Proactive fan notifications (crowd rerouting, departure recommendations, gate changes)
- Emergency broadcast (venue-wide emergency messages — highest priority, bypass DND)
- Personalized match-day updates (lineup confirmed, kickoff in 15 min, goal alert)
- Parking guidance updates (lot filling up, alternative recommended)
- Post-match transport guidance

**Fan notification topics:**
```
venues/{venue_id}/match/{match_id}/all          ← all fans at this match
venues/{venue_id}/match/{match_id}/sections/{s} ← fans in specific sections
venues/{venue_id}/emergency                      ← emergency broadcasts (DND bypass)
fans/{fan_id}/personal                          ← personalized messages
```

---

### 15. Google Maps Platform

**Why:** Google Maps Platform provides the authoritative geospatial layer for outdoor navigation, indoor maps, real-time traffic, routing, and the visual base layer for all command center dashboards.

**How StadiumIQ uses it:**

| API | Use Case |
|---|---|
| Maps JavaScript API | Command Center heatmap base layer |
| Maps SDK for Android/iOS (Flutter) | Fan mobile app navigation |
| Indoor Maps API | Indoor stadium navigation |
| Directions API | Driving/walking routes to parking, transit |
| Distance Matrix API | ETA calculations for all lots and transit options |
| Roads API | Real-time traffic speed on approach routes |
| Places API | Nearby transit stations, hospitals, parking |
| Map Tiles API | Custom styled map tiles for venue surroundings |

**Custom Indoor Maps:**
Each of the 16 venues has a custom indoor floor plan submitted to Google Maps Platform Indoor Maps. This provides:
- Turn-by-turn indoor walking directions
- Floor-by-floor navigation (escalators, elevators, stairs)
- Points of interest (seats, restrooms, food stands, first aid, exits)
- Integration with BLE beacon positioning for sub-5m accuracy

---

### 16. Firebase Hosting + Cloud CDN

**Why:** Firebase Hosting provides zero-configuration global CDN for the web app and static assets, with automatic SSL, HTTP/2, and < 100ms global TTFB for static content.

**How StadiumIQ uses it:**
- Command Center web app hosting (React bundle)
- Fan Progressive Web App hosting
- Generated static reports (sustainability, post-match summary)

---

## Compute & Serving Layer

### 17. Cloud Run

**Why:** Serverless container execution that scales from zero to thousands of instances in seconds. All 10 AI agents and all backend APIs are deployed as Cloud Run services — no Kubernetes cluster management, no over-provisioning, pay-per-use.

**How StadiumIQ uses it:**
- All 10 agent services (one service per agent)
- REST API backend for mobile app and web frontend
- ARIA WebSocket service (fan voice sessions)
- Webhooks for external API callbacks (FIFA data feed, transit APIs)

**Scaling configuration (ARIA example):**
```yaml
# cloud-run-aria.yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: aria-fan-agent
spec:
  template:
    metadata:
      annotations:
        autoscaling.knative.dev/minScale: "10"      # Always-warm instances
        autoscaling.knative.dev/maxScale: "2000"     # Peak capacity
        autoscaling.knative.dev/target: "80"         # Concurrent requests per instance
        run.googleapis.com/cpu-throttling: "false"   # CPU always allocated (low latency)
    spec:
      containerConcurrency: 80
      containers:
        - image: gcr.io/stadiumiq/aria-agent:latest
          resources:
            limits:
              cpu: "2"
              memory: "4Gi"
```

---

### 18. Cloud Functions

**Why:** Event-driven, sub-second execution for lightweight tasks that don't warrant a full container — rules engine evaluation, API polling, data enrichment triggers, and notification dispatching.

**How StadiumIQ uses it:**
- Alert rules engine (triggered by Pub/Sub messages)
- Weather API polling (Cloud Scheduler trigger every 5 minutes)
- Traffic API polling (Cloud Scheduler trigger every 2 minutes)
- Post-match pipeline triggers (orchestrates BigQuery exports, model retraining, report generation)
- FCM notification dispatch (triggered by Firestore writes on incident documents)

---

### 19. Apigee API Gateway

**Why:** Production-grade API management for external-facing APIs — rate limiting, authentication, quota enforcement, analytics, and developer portal. Prevents ARIA API abuse and protects backend services from traffic spikes.

**How StadiumIQ uses it:**
- Rate limiting: anonymous fans (60 req/min), registered fans (300 req/min), operators (unlimited)
- API key management for partner integrations (transit agencies, city traffic systems)
- Request/response logging for compliance and debugging
- OpenAPI spec hosting for developer portal

---

## Analytics & Reporting Layer

### 20. Looker Studio

**Why:** Looker Studio (formerly Data Studio) provides the no-code dashboard layer for executives, sustainability officers, and tournament directors who need business intelligence without writing SQL. Native BigQuery connector means dashboards refresh in real time from streaming data.

**How StadiumIQ uses it:**
- Tournament-wide executive dashboard (cross-venue KPIs)
- Per-match operational summary (automatically generated post-match)
- Sustainability reporting (carbon, water, waste — match by match)
- Medical incident analytics (trend analysis, response time distributions)
- Fan satisfaction analytics (ARIA interaction ratings, NPS trends)
- Energy efficiency reporting (consumption vs. benchmark, savings vs. baseline)

---

## Security Layer

### 21. Cloud Armor

DDoS protection and WAF for all public-facing endpoints. Pre-configured rules for OWASP Top 10. Rate limiting by IP for ARIA API endpoints.

### 22. Secret Manager

All API keys, database credentials, and service account keys stored in Secret Manager. Accessed by Cloud Run services at runtime via Workload Identity — no secrets in environment variables or container images.

### 23. Cloud IAM with Workload Identity

Least-privilege service accounts per Cloud Run service. No service has more permissions than it needs. All inter-service calls use service account impersonation with short-lived tokens.

### 24. Security Command Center

Continuous security posture monitoring across the entire StadiumIQ GCP project. Automated detection of misconfigured storage buckets, overly permissive IAM, and anomalous API activity.

---

## Full Stack Reference Table

| Service | Category | Primary Use in StadiumIQ |
|---|---|---|
| Gemini 2.5 Pro | AI | All agent reasoning, ARIA conversations, report generation |
| Vertex AI | ML | Custom model training, deployment, monitoring |
| Vertex AI Agent Builder | AI Infra | Agent deployment, session management, tool orchestration |
| Vertex AI Search | RAG | Document corpus search and retrieval |
| Vertex AI Vector Search | RAG | Semantic similarity search, recommendation matching |
| Gemini Live API | AI | Real-time voice conversations |
| Vertex AI Feature Store | ML | Centralized feature management |
| BigQuery | Analytics | Historical analytics, ML training, streaming ingestion |
| Cloud Dataflow | Streaming ETL | IoT/event stream processing |
| Cloud Pub/Sub | Messaging | All inter-service event communication |
| Firestore | Live DB | Real-time operational state, agent context |
| Cloud Storage | Object Store | Documents, models, reports, media |
| Cloud Run | Compute | All agent and API services |
| Cloud Functions | Serverless | Event triggers, polling, lightweight automation |
| Google Distributed Cloud | Edge | On-venue CCTV processing, BLE positioning |
| Firebase Auth | Identity | Fan and staff authentication |
| Firebase Cloud Messaging | Push | Fan notifications, emergency broadcasts |
| Firebase Hosting | CDN | Web app and PWA hosting |
| Google Maps Platform | Geospatial | Navigation, heatmaps, traffic, indoor maps |
| Apigee | API Gateway | Rate limiting, auth, analytics for external APIs |
| Looker Studio | Dashboards | Executive and operational reporting |
| Cloud Armor | Security | DDoS protection, WAF |
| Secret Manager | Security | Credentials and API key management |
| Cloud IAM | Security | Access control, least-privilege enforcement |
| Security Command Center | Security | Continuous security posture monitoring |
| Cloud Monitoring | Observability | Metrics, alerting, SLO tracking |
| Cloud Logging | Observability | Centralized log aggregation and querying |
| Cloud Trace | Observability | Distributed request tracing for latency analysis |

---

*Next: [Section 6 — RAG Architecture](06_rag_architecture.md)*
