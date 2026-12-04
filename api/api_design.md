# StadiumIQ — REST API Design

**Base URL:** `https://api.stadiumiq.ai/api/v1`  
**Auth:** Firebase ID token or internal operator JWT via `Authorization: Bearer <token>`  
**Format:** JSON request/response bodies. All timestamps ISO 8601 UTC.

---

## Authentication

| Endpoint | Method | Auth | Description |
|---|---|---|---|
| (Firebase Auth) | — | — | Fans authenticate via Firebase client SDK |
| (Internal JWT) | — | — | Operators use `create_internal_token()` from auth_service |

Custom claims on Firebase tokens set the `role` field (registered_fan → tournament_director).

---

## Chat — ARIA Fan Assistant

### POST `/chat`
Send a message to ARIA.

**Auth:** Any (anonymous fans get limited rate limit)

**Request:**
```json
{
  "message": "How do I get to Section 214?",
  "session_id": "uuid-optional-for-continuity",
  "venue_id": "dallas_att",
  "language": null,
  "image_url": null
}
```

**Response:**
```json
{
  "session_id": "6f3a9c12-...",
  "reply": "Head through Gate C, take Escalator E-3 to Level 2...",
  "sources": ["stadium_maps: dallas_att_l2_floor_plan"],
  "suggested_actions": ["Find nearest restroom", "View stadium map"],
  "emergency": false,
  "latency_ms": 847
}
```

**WebSocket:** `ws://api.stadiumiq.ai/api/v1/chat/ws/{session_id}`  
Client sends JSON `{message, venue_id}`, server streams `{type: "chunk", content: "..."}` then `{type: "done"}`.

---

## Crowd Intelligence

### GET `/crowd/{venue_id}/heatmap`
Live crowd density for all zones.

**Auth:** Any  
**Refresh:** Data updated every 30 seconds from IoT sensors.

**Response:**
```json
{
  "venue_id": "dallas_att",
  "timestamp": "2026-06-14T22:30:00Z",
  "overall_occupancy_pct": 90.3,
  "hotspot_count": 2,
  "critical_zone_count": 0,
  "zones": [
    {
      "zone_id": "ZONE_07",
      "zone_name": "Corridor D-West",
      "density_per_sqm": 1.18,
      "fruin_level": "D",
      "people_count": 590,
      "capacity": 500,
      "trend": "increasing",
      "lat": 32.747,
      "lng": -97.094,
      "width_m": 50.0,
      "height_m": 50.0,
      "timestamp": "2026-06-14T22:29:58Z"
    }
  ]
}
```

### GET `/crowd/{venue_id}/queues`
Gate queue status. Optional `?gate_id=GATE_C` filter.

### POST `/crowd/{venue_id}/reroute`
Trigger crowd rerouting (operator+). Query params: `from_zone`, `to_zone`.

---

## Incidents

### POST `/incidents`
Report a new incident. Available to all authenticated users.

**Request:**
```json
{
  "venue_id": "dallas_att",
  "incident_type": "MEDICAL",
  "location_description": "Section 214, Row G",
  "zone_id": "ZONE_L2_S214",
  "lat": 32.7475,
  "lng": -97.0941,
  "description": "Fan has collapsed and is unresponsive.",
  "severity": "HIGH"
}
```

**Response:** `201 Created`
```json
{
  "incident_id": "INC-2026-DAL-00847",
  "venue_id": "dallas_att",
  "incident_type": "MEDICAL",
  "status": "OPEN",
  "severity": "HIGH",
  "location_description": "Section 214, Row G",
  "description": "Fan has collapsed and is unresponsive.",
  "created_at": "2026-06-14T22:34:11Z",
  "updated_at": "2026-06-14T22:34:11Z"
}
```

### GET `/incidents/{venue_id}` — Operator+
### GET `/incidents/{venue_id}/{incident_id}` — Fan (own) or Operator
### PATCH `/incidents/{venue_id}/{incident_id}` — Operator+

**PATCH Request:**
```json
{ "status": "RESPONDING", "responding_team": "Medical Team Alpha" }
```

---

## Match & Weather

### GET `/match/{venue_id}/current`
Live match data (score, minute, events, lineup).

### GET `/match/{venue_id}/weather`
Current weather at venue with heat stress indicator.

### GET `/match/schedule`
Full tournament schedule. Optional: `?venue_id=dallas_att`, `?team=Brazil`.

---

## Parking

### GET `/parking/{venue_id}`
All parking lots with real-time occupancy.

### GET `/parking/{venue_id}/recommend`
AI-ranked lot recommendations. Optional: `?section=214`, `?accessible=true`, `?ev_charging=true`.

---

## Alerts

### GET `/alerts/{venue_id}` — Operator+
Unacknowledged alerts, sorted by severity.

### PATCH `/alerts/{venue_id}/{alert_id}/acknowledge` — Operator+
```json
{ "acknowledged_by": "operator-001" }
```

---

## Sustainability

### GET `/sustainability/{venue_id}/snapshot`
Live sustainability KPIs (energy, carbon, water, waste, score).

### GET `/sustainability/{venue_id}/energy`
Energy analytics. Optional: `?hours=24` (1–168).

---

## Navigation

### POST `/navigation/{venue_id}`
Indoor turn-by-turn directions.

**Request:**
```json
{
  "from_location": "Gate C",
  "to_location": "Section 214, Row G",
  "accessibility_required": false,
  "avoid_crowds": true
}
```

**Response:**
```json
{
  "from_location": "Gate C",
  "to_location": "Section 214, Row G",
  "total_distance_m": 137.0,
  "estimated_minutes": 4.3,
  "crowd_warning": "Route avoids Corridor B (Level D density).",
  "steps": [
    {
      "step_number": 1,
      "instruction": "Head north along the main concourse.",
      "distance_m": 45.0,
      "landmark": "FIFA 2026 banner on your left."
    }
  ]
}
```

---

## Tournament Operations

### GET `/operations/{venue_id}/status` — Operator+
Current operational status summary (incident count, alert count, match status).

### GET `/operations/{venue_id}/brief` — Operator+
Latest AI executive brief text.

### POST `/operations/{venue_id}/brief/generate` — Director+
Force-generate a new brief immediately.

### POST `/operations/{venue_id}/emergency` — Operator+
Trigger emergency orchestration across all agents.

---

## Error Responses

All errors return:
```json
{
  "error": "Not Found",
  "detail": "Incident INC-999 not found in venue dallas_att.",
  "request_id": "a3f92b"
}
```

| Status | Meaning |
|---|---|
| 400 | Bad request (validation error) |
| 401 | Missing or invalid token |
| 403 | Insufficient role for this endpoint |
| 404 | Resource not found |
| 422 | Request body validation failed (Pydantic) |
| 429 | Rate limit exceeded |
| 500 | Internal server error |

---

## Rate Limits (enforced by Apigee)

| Tier | Requests / minute |
|---|---|
| Anonymous fan | 60 |
| Registered fan | 300 |
| Operator / staff | 3,000 |
| Service account | Unlimited |
