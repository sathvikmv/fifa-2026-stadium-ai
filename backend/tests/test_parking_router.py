"""
Tests for /api/v1/parking endpoints.
"""
import pytest


def test_parking_list_returns_lots(client):
    resp = client.get("/api/v1/parking/demo_stadium")
    assert resp.status_code == 200
    lots = resp.json()
    assert isinstance(lots, list)
    assert len(lots) > 0


def test_parking_lot_fields(client):
    resp = client.get("/api/v1/parking/demo_stadium")
    for lot in resp.json():
        assert "lot_id" in lot
        assert "lot_name" in lot
        assert "available_spaces" in lot
        assert "occupancy_pct" in lot
        assert lot["available_spaces"] >= 0
        assert 0 <= lot["occupancy_pct"] <= 100


def test_parking_recommendation_returns_ranked(client):
    resp = client.get("/api/v1/parking/demo_stadium/recommend")
    assert resp.status_code == 200
    data = resp.json()
    assert "ranked_lots" in data
    assert "recommendation_reason" in data
    assert len(data["ranked_lots"]) > 0


def test_parking_recommendation_accessible_filter(client):
    resp = client.get("/api/v1/parking/demo_stadium/recommend?accessible=true")
    assert resp.status_code == 200
    data = resp.json()
    for lot in data["ranked_lots"]:
        assert lot["accessible_spaces_available"] > 0


def test_parking_fallback_demo_data(client, mock_firestore):
    mock_firestore.get_parking_lots.return_value = []
    resp = client.get("/api/v1/parking/demo_stadium")
    assert resp.status_code == 200
    lots = resp.json()
    # Should fall back to demo lots
    assert len(lots) >= 3
