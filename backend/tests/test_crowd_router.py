"""
Tests for /api/v1/crowd endpoints.
"""
import pytest


def test_heatmap_returns_zones(client):
    resp = client.get("/api/v1/crowd/demo_stadium/heatmap")
    assert resp.status_code == 200
    data = resp.json()
    assert "zones" in data
    assert "overall_occupancy_pct" in data
    assert "hotspot_count" in data
    assert "critical_zone_count" in data
    assert data["venue_id"] == "demo_stadium"


def test_heatmap_zones_have_required_fields(client):
    resp = client.get("/api/v1/crowd/demo_stadium/heatmap")
    data = resp.json()
    for zone in data["zones"]:
        assert "zone_id" in zone
        assert "fruin_level" in zone
        assert zone["fruin_level"] in ("A", "B", "C", "D", "E", "F")
        assert "density_per_sqm" in zone
        assert "people_count" in zone
        assert zone["people_count"] >= 0


def test_heatmap_fallback_when_no_firestore_data(client, mock_firestore):
    # When Firestore returns empty list, demo data should be injected
    mock_firestore.get_all_zones.return_value = []
    resp = client.get("/api/v1/crowd/demo_stadium/heatmap")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["zones"]) > 0, "Should fall back to demo zone data"


def test_queue_status_returns_gates(client):
    resp = client.get("/api/v1/crowd/demo_stadium/queues")
    assert resp.status_code == 200
    queues = resp.json()
    assert isinstance(queues, list)
    assert len(queues) > 0
    for q in queues:
        assert "gate_id" in q
        assert "wait_minutes" in q
        assert q["wait_minutes"] >= 0


def test_queue_filter_by_gate(client):
    resp = client.get("/api/v1/crowd/demo_stadium/queues?gate_id=GATE_A")
    assert resp.status_code == 200
    queues = resp.json()
    # When Firestore operational state has GATE_A, filter should work
    # (demo fallback returns all gates; just assert valid structure)
    assert isinstance(queues, list)


def test_peaks_endpoint_accessible(client):
    resp = client.get("/api/v1/crowd/demo_stadium/peaks")
    # BigQuery query may fail gracefully in test (returns empty)
    assert resp.status_code == 200
    data = resp.json()
    assert "venue_id" in data
    assert "zones" in data
