# StadiumIQ — Database Schema Reference

Full SQL DDL for BigQuery is in `database/bigquery_schema.sql`.  
Firestore seed structure is in `database/firestore_seed.py`.

---

## Firestore Document Schemas

### `venues/{venue_id}/operational_state/current`

```typescript
{
  venue_id:              string,
  overall_status:        "NOMINAL" | "ELEVATED" | "CRITICAL",
  active_incident_count: number,
  open_gates:            string[],
  closed_areas:          string[],
  gate_queues: {
    [gate_id: string]: {
      gate_name:           string,
      queue_length:        number,
      wait_minutes:        number,
      scans_per_minute:    number,
      is_open:             boolean,
      predicted_wait_30min: number
    }
  },
  elevators: {
    [elevator_id: string]: { operational: boolean, location: string }
  },
  match: {
    status:    string,
    score:     string,
    home_team: string,
    away_team: string,
    minute:    number | null
  },
  last_updated:          Timestamp
}
```

### `venues/{venue_id}/zones/{zone_id}`

```typescript
{
  zone_id:          string,
  zone_name:        string,
  density_per_sqm:  number,       // Fruin input
  fruin_level:      "A"|"B"|"C"|"D"|"E"|"F",
  people_count:     number,
  capacity:         number,
  trend:            "increasing"|"decreasing"|"stable",
  lat:              number,
  lng:              number,
  width_m:          number,
  height_m:         number,
  updated_at:       Timestamp
}
```

### `venues/{venue_id}/incidents/{incident_id}`

```typescript
{
  incident_id:          string,
  venue_id:             string,
  incident_type:        "MEDICAL"|"SECURITY"|"CROWD"|"FIRE"|"WEATHER"|"EQUIPMENT"|"OTHER",
  severity:             "INFO"|"WARNING"|"HIGH"|"CRITICAL"|"EMERGENCY",
  status:               "OPEN"|"RESPONDING"|"RESOLVED"|"CLOSED",
  location_description: string,
  zone_id:              string | null,
  lat:                  number | null,
  lng:                  number | null,
  description:          string,
  reported_by_fan_id:   string | null,
  responding_team:      string | null,
  ai_summary:           string | null,
  created_at:           Timestamp,
  updated_at:           Timestamp
}
```

### `venues/{venue_id}/parking/{lot_id}`

```typescript
{
  lot_id:                       string,
  lot_name:                     string,
  venue_id:                     string,
  total_spaces:                 number,
  occupied_spaces:              number,
  available_spaces:             number,
  occupancy_pct:                number,   // 0.0–100.0
  accessible_spaces_available:  number,
  ev_chargers_available:        number,
  walking_minutes_to_gate:      number,
  current_entry_rate:           number,
  estimated_full_time:          Timestamp | null,
  price_per_day:                number | null,
  lat:                          number,
  lng:                          number,
  updated_at:                   Timestamp
}
```

### `fan_sessions/{session_id}`

```typescript
{
  session_id:   string,
  fan_id:       string,
  venue_id:     string | null,
  messages: Array<{
    role:      "user" | "assistant",
    content:   string,
    timestamp: Timestamp
  }>,
  section:      string | null,
  row:          string | null,
  seat_number:  string | null,
  created_at:   Timestamp,
  updated_at:   Timestamp
}
```

---

## BigQuery Key Tables (abbreviated)

### `crowd_analytics.density_events`

| Column | Type | Description |
|---|---|---|
| event_id | STRING | UUID |
| venue_id | STRING | Venue identifier |
| zone_id | STRING | Zone within venue |
| timestamp | TIMESTAMP | Partition column |
| density_per_sqm | FLOAT64 | People per m² |
| fruin_level | STRING | A–F classification |
| people_count | INT64 | Estimated occupancy |
| trend | STRING | increasing/decreasing/stable |

### `incident_log.incidents`

| Column | Type | Description |
|---|---|---|
| incident_id | STRING | Primary key |
| venue_id | STRING | Cluster column |
| incident_type | STRING | MEDICAL/SECURITY/etc |
| severity | STRING | INFO→EMERGENCY |
| status | STRING | OPEN→CLOSED |
| created_at | TIMESTAMP | Partition column |
| response_time_seconds | INT64 | OPEN→RESPONDING |
| resolution_time_seconds | INT64 | OPEN→RESOLVED |

### `fan_sessions.session_events`

| Column | Type | Description |
|---|---|---|
| event_id | STRING | Primary key |
| fan_id | STRING | Anonymised fan ID |
| venue_id | STRING | Cluster column |
| timestamp | TIMESTAMP | Partition column |
| intent | STRING | navigation/food/emergency/etc |
| response_latency_ms | INT64 | ARIA response time |
| emergency | BOOL | Emergency interaction flag |
| satisfaction_rating | INT64 | 1–5, nullable |

---

## Vertex AI Vector Search Index

```
Index name:      stadiumiq-vector-index
Dimensions:      768  (text-embedding-004 output)
Distance metric: DOT_PRODUCT_DISTANCE
Update method:   STREAM_UPDATE (real-time ingestion)
Approximate neighbours: 10 (re-ranked to top-5)
```

### Vector namespaces (by corpus)

Each document chunk is stored with metadata allowing corpus-scoped filtering:
```
corpus_type IN (
  "stadium_maps",
  "emergency_procedures",
  "tournament_regulations",
  "venue_faq",
  "medical_sops",
  "transport_schedules",
  "food_menus",
  "accessibility_guide"
)
```
