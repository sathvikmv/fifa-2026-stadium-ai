# StadiumIQ — System Architecture Reference

The complete system architecture diagram and component descriptions live in `docs/11_architecture.md`.

This file contains the **component inventory** used for deployment planning.

---

## Cloud Run Services

| Service Name | Image | Purpose | Min | Max |
|---|---|---|---|---|
| `stadiumiq-backend` | `gcr.io/PROJECT/stadiumiq-backend` | FastAPI — all API routes + agents | 2 | 200 |
| `stadiumiq-command-center` | `gcr.io/PROJECT/stadiumiq-command-center` | Operator React dashboard | 1 | 10 |
| `stadiumiq-fan-app` | `gcr.io/PROJECT/stadiumiq-fan-app` | Fan React PWA | 2 | 100 |

## Pub/Sub Topics

| Topic | Publisher | Subscribers | Message Rate (peak) |
|---|---|---|---|
| `crowd-density-events` | IoT bridge | Dataflow, Crowd Agent | ~3,000/min |
| `cctv-anomaly-alerts` | Edge nodes | Security Agent, Medical Agent | ~10/min |
| `ticket-scan-events` | Gate scanners | Crowd Agent, Security Agent | ~750/min |
| `parking-sensor-events` | Parking IoT | Parking Agent, Dataflow | ~200/min |
| `agent-alerts` | All domain agents | Tournament Ops Agent | ~50/min |
| `operational-commands` | Tournament Ops Agent | All domain agents | ~20/min |
| `emergency-broadcasts` | Tournament Ops Agent | All agents, ARIA, Signage | ~1/incident |
| `match-events` | FIFA Data API bridge | ARIA, Tournament Ops | ~5/min |

## Firestore Collections

```
venues/{venue_id}/
  operational_state/current   1 doc — master status
  zones/{zone_id}            ~20 docs per venue
  incidents/{incident_id}    Variable — active incidents
  alerts/{alert_id}          Variable — unacked alerts
  parking/{lot_id}           4–10 docs per venue
  match/current              1 doc per active match
  equipment/{asset_id}       ~200 docs per venue
  signage/{sign_id}          ~50 docs per venue
fan_sessions/{session_id}    ~47,000 active during match
```

## Vertex AI Resources

| Resource | ID Pattern | Purpose |
|---|---|---|
| Gemini endpoint | `gemini-2.5-pro` | All agent generation |
| Crowd model endpoint | `crowd-congestion-v{n}` | Zone density predictions |
| Medical model endpoint | `medical-incident-v{n}` | Incident risk scoring |
| Equipment model endpoint | `equipment-failure-v{n}` | Maintenance predictions |
| Energy model endpoint | `energy-demand-v{n}` | Load forecasting |
| Vector Search Index | `stadiumiq-vector-index` | Semantic similarity |
| Search Data Stores | `stadiumiq-{corpus}-store` | 8 RAG corpora |

## Service Account Permissions

| Service Account | IAM Roles |
|---|---|
| `stadiumiq-backend-sa` | `aiplatform.user`, `datastore.user`, `pubsub.publisher`, `pubsub.subscriber`, `bigquery.dataEditor`, `storage.objectViewer`, `secretmanager.secretAccessor` |
| `stadiumiq-frontend-sa` | `storage.objectViewer` (static assets only) |
| `stadiumiq-cicd-sa` | `run.admin`, `storage.admin`, `artifactregistry.admin` |
