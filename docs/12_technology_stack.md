# Section 12 — Technology Stack

## Stack Philosophy

Every technology choice follows three criteria: (1) best-in-class for the specific job, (2) deep integration with Google Cloud to minimise operational overhead, (3) production-ready with strong community support and long-term maintenance guarantees.

---

## Frontend

### Command Center (React + TypeScript)

| Technology | Version | Rationale |
|---|---|---|
| React | 18.3 | Concurrent rendering, Suspense, automatic batching for high-frequency IoT updates |
| TypeScript | 5.4 | Full type safety across 40+ component files, schema-validated API responses |
| Vite | 5.3 | Sub-100ms HMR, native ESM, manual chunk splitting for optimal bundle sizes |
| Tailwind CSS | 3.4 | Utility-first CSS eliminates style conflicts; dark-mode first design |
| Framer Motion | 11 | Production-quality declarative animations without imperative DOM manipulation |
| Zustand | 4.5 | Minimal global state (3 KB); avoids Redux boilerplate for a real-time dashboard |
| TanStack Query | 5.4 | Server state management: polling, caching, optimistic mutations, background refetch |
| Recharts | 2.12 | SVG-based charts with clean React API; RadialBarChart for sustainability score |
| Lucide React | 0.395 | 1,500+ consistent icons, tree-shakeable, accessible by default |
| Firebase JS SDK | 10.12 | Real-time Firestore listeners for sub-second zone density updates |
| Axios | 1.7 | Typed HTTP client with interceptors for auth token injection and error normalisation |

### Fan App (React PWA + TypeScript)

Same core stack as Command Center, plus:

| Technology | Version | Rationale |
|---|---|---|
| vite-plugin-pwa | 0.20 | Service worker generation, manifest injection, Workbox runtime caching |
| Workbox | (via plugin) | NetworkFirst for API, CacheFirst for static assets — offline resilience |

**Why React over Flutter Web:** The fan app is a PWA that must be installable from a browser URL (QR code on ticket), work offline partially, and load in < 3 seconds on 4G. React PWA with Vite achieves 85 Lighthouse score. Flutter Web produces larger WASM bundles with slower initial paint. Flutter would be preferred for a native mobile app (next phase).

---

## Backend

### Python + FastAPI

| Technology | Version | Rationale |
|---|---|---|
| Python | 3.11 | Free-threaded GIL preview, asyncio improvements, 10–60% performance gains vs 3.9 |
| FastAPI | 0.111 | Async-native, OpenAPI auto-generation, Pydantic v2 integration, sub-ms routing overhead |
| uvicorn + uvloop | 0.29 | Production ASGI server; uvloop replaces asyncio event loop with Cython-optimised version |
| Pydantic v2 | 2.7 | 5–17× faster validation vs v1; used for all request/response models and config |
| pydantic-settings | 2.3 | Reads `.env` and environment variables into typed Settings object |
| structlog | 24.2 | Structured JSON logging for Cloud Logging compatibility |
| tenacity | 8.3 | Exponential retry on Gemini API calls (handles transient 429/503) |
| python-jose | 3.3 | JWT creation and validation for operator auth |
| httpx | 0.27 | Async HTTP client for weather, FIFA, and traffic API calls |

---

## AI Layer

| Technology | Version | Rationale |
|---|---|---|
| Gemini 2.5 Pro | Latest | 1M-token context, native multimodality, 50+ languages, function calling, sub-second generation |
| google-cloud-aiplatform | 1.57 | Vertex AI Python SDK: model deployment, endpoints, pipelines |
| google-generativeai | 0.7 | Gemini API Python SDK: GenerativeModel, FunctionDeclaration, Tool |
| LangGraph | 0.1.14 | Stateful agent orchestration with built-in cycle detection; used for Tournament Ops orchestrator |
| langchain-google-vertexai | 1.0.6 | LangChain ↔ Vertex AI bridge for model inference in LangGraph nodes |

**Why LangGraph over pure ADK:**
LangGraph provides an explicit state machine model with `StateGraph` — ideal for the Tournament Ops Agent which has conditional branching (triage → route/log), parallel node execution (notify multiple agents simultaneously), and cycle detection. ADK provides a higher-level interface with less control over graph topology.

