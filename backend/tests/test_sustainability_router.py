"""
Tests for /api/v1/sustainability endpoints.
"""


def test_sustainability_snapshot_returns_data(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/snapshot")
    assert resp.status_code == 200
    data = resp.json()
    assert data["venue_id"] == "demo_stadium"
    assert "energy_consumption_mwh" in data
    assert "sustainability_score" in data
    assert "renewable_pct" in data
    assert "total_carbon_tco2e" in data


def test_sustainability_score_in_range(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/snapshot")
    data = resp.json()
    assert 0 <= data["sustainability_score"] <= 100


def test_sustainability_energy_positive(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/snapshot")
    data = resp.json()
    assert data["energy_consumption_mwh"] > 0
    assert data["solar_generation_kwh"] >= 0
    assert data["renewable_pct"] >= 0


def test_sustainability_carbon_reasonable(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/snapshot")
    data = resp.json()
    # Carbon should be positive and less than 500 tCO2e per match
    assert 0 < data["total_carbon_tco2e"] < 500


def test_energy_endpoint_returns_summary(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/energy")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_consumption_kwh" in data
    assert "renewable_pct" in data


def test_energy_endpoint_hours_param(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/energy?hours=4")
    assert resp.status_code == 200


def test_energy_endpoint_invalid_hours(client):
    resp = client.get("/api/v1/sustainability/demo_stadium/energy?hours=0")
    assert resp.status_code == 422
