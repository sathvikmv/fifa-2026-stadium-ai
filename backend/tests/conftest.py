"""
StadiumIQ — pytest fixtures shared across all test modules.
Uses FastAPI TestClient and mocks all external Google Cloud services
so tests run fully offline without any GCP credentials.
"""
from __future__ import annotations

import os
import json
from datetime import datetime, timezone
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient

# ── Force test environment BEFORE app is imported ────────────────────────────
os.environ.setdefault("ENVIRONMENT",           "development")
os.environ.setdefault("GOOGLE_CLOUD_PROJECT",  "stadiumiq-test")
os.environ.setdefault("JWT_SECRET_KEY",        "test-secret-key-that-is-32-chars!!")
os.environ.setdefault("GEMINI_MODEL",          "gemini-2.5-pro")
os.environ.setdefault("LOG_LEVEL",             "WARNING")
os.environ.setdefault("FIRESTORE_EMULATOR_HOST", "localhost:8200")
os.environ.setdefault("PUBSUB_EMULATOR_HOST",    "localhost:8085")


# ── Mock Gemini / Vertex AI before importing app ─────────────────────────────

MOCK_GEMINI_REPLY = "This is a test response from the mock Gemini model."

def _make_mock_model():
    """Return a MagicMock that behaves like GenerativeModel."""
    mock_part = MagicMock()
    mock_part.text = MOCK_GEMINI_REPLY
    mock_part.function_call = None

    mock_candidate = MagicMock()
    mock_candidate.content.parts = [mock_part]

    mock_response = MagicMock()
    mock_response.text = MOCK_GEMINI_REPLY
    mock_response.candidates = [mock_candidate]
    mock_response.usage_metadata = MagicMock(
        prompt_token_count=100, candidates_token_count=50
    )

    model = MagicMock()
    model.generate_content.return_value = mock_response
    model.start_chat.return_value = MagicMock(
        send_message=MagicMock(return_value=mock_response)
    )
    return model


@pytest.fixture(autouse=True, scope="session")
def mock_vertex_ai():
    """Patch all Vertex AI / Gemini SDK calls for the entire test session."""
    with patch("vertexai.init"), \
         patch("vertexai.generative_models.GenerativeModel", return_value=_make_mock_model()), \
         patch("google.cloud.aiplatform.init"):
        yield


@pytest.fixture(autouse=True, scope="session")
def mock_firebase():
    """Patch Firebase Admin SDK initialisation."""
    with patch("firebase_admin.initialize_app"), \
         patch("firebase_admin.get_app", side_effect=ValueError("not init")), \
         patch("firebase_admin.credentials.ApplicationDefault"):
        yield


# ── Firestore mock fixtures ───────────────────────────────────────────────────

NOW = datetime.now(timezone.utc)

DEMO_OPERATIONAL_STATE = {
    "venue_id": "demo_stadium",
    "overall_status": "NOMINAL",
    "active_incident_count": 0,
    "open_gates": ["GATE_A", "GATE_B", "GATE_C"],
    "closed_areas": [],
    "gate_queues": {
        "GATE_A": {"gate_name": "Gate A", "queue_length": 45, "wait_minutes": 6.0,
                   "scans_per_minute": 18.0, "is_open": True, "predicted_wait_30min": 4.0},
        "GATE_B": {"gate_name": "Gate B", "queue_length": 30, "wait_minutes": 4.5,
                   "scans_per_minute": 20.0, "is_open": True, "predicted_wait_30min": 3.0},
    },
    "elevators": {"L2-E3": {"operational": True}},
    "match": {"status": "live", "score": "2-1"},
    "last_updated": NOW,
}

DEMO_MATCH = {
    "match_id": "MATCH_2026_GRP_001",
    "venue_id": "demo_stadium",
    "home_team": "Brazil",
    "away_team": "Mexico",
    "home_score": 2,
    "away_score": 1,
    "status": "live",
    "minute": 67,
    "kickoff_time": datetime(2026, 6, 14, 19, 0, tzinfo=timezone.utc),
    "attendance": 67240,
    "events": [],
    "updated_at": NOW,
}

DEMO_ZONES = [
    {
        "zone_id": f"ZONE_{i:02d}", "zone_name": f"Zone {i}",
        "density_per_sqm": 0.3 * i, "fruin_level": "A" if i < 3 else "B",
        "people_count": 200 * i, "capacity": 800,
        "trend": "stable", "lat": 32.747 + i * 0.001, "lng": -97.094,
        "width_m": 50.0, "height_m": 50.0, "updated_at": NOW,
    }
    for i in range(1, 6)
]

DEMO_PARKING_LOTS = [
    {
        "lot_id": "LOT_A", "lot_name": "Lot A", "venue_id": "demo_stadium",
        "total_spaces": 800, "occupied_spaces": 600, "available_spaces": 200,
        "occupancy_pct": 75.0, "accessible_spaces_available": 6,
        "ev_chargers_available": 4, "walking_minutes_to_gate": 5.0,
        "current_entry_rate": 5, "lat": 32.749, "lng": -97.096,
    },
    {
        "lot_id": "LOT_B", "lot_name": "Lot B", "venue_id": "demo_stadium",
        "total_spaces": 1200, "occupied_spaces": 500, "available_spaces": 700,
        "occupancy_pct": 41.7, "accessible_spaces_available": 14,
        "ev_chargers_available": 8, "walking_minutes_to_gate": 9.0,
        "current_entry_rate": 10, "lat": 32.748, "lng": -97.092,
    },
]


