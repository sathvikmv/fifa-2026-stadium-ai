"""
Tests for /api/v1/incidents endpoints.
"""
import pytest


VALID_INCIDENT = {
    "venue_id": "demo_stadium",
    "incident_type": "MEDICAL",
    "location_description": "Section 214, Row G",
    "zone_id": "ZONE_07",
    "description": "Fan has collapsed and is unresponsive.",
    "severity": "HIGH",
}


def test_create_incident_as_anonymous(client):
    resp = client.post("/api/v1/incidents", json=VALID_INCIDENT)
    assert resp.status_code == 201
    data = resp.json()
    assert data["incident_id"] == "INC_TEST_001"
    assert data["incident_type"] == "MEDICAL"
    assert data["status"] == "OPEN"
    assert data["severity"] == "HIGH"


def test_create_incident_publishes_alert(client, mock_pubsub):
    client.post("/api/v1/incidents", json=VALID_INCIDENT)
    mock_pubsub.publish_agent_alert.assert_called_once()
    call_kwargs = mock_pubsub.publish_agent_alert.call_args.kwargs
    assert call_kwargs["venue_id"] == "demo_stadium"
    assert call_kwargs["severity"] == "HIGH"


def test_create_emergency_broadcasts(client, mock_pubsub):
    emergency = {**VALID_INCIDENT, "severity": "EMERGENCY"}
    resp = client.post("/api/v1/incidents", json=emergency)
    assert resp.status_code == 201
    # Emergency should also trigger broadcast
    mock_pubsub.publish_emergency_broadcast.assert_called_once()


def test_create_incident_requires_description(client):
    bad = {**VALID_INCIDENT, "description": "ab"}  # too short
    resp = client.post("/api/v1/incidents", json=bad)
    assert resp.status_code == 422


def test_create_incident_requires_venue_id(client):
    bad = {k: v for k, v in VALID_INCIDENT.items() if k != "venue_id"}
    resp = client.post("/api/v1/incidents", json=bad)
    assert resp.status_code == 422


def test_list_incidents_requires_operator(client):
    resp = client.get("/api/v1/incidents/demo_stadium")
    assert resp.status_code == 403


def test_list_incidents_as_operator(operator_client):
    resp = operator_client.get("/api/v1/incidents/demo_stadium")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_get_incident_by_id(client, mock_firestore):
    mock_firestore.get_incident.return_value["reported_by_fan_id"] = "anonymous"
    resp = client.get("/api/v1/incidents/demo_stadium/INC_TEST_001")
    # Anonymous fan should get 403 unless it's their own incident
    assert resp.status_code in (200, 403)


def test_update_incident_status_as_operator(operator_client, mock_firestore):
    resp = operator_client.patch(
        "/api/v1/incidents/demo_stadium/INC_TEST_001",
        json={"status": "RESPONDING"},
    )
    assert resp.status_code == 200
    mock_firestore.update_incident.assert_called_once()


def test_update_incident_empty_body_rejected(operator_client):
    resp = operator_client.patch(
        "/api/v1/incidents/demo_stadium/INC_TEST_001",
        json={},
    )
    assert resp.status_code == 400
