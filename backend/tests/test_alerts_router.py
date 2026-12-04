"""
Tests for /api/v1/alerts endpoints.
"""
import pytest


def test_get_alerts_requires_operator(client):
    resp = client.get("/api/v1/alerts/demo_stadium")
    assert resp.status_code == 403


def test_get_alerts_as_operator_returns_list(operator_client, mock_firestore):
    from datetime import datetime, timezone
    mock_firestore.get_active_alerts.return_value = [
        {
            "alert_id": "ALT001", "venue_id": "demo_stadium",
            "severity": "WARNING", "alert_type": "GATE_QUEUE_EXCESSIVE",
            "title": "Gate B queue", "message": "18 min wait at Gate B.",
            "zone_id": "GATE_B", "created_at": datetime.now(timezone.utc),
            "acknowledged": False,
        }
    ]
    resp = operator_client.get("/api/v1/alerts/demo_stadium")
    assert resp.status_code == 200
    alerts = resp.json()
    assert isinstance(alerts, list)
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "WARNING"


def test_get_alerts_fallback_demo(operator_client, mock_firestore):
    mock_firestore.get_active_alerts.return_value = []
    resp = operator_client.get("/api/v1/alerts/demo_stadium")
    assert resp.status_code == 200
    alerts = resp.json()
    # Should return demo alerts when Firestore is empty
    assert len(alerts) >= 2


def test_acknowledge_alert_requires_operator(client):
    resp = client.patch(
        "/api/v1/alerts/demo_stadium/ALT001/acknowledge",
        json={"acknowledged_by": "operator-001"},
    )
    assert resp.status_code == 403


def test_acknowledge_alert_as_operator(operator_client, mock_firestore):
    resp = operator_client.patch(
        "/api/v1/alerts/demo_stadium/ALT001/acknowledge",
        json={"acknowledged_by": "operator-001"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "acknowledged"
    assert data["alert_id"] == "ALT001"
    mock_firestore.acknowledge_alert.assert_called_once_with(
        "demo_stadium", "ALT001", "operator-001"
    )
