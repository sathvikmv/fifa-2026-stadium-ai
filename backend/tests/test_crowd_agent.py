"""
Unit tests for CrowdIntelligenceAgent business logic.
Tests the Fruin classifier, bottleneck prediction, and alert publishing
without making any real Gemini API calls.
"""
import pytest
from app.agents.crowd_agent import CrowdIntelligenceAgent
from app.models.schemas import FruinLevel


@pytest.fixture
def agent(mock_pubsub):
    return CrowdIntelligenceAgent()


class TestFruinClassifier:
    def test_level_a(self, agent):
        assert agent.classify_fruin(0.0) == FruinLevel.A
        assert agent.classify_fruin(0.15) == FruinLevel.A
        assert agent.classify_fruin(0.29) == FruinLevel.A

    def test_level_b(self, agent):
        assert agent.classify_fruin(0.3) == FruinLevel.B
        assert agent.classify_fruin(0.5) == FruinLevel.B
        assert agent.classify_fruin(0.69) == FruinLevel.B

    def test_level_c(self, agent):
        assert agent.classify_fruin(0.7) == FruinLevel.C
        assert agent.classify_fruin(0.9) == FruinLevel.C
        assert agent.classify_fruin(1.09) == FruinLevel.C

    def test_level_d(self, agent):
        assert agent.classify_fruin(1.1) == FruinLevel.D
        assert agent.classify_fruin(1.2) == FruinLevel.D
        assert agent.classify_fruin(1.39) == FruinLevel.D

    def test_level_e(self, agent):
        assert agent.classify_fruin(1.4) == FruinLevel.E
        assert agent.classify_fruin(1.7) == FruinLevel.E
        assert agent.classify_fruin(1.99) == FruinLevel.E

    def test_level_f(self, agent):
        assert agent.classify_fruin(2.0) == FruinLevel.F
        assert agent.classify_fruin(3.0) == FruinLevel.F
        assert agent.classify_fruin(99.9) == FruinLevel.F


class TestZoneEvaluation:
    @pytest.mark.asyncio
    async def test_level_a_zone_no_alert(self, agent, mock_pubsub):
        result = await agent.evaluate_zone("demo_stadium", "ZONE_01", 0.2)
        assert result["fruin_level"] == FruinLevel.A
        assert result["action"] == "monitor"
        mock_pubsub.publish_agent_alert.assert_not_called()

    @pytest.mark.asyncio
    async def test_level_d_zone_triggers_rerouting_alert(self, agent, mock_pubsub):
        result = await agent.evaluate_zone("demo_stadium", "ZONE_07", 1.2)
        assert result["fruin_level"] == FruinLevel.D
        assert result["action"] == "activate_rerouting"
        mock_pubsub.publish_agent_alert.assert_called_once()
        call_kw = mock_pubsub.publish_agent_alert.call_args.kwargs
        assert call_kw["severity"] == "WARNING"
        assert call_kw["venue_id"] == "demo_stadium"

    @pytest.mark.asyncio
    async def test_level_e_zone_triggers_critical_alert(self, agent, mock_pubsub):
        result = await agent.evaluate_zone("demo_stadium", "ZONE_07", 1.6)
        assert result["fruin_level"] == FruinLevel.E
        mock_pubsub.publish_agent_alert.assert_called_once()
        call_kw = mock_pubsub.publish_agent_alert.call_args.kwargs
        assert call_kw["severity"] == "HIGH"

    @pytest.mark.asyncio
    async def test_level_f_zone_triggers_critical_alert(self, agent, mock_pubsub):
        result = await agent.evaluate_zone("demo_stadium", "ZONE_07", 2.5)
        assert result["fruin_level"] == FruinLevel.F
        call_kw = mock_pubsub.publish_agent_alert.call_args.kwargs
        assert call_kw["severity"] == "CRITICAL"


class TestBottleneckPrediction:
    @pytest.mark.asyncio
    async def test_stable_zone_no_bottleneck(self, agent):
        result = await agent.predict_bottleneck(
            "demo_stadium", "ZONE_01", current_density=0.5, trend="stable"
        )
        assert result["bottleneck_predicted"] is False
        assert result["earliest_bottleneck_minutes"] is None

    @pytest.mark.asyncio
    async def test_increasing_dense_zone_predicts_bottleneck(self, agent):
        result = await agent.predict_bottleneck(
            "demo_stadium", "ZONE_07", current_density=0.9, trend="increasing"
        )
        assert result["bottleneck_predicted"] is True
        assert result["earliest_bottleneck_minutes"] is not None
        assert result["earliest_bottleneck_minutes"] <= 90

    @pytest.mark.asyncio
    async def test_decreasing_zone_no_bottleneck(self, agent):
        result = await agent.predict_bottleneck(
            "demo_stadium", "ZONE_05", current_density=0.8, trend="decreasing"
        )
        assert result["bottleneck_predicted"] is False

    @pytest.mark.asyncio
    async def test_forecast_density_capped_at_3(self, agent):
        result = await agent.predict_bottleneck(
            "demo_stadium", "ZONE_07", current_density=2.5, trend="increasing"
        )
        for _, forecast in result["forecasts"].items():
            assert forecast["density"] <= 3.0