---

## Database Layer

| Technology | Use Case | Rationale |
|---|---|---|
| Firestore | Real-time operational state | Sub-100ms read/write, real-time listeners, document model matches venue hierarchy |
| BigQuery | Analytics + ML training | Petabyte-scale, serverless, streaming inserts, native Vertex AI ML integration |
| Vertex AI Vector Search | Semantic similarity search | < 10ms ANN at scale, managed index updates, direct Vertex AI integration |
| Cloud Storage | RAG documents, ML models, reports | Durable object storage; triggers RAG ingestion on upload |

---

## Messaging + Streaming

| Technology | Use Case | Rationale |
|---|---|---|
| Cloud Pub/Sub | All async inter-service events | 10ms delivery, unlimited scale, exactly-once semantics for critical events |
| Cloud Dataflow | Streaming ETL pipelines | Managed Apache Beam; auto-scales; exactly-once processing for financial-grade reliability |
| Firebase Real-Time Listeners | Frontend live updates | WebSocket-equivalent, integrates with Firestore security rules, works offline |
| Firebase Cloud Messaging | Fan push notifications | Cross-platform (iOS + Android + Web), topic subscriptions, high-priority DND bypass for emergencies |

---

## Infrastructure

| Technology | Use Case | Rationale |
|---|---|---|
| Cloud Run | All services (backend + frontends) | Serverless containers; scale from 0 to 2,000 instances in < 2 minutes; pay-per-use |
| Google Distributed Cloud | On-venue edge processing | CCTV analysis and BLE triangulation at venue; 94% bandwidth reduction vs. cloud-only |
| Docker | Container packaging | Multi-stage builds; non-root user; minimal attack surface |
| Apigee | API Gateway | Enterprise-grade rate limiting, auth, analytics, developer portal |
| Cloud Load Balancing | Global traffic routing | Anycast IPs; routes fans to nearest Cloud Run region |
| Cloud CDN | Static asset serving | Cache-hit ratio > 99% for static assets; < 10ms edge latency |

---

## Security

| Technology | Use Case | Rationale |
|---|---|---|
| Firebase Authentication | Fan + operator identity | Supports anonymous, email, Google Sign-In; Firebase App Check prevents API abuse |
| Cloud IAM + Workload Identity | Service-to-service auth | Zero service account keys in containers; short-lived tokens only |
| Secret Manager | Credentials storage | All API keys, JWT secrets; audit trail on every access |
| Cloud Armor | WAF + DDoS protection | OWASP Top 10 rules; rate limiting by IP; geo-blocking available |
| Security Command Center | Posture monitoring | Continuous detection of misconfigured resources, anomalous API activity |

---

## DevOps + Observability

| Technology | Use Case | Rationale |
|---|---|---|
| GitHub Actions | CI/CD | 3 workflows: CI (lint/test/build), staging deploy (on `develop` push), prod deploy (on tag) |
| Cloud Build | Container builds (optional) | Alternative to GitHub Actions for builds inside GCP network |
| Cloud Monitoring | Metrics + alerting | SLO tracking, latency percentile alerts, auto-paging |
| Cloud Logging | Centralised logs | Structured JSON logs searchable across all Cloud Run services |
| Cloud Trace | Distributed tracing | End-to-end latency breakdown for every API request and Gemini call |
| pytest | Backend tests | 60+ tests across 13 test files; all external services mocked |
| ruff | Python linting | 100× faster than flake8/pylint; replaces both |
| ESLint | TypeScript linting | Standard React TypeScript config |

---

## Third-Party Integrations

| Service | Purpose | Protocol |
|---|---|---|
| OpenWeatherMap One Call 3.0 | Weather per venue | REST, 5-min polling |
| Google Maps Roads API | Real-time traffic speeds | REST, 2-min polling |
| GTFS-RT (per city) | Transit load and positions | Protobuf over HTTP, 1-min polling |
| X (Twitter) Filtered Stream | Social threat signals | Server-sent events, real-time |
| FIFA Official Data API | Live match events | WebSocket, real-time |
| SignAll API | Sign language avatar rendering | REST, per-response |

---

*Next: [Section 13 — Innovation](13_innovation.md)*
