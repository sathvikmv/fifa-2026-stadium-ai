"""
StadiumIQ — Weather Service
Fetches current conditions and forecasts from OpenWeatherMap.
"""
from __future__ import annotations
import logging
from datetime import datetime
from functools import lru_cache

import httpx
from cachetools import TTLCache

from app.config import get_settings
from app.models.schemas import WeatherConditions

log = logging.getLogger(__name__)
settings = get_settings()

# Venue lat/lon lookup (all 16 FIFA 2026 venues)
VENUE_COORDINATES: dict[str, tuple[float, float]] = {
    "atlanta_mercedes_benz": (33.7553, -84.4006),
    "boston_gillette": (42.0909, -71.2643),
    "dallas_att": (32.7473, -97.0945),
    "kansas_city_arrowhead": (39.0489, -94.4839),
    "los_angeles_sofi": (33.9535, -118.3392),
    "miami_hardrock": (25.9580, -80.2389),
    "new_york_metlife": (40.8135, -74.0745),
    "philadelphia_lincoln": (39.9008, -75.1675),
    "san_francisco_levis": (37.4033, -121.9694),
    "seattle_lumen": (47.5952, -122.3316),
    "toronto_bmo": (43.6333, -79.4189),
    "vancouver_bc_place": (49.2767, -123.1119),
    "guadalajara_estadio": (20.6597, -103.3496),
    "mexico_city_azteca": (19.3029, -99.1505),
    "monterrey_bbva": (25.6694, -100.3118),
    "demo_stadium": (32.7767, -96.7970),
}

# In-memory cache: 5 minute TTL per venue
_weather_cache: TTLCache = TTLCache(maxsize=32, ttl=300)


async def get_weather(venue_id: str) -> WeatherConditions:
    """Fetch current weather for a venue. Results are cached for 5 minutes."""
    if venue_id in _weather_cache:
        return _weather_cache[venue_id]

    coords = VENUE_COORDINATES.get(venue_id, (32.7767, -96.7970))
    lat, lon = coords

    if not settings.openweather_api_key:
        # Return a safe mock when no API key is configured
        return _mock_weather(venue_id)

    url = (
        f"https://api.openweathermap.org/data/3.0/onecall"
        f"?lat={lat}&lon={lon}&units=metric"
        f"&appid={settings.openweather_api_key}"
        f"&exclude=minutely,daily,hourly,alerts"
    )

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            raw = resp.json()["current"]

        temp = raw.get("temp", 22.0)
        humidity = raw.get("humidity", 60)
        wind_speed = raw.get("wind_speed", 0) * 3.6  # m/s → km/h
        feels_like = raw.get("feels_like", temp)
        heat_index = _calculate_heat_index(temp, humidity)
        condition = raw.get("weather", [{}])[0].get("description", "clear sky")

        result = WeatherConditions(
            venue_id=venue_id,
            timestamp=datetime.utcnow(),
            temperature_c=round(temp, 1),
            feels_like_c=round(feels_like, 1),
            humidity_pct=humidity,
            heat_index_c=round(heat_index, 1),
            wind_speed_kmh=round(wind_speed, 1),
            precipitation_mm=raw.get("rain", {}).get("1h", 0.0),
            condition=condition,
            aqi=None,
            heat_stress_risk=_heat_stress_level(heat_index),
        )
        _weather_cache[venue_id] = result
        return result

    except Exception as exc:
        log.warning("Weather API failed for %s: %s — using mock data", venue_id, exc)
        return _mock_weather(venue_id)


def _calculate_heat_index(temp_c: float, humidity: float) -> float:
    """Rothfusz heat index formula (Celsius)."""
    t = temp_c
    rh = humidity
    hi = (
        -8.78469475556
        + 1.61139411 * t
        + 2.3385248876 * rh
        - 0.14611605 * t * rh
        - 0.012308094 * t ** 2
        - 0.016424828 * rh ** 2
        + 0.002211732 * t ** 2 * rh
        + 0.00072546 * t * rh ** 2
        - 0.000003582 * t ** 2 * rh ** 2
    )
    return max(hi, temp_c)


def _heat_stress_level(heat_index_c: float) -> str:
    if heat_index_c >= 54:
        return "extreme"
    if heat_index_c >= 41:
        return "high"
    if heat_index_c >= 32:
        return "moderate"
    return "low"


def _mock_weather(venue_id: str) -> WeatherConditions:
    return WeatherConditions(
        venue_id=venue_id,
        timestamp=datetime.utcnow(),
        temperature_c=24.0,
        feels_like_c=26.0,
        humidity_pct=55.0,
        heat_index_c=25.8,
        wind_speed_kmh=12.0,
        precipitation_mm=0.0,
        condition="partly cloudy",
        aqi=42,
        heat_stress_risk="low",
    )
