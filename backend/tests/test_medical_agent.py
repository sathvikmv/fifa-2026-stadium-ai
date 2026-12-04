"""
Unit tests for MedicalAgent risk scoring.
"""
import pytest
from app.agents.medical_agent import MedicalAgent


@pytest.fixture
def agent(mock_pubsub):
    return MedicalAgent()


class TestMedicalRiskScoring:
    @pytest.mark.asyncio
    async def test_low_density_cool_weather_low_risk(self, agent):
        result = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_01",
            density=0.2, heat_index_c=22.0, alcohol_sales_relative=0.2,
        )
        assert result["risk_level"] == "LOW"
        assert result["risk_score"] < 0.45

    @pytest.mark.asyncio
    async def test_high_density_hot_weather_high_risk(self, agent):
        result = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_07",
            density=1.6, heat_index_c=40.0, alcohol_sales_relative=0.8,
        )
        assert result["risk_level"] == "HIGH"
        assert result["risk_score"] >= 0.75

    @pytest.mark.asyncio
    async def test_risk_score_bounded(self, agent):
        result = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_07",
            density=3.0, heat_index_c=60.0, alcohol_sales_relative=1.0,
        )
        assert 0.0 <= result["risk_score"] <= 1.0

    @pytest.mark.asyncio
    async def test_contributing_factors_listed(self, agent):
        result = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_07",
            density=1.5, heat_index_c=38.0, alcohol_sales_relative=0.8,
        )
        assert len(result["contributing_factors"]) > 0

    @pytest.mark.asyncio
    async def test_staff_count_scales_with_risk(self, agent):
        low = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_01", density=0.2, heat_index_c=20.0,
        )
        high = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_07", density=1.8, heat_index_c=42.0,
        )
        assert high["recommended_staff_count"] > low["recommended_staff_count"]


class TestWeatherRiskIntegration:
    @pytest.mark.asyncio
    async def test_extreme_heat_elevates_risk(self, agent):
        baseline = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_01", density=0.5, heat_index_c=22.0,
        )
        hot = await agent.calculate_zone_risk(
            "demo_stadium", "ZONE_01", density=0.5, heat_index_c=45.0,
        )
        assert hot["risk_score"] > baseline["risk_score"]
