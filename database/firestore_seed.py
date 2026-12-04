"""
StadiumIQ — Firestore Seed Script
Populates Firestore with realistic demo data for local development.

Usage:
  # Against emulator (default):
  FIRESTORE_EMULATOR_HOST=localhost:8200 python database/firestore_seed.py

  # Against real project:
  python database/firestore_seed.py --project stadiumiq-prod
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.cloud import firestore

# ── CLI ───────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser(description="Seed Firestore with StadiumIQ demo data")
parser.add_argument("--project",  default="stadiumiq-dev",  help="GCP project ID")
parser.add_argument("--venue-id", default="demo_stadium",   help="Venue to seed")
parser.add_argument("--wipe",     action="store_true",      help="Delete existing docs first")
args = parser.parse_args()

db = firestore.Client(project=args.project)
VENUE = args.venue_id
NOW   = datetime.now(timezone.utc)

print(f"Seeding Firestore  project={args.project}  venue={VENUE}")

# ── Helpers ────────────────────────────────────────────────────────────────────

def venue_ref(*path_parts: str):
    """Return a Firestore DocumentReference under venues/{VENUE}/..."""
    ref = db.collection("venues").document(VENUE)
    parts = list(path_parts)
    while parts:
        ref = ref.collection(parts.pop(0)).document(parts.pop(0) if parts else "doc")
    return ref

def set_doc(ref, data: dict, merge: bool = False):
    ref.set(data, merge=merge)
    print(f"  ✓ {ref.path}")

# ── 1. Venue operational state ────────────────────────────────────────────────
print("\n[1/7] Operational state")
set_doc(
    db.collection("venues").document(VENUE)
      .collection("operational_state").document("current"),
    {
        "venue_id":             VENUE,
        "overall_status":       "NOMINAL",
        "active_incident_count": 0,
        "open_gates":           ["GATE_A", "GATE_B", "GATE_C", "GATE_D"],
        "closed_areas":         [],
        "gate_queues": {
            "GATE_A": {"gate_name": "Gate A — North",     "queue_length": 45,  "wait_minutes": 6.0,  "scans_per_minute": 18.0, "is_open": True, "predicted_wait_30min": 4.0},
            "GATE_B": {"gate_name": "Gate B — South",     "queue_length": 120, "wait_minutes": 18.0, "scans_per_minute": 12.0, "is_open": True, "predicted_wait_30min": 22.0},
            "GATE_C": {"gate_name": "Gate C — East",      "queue_length": 30,  "wait_minutes": 3.5,  "scans_per_minute": 22.0, "is_open": True, "predicted_wait_30min": 3.0},
            "GATE_D": {"gate_name": "Gate D — Accessible","queue_length": 8,   "wait_minutes": 1.5,  "scans_per_minute": 8.0,  "is_open": True, "predicted_wait_30min": 1.5},
        },
        "elevators": {
            "L2-E3": {"operational": True,  "location": "Level 2 South"},
            "L2-E4": {"operational": True,  "location": "Level 2 North"},
            "L3-E1": {"operational": False, "location": "Level 3 West — OUT OF SERVICE"},
        },
        "match": {
            "status": "live",
            "score":  "2–1",
            "home_team": "Brazil",
            "away_team": "Mexico",
            "minute": 67,
        },
        "last_updated": NOW,
    }
)

# ── 2. Zones / crowd density ──────────────────────────────────────────────────
print("\n[2/7] Crowd zones (10 zones)")
ZONES = [
    ("ZONE_01", "North Concourse L1",   0.15, "A", 500,  32.7473, -97.0945),
    ("ZONE_02", "South Concourse L1",   0.28, "A", 800,  32.7474, -97.0944),
    ("ZONE_03", "East Concourse L1",    0.45, "B", 600,  32.7475, -97.0943),
    ("ZONE_04", "West Concourse L1",    0.65, "B", 700,  32.7473, -97.0942),
    ("ZONE_05", "North Concourse L2",   0.88, "C", 900,  32.7472, -97.0941),
    ("ZONE_06", "Gate B Approach",      1.02, "C", 400,  32.7471, -97.0945),
    ("ZONE_07", "Corridor D-West",      1.18, "D", 500,  32.7470, -97.0944),
    ("ZONE_08", "South Stand Lower",    0.50, "B", 300,  32.7469, -97.0943),
    ("ZONE_09", "East Stand Lower",     0.32, "B", 600,  32.7468, -97.0942),
    ("ZONE_10", "Family Zone",          0.20, "A", 450,  32.7467, -97.0941),
]
for zid, name, density, level, cap, lat, lng in ZONES:
    set_doc(
        db.collection("venues").document(VENUE).collection("zones").document(zid),
        {
            "zone_id": zid, "zone_name": name,
            "density_per_sqm": density, "fruin_level": level,
            "people_count": int(density * cap * 0.6),
            "capacity": cap, "trend": "stable",
            "lat": lat, "lng": lng,
            "width_m": 50.0, "height_m": 50.0,
            "updated_at": NOW,
        }
    )

# ── 3. Parking lots ───────────────────────────────────────────────────────────
print("\n[3/7] Parking lots (4 lots)")
LOTS = [
    ("LOT_A", "Lot A — North (Premium)", 800,  712,  6,  12, 5.0,  45.0, 32.7490, -97.0960),
    ("LOT_B", "Lot B — East",            1200, 684,  14, 8,  9.0,  30.0, 32.7480, -97.0920),
    ("LOT_C", "Lot C — South (Budget)",  2000, 890,  20, 4,  14.0, 20.0, 32.7450, -97.0950),
    ("LOT_D", "Lot D — Accessible Only", 120,  48,   72, 6,  3.0,  0.0,  32.7470, -97.0965),
]
for lid, name, total, occupied, accessible, ev, walk, price, lat, lng in LOTS:
    avail = total - occupied
    set_doc(
        db.collection("venues").document(VENUE).collection("parking").document(lid),
        {
            "lot_id": lid, "lot_name": name, "venue_id": VENUE,
            "total_spaces": total, "occupied_spaces": occupied,
            "available_spaces": avail,
            "occupancy_pct": round(occupied / total * 100, 1),
            "accessible_spaces_available": accessible,
            "ev_chargers_available": ev,
            "walking_minutes_to_gate": walk,
            "price_per_day": price,
            "current_entry_rate": 5,
            "lat": lat, "lng": lng,
            "updated_at": NOW,
        }
    )

# ── 4. Live match ─────────────────────────────────────────────────────────────
print("\n[4/7] Live match data")
set_doc(
    db.collection("venues").document(VENUE).collection("match").document("current"),
    {
        "match_id":   "MATCH_2026_GRP_001",
        "venue_id":   VENUE,
        "home_team":  "Brazil",
        "away_team":  "Mexico",
        "home_score": 2,
        "away_score": 1,
        "status":     "live",
        "minute":     67,
        "kickoff_time": datetime(2026, 6, 14, 19, 0, tzinfo=timezone.utc),
        "attendance": 67240,
        "events": [
            {"event_id": "EVT001", "minute": 23, "event_type": "goal",
             "team": "Brazil", "player_name": "Vinícius Jr.",
             "description": "Vinícius Jr. opens the scoring with a left-foot finish."},
            {"event_id": "EVT002", "minute": 41, "event_type": "goal",
             "team": "Mexico", "player_name": "Raúl Jiménez",
             "description": "Jiménez equalises from the penalty spot."},
            {"event_id": "EVT003", "minute": 58, "event_type": "goal",
             "team": "Brazil", "player_name": "Rodrygo",
             "description": "Rodrygo puts Brazil back in front with a header."},
        ],
        "updated_at": NOW,
    }
)

# ── 5. Alerts ─────────────────────────────────────────────────────────────────
print("\n[5/7] Active alerts (3)")
ALERTS = [
    ("ALT001", "WARNING",   "GATE_QUEUE_EXCESSIVE",   "Gate B Queue — 18 min wait",
     "Gate B queue has 120 fans with an 18-minute wait. Consider opening overflow lane.", "GATE_B"),
    ("ALT002", "HIGH",      "CROWD_DENSITY_ELEVATED", "Zone D corridor approaching Level D",
     "Zone D corridor density at 1.18 p/m² (Fruin Level D). Rerouting recommended.", "ZONE_07"),
    ("ALT003", "INFO",      "PARKING_LOT_FILLING",    "Lot A at 89% capacity",
     "Lot A is 89% full. Estimated to reach capacity in 22 minutes.", None),
]
for aid, sev, atype, title, msg, zone in ALERTS:
    set_doc(
        db.collection("venues").document(VENUE).collection("alerts").document(aid),
        {
            "alert_id": aid, "venue_id": VENUE,
            "severity": sev, "alert_type": atype,
            "title": title, "message": msg,
            "zone_id": zone, "created_at": NOW,
            "acknowledged": False,
        }
    )

# ── 6. Equipment health ───────────────────────────────────────────────────────
print("\n[6/7] Equipment health (5 assets)")
EQUIPMENT = [
    ("TURNSTILE_GATE_B_047", "Turnstile",  "Gate B2",     False, True,  {"current_draw_a": 8.4,  "temperature_c": 42.0, "cycle_count": 12450}),
    ("ESCALATOR_L1_E3",      "Escalator",  "Level 1 East",True,  False, {"vibration_mm_s": 0.8,  "temperature_c": 38.0, "cycle_count": 3200}),
    ("HVAC_ZONE_07_UNIT_2",  "HVAC Unit",  "Zone 7",      False, False, {"temperature_c": 21.5,  "co2_ppm": 890}),
    ("GENERATOR_MAIN_01",    "Generator",  "Plant Room B",True,  False, {"temperature_c": 58.0,  "vibration_mm_s": 1.2, "fuel_pct": 87}),
    ("AED_L2_S09",           "AED Unit",   "Level 2 S9",  True,  True,  {"battery_pct": 92,      "last_checked_days_ago": 12}),
]
for aid, atype, loc, is_safety, has_anomaly, readings in EQUIPMENT:
    set_doc(
        db.collection("venues").document(VENUE).collection("equipment").document(aid),
        {
            "asset_id": aid, "asset_type": atype, "asset_name": f"{atype} {aid.split('_')[-1]}",
            "location": loc, "venue_id": VENUE,
            "is_safety_critical": is_safety, "has_anomaly": has_anomaly,
            "readings": readings,
            "health_score": 0.6 if has_anomaly else 0.9,
            "failure_probability_4h": 0.25 if has_anomaly else 0.05,
            "last_maintenance": (NOW - timedelta(days=14)).isoformat(),
            "anomaly_history": [{"timestamp": (NOW - timedelta(hours=2)).isoformat(), "type": "sensor_spike"}] if has_anomaly else [],
            "updated_at": NOW,
        }
    )

# ── 7. Signage ────────────────────────────────────────────────────────────────
print("\n[7/7] Digital signage (4 signs)")
SIGNS = [
    ("SIGN_GATE_A_01", "Gate A North: Entry open — use Gates C & D for shorter queues"),
    ("SIGN_GATE_B_01", "Gate B: Queue approx 18 min — Gates A and C available with shorter wait"),
    ("SIGN_CONCOURSE_L2_01", "Brazil 2 — Mexico 1 | 67' LIVE | Visit Stand 14 for halal options"),
    ("SIGN_PARKING_MAIN", "Lot A NEARLY FULL | Lot B (9 min): 516 spaces | Lot C (14 min): 1,110 spaces"),
]
for sid, msg in SIGNS:
    set_doc(
        db.collection("venues").document(VENUE).collection("signage").document(sid),
        {"sign_id": sid, "venue_id": VENUE, "message": msg, "duration_seconds": 30, "updated_at": NOW}
    )

# ── Done ───────────────────────────────────────────────────────────────────────
print(f"\n✅  Firestore seed complete for venue='{VENUE}'")
print("   Run the backend and open the Command Center to see live data.")
