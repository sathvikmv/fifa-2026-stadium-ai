"""
Tests for the /health and / endpoints.
"""


def test_health_returns_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("ok", "degraded")
    assert "version" in data
    assert "timestamp" in data
    assert "environment" in data


def test_root_returns_metadata(client):
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "StadiumIQ API"
    assert "version" in data
    assert "docs" in data


def test_openapi_schema_available(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert schema["info"]["title"] == "StadiumIQ API"
    # All our API routers should be present
    paths = schema["paths"]
    assert any("/chat" in p for p in paths)
    assert any("/crowd" in p for p in paths)
    assert any("/incidents" in p for p in paths)
    assert any("/match" in p for p in paths)
    assert any("/parking" in p for p in paths)
    assert any("/sustainability" in p for p in paths)