def _make_firestore_mock():
    """Return a fully-wired AsyncMock of FirestoreService."""
    mock = AsyncMock()
    mock.get_operational_state.return_value = DEMO_OPERATIONAL_STATE
    mock.get_all_zones.return_value = DEMO_ZONES
    mock.get_zone.return_value = DEMO_ZONES[0]
    mock.get_parking_lots.return_value = DEMO_PARKING_LOTS
    mock.get_live_match.return_value = DEMO_MATCH
    mock.get_active_incidents.return_value = []
    mock.get_active_alerts.return_value = []
    mock.get_fan_session.return_value = None
    mock.create_incident.return_value = "INC_TEST_001"
    mock.update_incident.return_value = None
    mock.get_incident.return_value = {
        "incident_id": "INC_TEST_001", "venue_id": "demo_stadium",
        "incident_type": "MEDICAL", "status": "OPEN", "severity": "HIGH",
        "location_description": "Section 214", "description": "Test incident",
        "created_at": NOW, "updated_at": NOW,
    }
    mock.create_alert.return_value = "ALT_TEST_001"
    mock.get_equipment_anomalies.return_value = []
    mock.upsert_fan_session.return_value = None
    mock.append_chat_message.return_value = None
    mock.update_operational_state.return_value = None
    mock.update_zone_density.return_value = None
    mock.update_parking_lot.return_value = None
    mock.update_match.return_value = None
    mock.acknowledge_alert.return_value = None
    return mock


@pytest.fixture
def mock_firestore():
    """Patch FirestoreService used by routers and agents."""
    fs = _make_firestore_mock()
    with patch("app.services.firestore_service.FirestoreService", return_value=fs), \
         patch("app.routers.crowd.FirestoreService",        return_value=fs), \
         patch("app.routers.incidents.FirestoreService",    return_value=fs), \
         patch("app.routers.match.FirestoreService",        return_value=fs), \
         patch("app.routers.parking.FirestoreService",      return_value=fs), \
         patch("app.routers.alerts.FirestoreService",       return_value=fs), \
         patch("app.routers.sustainability.FirestoreService", return_value=fs), \
         patch("app.routers.operations.FirestoreService",   return_value=fs), \
         patch("app.agents.aria_agent.FirestoreService",    return_value=fs):
        yield fs


@pytest.fixture
def mock_pubsub():
    """Patch PubSubService — suppress all Pub/Sub publishes."""
    ps = MagicMock()
    ps.publish_agent_alert.return_value = "msg_001"
    ps.publish_emergency_broadcast.return_value = "msg_002"
    ps.publish_operational_command.return_value = "msg_003"
    ps.publish_crowd_event.return_value = None
    ps.publish_ticket_scan.return_value = None
    with patch("app.services.pubsub_service.PubSubService", return_value=ps), \
         patch("app.routers.incidents.PubSubService",       return_value=ps), \
         patch("app.agents.base_agent.PubSubService",       return_value=ps):
        yield ps


@pytest.fixture
def mock_bigquery():
    """Patch BigQueryService — return empty/default data."""
    bq = MagicMock()
    bq.get_crowd_peak_zones.return_value = []
    bq.get_incident_stats.return_value = {"rows": []}
    bq.get_energy_summary.return_value = {
        "total_consumption_kwh": 2300, "total_solar_kwh": 414,
        "avg_carbon_intensity": 142, "renewable_pct": 18.0,
    }
    bq.get_fan_engagement_stats.return_value = {}
    bq.insert_crowd_event.return_value = None
    bq.insert_incident.return_value = None
    bq.insert_fan_session_event.return_value = None
    bq.insert_energy_telemetry.return_value = None
    with patch("app.services.bigquery_service.BigQueryService", return_value=bq), \
         patch("app.routers.crowd.BigQueryService",             return_value=bq), \
         patch("app.routers.incidents.BigQueryService",         return_value=bq), \
         patch("app.routers.sustainability.BigQueryService",    return_value=bq):
        yield bq


# ── FastAPI test client ───────────────────────────────────────────────────────

@pytest.fixture
def client(mock_firestore, mock_pubsub, mock_bigquery) -> Generator:
    """Synchronous TestClient with all external services mocked."""
    from app.main import app
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


@pytest.fixture
def operator_client(client) -> TestClient:
    """TestClient pre-configured with a valid operator JWT token."""
    from app.services.auth_service import create_internal_token
    from app.models.schemas import UserRole
    token = create_internal_token(
        subject="test-operator-001",
        role=UserRole.VENUE_DIRECTOR,
        extra={"name": "Test Operator"},
    )
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client
