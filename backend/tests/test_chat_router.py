"""
Tests for /api/v1/chat endpoint and ARIA agent.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.agents.aria_agent import ARIAAgent
from app.agents.base_agent import AgentResult


MOCK_RESULT = AgentResult(
    reply="Your seat is in Section 214. Head through Gate C, take the escalator to Level 2.",
    sources=["stadium_maps"],
    suggested_actions=["View stadium map", "Find nearest restroom"],
    emergency=False,
    latency_ms=450,
)

MOCK_EMERGENCY_RESULT = AgentResult(
    reply="Emergency logged. First responders are being dispatched.",
    sources=[],
    suggested_actions=["Stay on chat", "Call 911"],
    emergency=True,
    latency_ms=380,
)


@pytest.fixture
def mock_aria():
    """Patch ARIAAgent.respond to return canned responses."""
    with patch("app.routers.chat.ARIAAgent") as MockClass:
        instance = MockClass.return_value
        instance.respond = AsyncMock(return_value=MOCK_RESULT)
        instance.stream = AsyncMock(return_value=iter([]))
        yield instance


def test_chat_basic_message(client, mock_aria):
    resp = client.post("/api/v1/chat", json={
        "message": "How do I get to my seat?",
        "venue_id": "demo_stadium",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "session_id" in data
    assert "reply" in data
    assert len(data["reply"]) > 0
    assert data["emergency"] is False
    assert isinstance(data["sources"], list)
    assert isinstance(data["suggested_actions"], list)
    assert "latency_ms" in data


def test_chat_generates_session_id(client, mock_aria):
    resp = client.post("/api/v1/chat", json={
        "message": "Where is the nearest food stand?",
        "venue_id": "demo_stadium",
    })
    data = resp.json()
    assert data["session_id"] is not None
    assert len(data["session_id"]) > 0


def test_chat_reuses_session_id(client, mock_aria):
    r1 = client.post("/api/v1/chat", json={
        "message": "Hello", "venue_id": "demo_stadium",
    })
    session_id = r1.json()["session_id"]

    r2 = client.post("/api/v1/chat", json={
        "message": "What's the score?",
        "venue_id": "demo_stadium",
        "session_id": session_id,
    })
    assert r2.status_code == 200


def test_chat_emergency_flag(client, mock_aria):
    mock_aria.respond = AsyncMock(return_value=MOCK_EMERGENCY_RESULT)
    resp = client.post("/api/v1/chat", json={
        "message": "Someone collapsed near me!",
        "venue_id": "demo_stadium",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["emergency"] is True


def test_chat_empty_message_rejected(client, mock_aria):
    resp = client.post("/api/v1/chat", json={
        "message": "",
        "venue_id": "demo_stadium",
    })
    assert resp.status_code == 422


def test_chat_message_too_long_rejected(client, mock_aria):
    resp = client.post("/api/v1/chat", json={
        "message": "x" * 2001,
        "venue_id": "demo_stadium",
    })
    assert resp.status_code == 422


def test_chat_aria_error_returns_500(client, mock_aria):
    mock_aria.respond = AsyncMock(side_effect=RuntimeError("Gemini unavailable"))
    resp = client.post("/api/v1/chat", json={
        "message": "Hello",
        "venue_id": "demo_stadium",
    })
    assert resp.status_code == 500
