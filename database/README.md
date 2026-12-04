# StadiumIQ — Database Setup

## Firestore (Operational real-time state)

```bash
# Local emulator (included in docker-compose)
docker compose up firestore-emulator

# Seed demo data against emulator
FIRESTORE_EMULATOR_HOST=localhost:8200 \
  python database/firestore_seed.py --project stadiumiq-dev

# Seed against real GCP project
python database/firestore_seed.py --project stadiumiq-prod
```

### Collection structure
```
venues/{venue_id}/
  operational_state/current   ← master venue status
  zones/{zone_id}             ← live crowd density (30s refresh)
  incidents/{incident_id}     ← active incidents
  alerts/{alert_id}           ← unacknowledged alerts
  parking/{lot_id}            ← real-time lot occupancy
  match/current               ← live match data
  equipment/{asset_id}        ← equipment health
  signage/{sign_id}           ← digital signage messages
fan_sessions/{session_id}     ← ARIA conversation context
```

## BigQuery (Analytics and ML training)

```bash
# Create all datasets and tables
bash database/bigquery_setup.sh stadiumiq-prod

# Or for dev/staging
bash database/bigquery_setup.sh stadiumiq-dev
```

### Datasets
| Dataset | Purpose | Partition | Cluster |
|---|---|---|---|
| `crowd_analytics` | IoT density events, gate scans, predictions | timestamp | venue_id, zone_id |
| `incident_log` | All incidents and timelines | created_at | venue_id, type, severity |
| `energy_telemetry` | Smart meter readings, HVAC setpoints | timestamp | venue_id, system_type |
| `fan_sessions` | ARIA interactions and feedback | timestamp | venue_id, intent |
| `sustainability_metrics` | Per-match carbon/water/waste summary | match_date | venue_id |
| `parking_events` | Lot occupancy history | timestamp | venue_id, lot_id |
| `maintenance_history` | Work orders and asset telemetry | created_at | venue_id, priority |

## Vertex AI Vector Search

Vector index for semantic similarity is managed via the RAG ingestion pipeline.
See `backend/app/rag/ingestion.py` for setup and `docs/06_rag_architecture.md` for design.
