"""
Unit tests for WeatherService — heat index calculation and mock fallback.
"""
import pytest
from unittest.mock import patch, AsyncMock
from app.services.weather_service import (
    get_weather, _calculate_heat_index, _heat_stress_level,
)


class TestHeatIndex:
    def test_cool_conditions(self):
        hi = _calculate_heat_index(20.0, 50.0)
        # Heat index ≈ actual temp in cool conditions
        assert abs(hi - 20.0) < 5

    def test_hot_humid_raises_index(self):
        hi = _calculate_heat_index(35.0, 80.0)
        assert hi > 35.0

    def test_heat_index_never_below_temp(self):
        for temp in [10, 15, 20, 25, 30, 35, 40]:
            hi = _calculate_heat_index(temp, 60)
            assert hi >= temp


class TestHeatStressLevel:
    def test_low_risk(self):
        assert _heat_stress_level(25.0) == "low"
        assert _heat_stress_level(31.9) == "low"

    def test_moderate_risk(self):
        assert _heat_stress_level(32.0) == "moderate"
        assert _heat_stress_level(40.9) == "moderate"

    def test_high_risk(self):
        assert _heat_stress_level(41.0) == "high"
        assert _heat_stress_level(53.9) == "high"

    def test_extreme_risk(self):
        assert _heat_stress_level(54.0) == "extreme"
        assert _heat_stress_level(70.0) == "extreme"


class TestGetWeather:
    @pytest.mark.asyncio
    async def test_returns_mock_when_no_api_key(self):
        """Without OPENWEATHER_API_KEY configured, should return mock data."""
        from app.config import get_settings
        settings = get_settings()
        original = settings.openweather_api_key
        # Temporarily unset the key
        object.__setattr__(settings, "openweather_api_key", "")
        try:
            weather = await get_weather("demo_stadium")
            assert weather.venue_id == "demo_stadium"
            assert isinstance(weather.temperature_c, float)
            assert weather.heat_stress_risk in ("low", "moderate", "high", "extreme")
        finally:
            object.__setattr__(settings, "openweather_api_key", original)

    @pytest.mark.asyncio
    async def test_known_venue_coordinates(self):
        from app.services.weather_service import VENUE_COORDINATES
        assert "demo_stadium" in VENUE_COORDINATES
        assert "dallas_att" in VENUE_COORDINATES
        lat, lng = VENUE_COORDINATES["dallas_att"]
        assert 30 < lat < 35
        assert -100 < lng < -95

    @pytest.mark.asyncio
    async def test_unknown_venue_uses_fallback_coords(self):
        weather = await get_weather("unknown_venue_xyz")
        assert weather.venue_id == "unknown_venue_xyz"
        assert weather.temperature_c > -50
