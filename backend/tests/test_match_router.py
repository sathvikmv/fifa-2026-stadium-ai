"""
Tests for /api/v1/match endpoints.
"""
import pytest


def test_current_match_returns_data(client):
    resp = client.get("/api/v1/match/demo_stadium/current")
    assert resp.status_code == 200
    data = resp.json()
    assert data["venue_id"] == "demo_stadium"
    assert "home_team" in data
    assert "away_team" in data
    assert "home_score" in data
    assert "away_score" in data
    assert "status" in data


def test_current_match_score_valid(client):
    resp = client.get("/api/v1/match/demo_stadium/current")
    data = resp.json()
    assert isinstance(data["home_score"], int)
    assert isinstance(data["away_score"], int)
    assert data["home_score"] >= 0
    assert data["away_score"] >= 0


def test_current_match_fallback_demo(client, mock_firestore):
    # When Firestore returns None, fall back to demo data
    mock_firestore.get_live_match.return_value = None
    resp = client.get("/api/v1/match/demo_stadium/current")
    assert resp.status_code == 200
    data = resp.json()
    assert data["home_team"] == "Brazil"
    assert data["away_team"] == "Mexico"


def test_weather_endpoint(client):
    resp = client.get("/api/v1/match/demo_stadium/weather")
    assert resp.status_code == 200
    data = resp.json()
    assert "temperature_c" in data
    assert "heat_stress_risk" in data
    assert data["heat_stress_risk"] in ("low", "moderate", "high", "extreme")


def test_schedule_returns_matches(client):
    resp = client.get("/api/v1/match/schedule")
    assert resp.status_code == 200
    data = resp.json()
    assert "matches" in data
    assert "total" in data
    assert isinstance(data["matches"], list)


def test_schedule_filter_by_team(client):
    resp = client.get("/api/v1/match/schedule?team=Brazil")
    assert resp.status_code == 200
    data = resp.json()
    for match in data["matches"]:
        assert "Brazil" in (match["home_team"] + match["away_team"])


def test_schedule_filter_by_venue(client):
    resp = client.get("/api/v1/match/schedule?venue_id=dallas_att")
    assert resp.status_code == 200
    data = resp.json()
    for match in data["matches"]:
        assert match["venue_id"] == "dallas_att"
