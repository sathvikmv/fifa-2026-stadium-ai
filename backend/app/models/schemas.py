"""
StadiumIQ — Pydantic schemas for all API request/response models.
"""
from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator


# ── Enums ────────────────────────────────────────────────────────────────────

class FruinLevel(str, Enum):
    A = "A"  # < 0.3 p/m²  — free flow
    B = "B"  # 0.3–0.7     — restricted
    C = "C"  # 0.7–1.1     — constrained
    D = "D"  # 1.1–1.4     — uncomfortable → reroute
    E = "E"  # 1.4–2.0     — dangerous → emergency reroute
    F = "F"  # > 2.0       — critical → evacuate


class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    EMERGENCY = "EMERGENCY"


class IncidentType(str, Enum):
    MEDICAL = "MEDICAL"
    SECURITY = "SECURITY"
    CROWD = "CROWD"
    FIRE = "FIRE"
    WEATHER = "WEATHER"
    EQUIPMENT = "EQUIPMENT"
    OTHER = "OTHER"


class IncidentStatus(str, Enum):
    OPEN = "OPEN"
    RESPONDING = "RESPONDING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class UserRole(str, Enum):
    ANONYMOUS_FAN = "anonymous_fan"
    REGISTERED_FAN = "registered_fan"
    VENUE_STAFF = "venue_staff"
    ZONE_SUPERVISOR = "zone_supervisor"
    SECURITY_COMMANDER = "security_commander"
    MEDICAL_CHIEF = "medical_chief"
    VENUE_DIRECTOR = "venue_director"
    TOURNAMENT_DIRECTOR = "tournament_director"


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


# ── Fan / Auth ────────────────────────────────────────────────────────────────

class FanProfile(BaseModel):
    fan_id: str
    display_name: str
    language: str = "en"
    section: str | None = None
    row: str | None = None
    seat_number: str | None = None
    venue_id: str | None = None
    match_id: str | None = None
    dietary_prefs: list[str] = Field(default_factory=list)
    accessibility_needs: list[str] = Field(default_factory=list)
    supported_team: str | None = None
    role: UserRole = UserRole.REGISTERED_FAN


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ── ARIA / Chat ───────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sources: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None
    venue_id: str = "demo_stadium"
    language: str | None = None  # Auto-detect if None
    image_url: str | None = None  # For multimodal queries


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    sources: list[str] = Field(default_factory=list)
    suggested_actions: list[str] = Field(default_factory=list)
    emergency: bool = False
    latency_ms: int = 0


# ── Navigation ────────────────────────────────────────────────────────────────

class NavigationRequest(BaseModel):
    venue_id: str
    from_location: str
    to_location: str
    accessibility_required: bool = False
    avoid_crowds: bool = True


class NavigationStep(BaseModel):
    step_number: int
    instruction: str
    distance_m: float
    landmark: str | None = None
    accessibility_note: str | None = None


class NavigationResponse(BaseModel):
    venue_id: str
    from_location: str
    to_location: str
    steps: list[NavigationStep]
    total_distance_m: float
    estimated_minutes: float
    crowd_warning: str | None = None


# ── Crowd / Heatmap ───────────────────────────────────────────────────────────

class ZoneDensity(BaseModel):
    zone_id: str
    zone_name: str
    density_per_sqm: float
    fruin_level: FruinLevel
    people_count: int
    capacity: int
    trend: str  # "increasing" | "decreasing" | "stable"
    lat: float
    lng: float
    width_m: float
    height_m: float
    timestamp: datetime


class HeatmapResponse(BaseModel):
    venue_id: str
    timestamp: datetime
    zones: list[ZoneDensity]
    overall_occupancy_pct: float
    hotspot_count: int  # zones at Level D+
    critical_zone_count: int  # zones at Level E+


class QueueStatus(BaseModel):
    gate_id: str
    gate_name: str
    queue_length: int
    wait_minutes: float
    scans_per_minute: float
    is_open: bool
    predicted_wait_30min: float


# ── Incidents ─────────────────────────────────────────────────────────────────

class IncidentCreate(BaseModel):
    venue_id: str
    incident_type: IncidentType
    location_description: str
    zone_id: str | None = None
    lat: float | None = None
    lng: float | None = None
    description: str = Field(..., min_length=5, max_length=1000)
    reported_by_fan_id: str | None = None
    severity: AlertSeverity = AlertSeverity.HIGH


class IncidentResponse(BaseModel):
    incident_id: str
    venue_id: str
    incident_type: IncidentType
    status: IncidentStatus
    severity: AlertSeverity
    location_description: str
    zone_id: str | None = None
    description: str
    created_at: datetime
    updated_at: datetime
    responding_team: str | None = None
    ai_summary: str | None = None


class IncidentUpdate(BaseModel):
    status: IncidentStatus | None = None
    responding_team: str | None = None
    resolution_notes: str | None = None


# ── Parking ───────────────────────────────────────────────────────────────────

class ParkingLot(BaseModel):
    lot_id: str
    lot_name: str
    venue_id: str
    total_spaces: int
    occupied_spaces: int
    available_spaces: int
    occupancy_pct: float
    accessible_spaces_available: int
    ev_chargers_available: int
    walking_minutes_to_gate: float
    current_entry_rate: int  # vehicles/min
    estimated_full_time: datetime | None = None
    price_per_day: float | None = None
    lat: float
    lng: float


class ParkingRecommendation(BaseModel):
    ranked_lots: list[ParkingLot]
    recommendation_reason: str
    predicted_clearance_minutes: float


# ── Match ─────────────────────────────────────────────────────────────────────

class MatchEvent(BaseModel):
    event_id: str
    minute: int
    event_type: str  # "goal" | "yellow_card" | "red_card" | "substitution" | "var"
    team: str
    player_name: str | None = None
    description: str


class MatchInfo(BaseModel):
    match_id: str
    venue_id: str
    home_team: str
    away_team: str
    home_score: int = 0
    away_score: int = 0
    status: str  # "scheduled" | "live" | "halftime" | "finished"
    minute: int | None = None
    kickoff_time: datetime
    events: list[MatchEvent] = Field(default_factory=list)
    attendance: int | None = None


# ── Weather ───────────────────────────────────────────────────────────────────

class WeatherConditions(BaseModel):
    venue_id: str
    timestamp: datetime
    temperature_c: float
    feels_like_c: float
    humidity_pct: float
    heat_index_c: float
    wind_speed_kmh: float
    precipitation_mm: float
    condition: str
    aqi: int | None = None
    heat_stress_risk: str  # "low" | "moderate" | "high" | "extreme"


# ── Alerts ────────────────────────────────────────────────────────────────────

class ActiveAlert(BaseModel):
    alert_id: str
    venue_id: str
    severity: AlertSeverity
    alert_type: str
    title: str
    message: str
    zone_id: str | None = None
    created_at: datetime
    acknowledged: bool = False
    acknowledged_by: str | None = None


class AlertAcknowledge(BaseModel):
    acknowledged_by: str


# ── Sustainability ────────────────────────────────────────────────────────────

class SustainabilitySnapshot(BaseModel):
    venue_id: str
    match_id: str | None = None
    timestamp: datetime
    energy_consumption_mwh: float
    solar_generation_kwh: float
    renewable_pct: float
    carbon_intensity_gco2_kwh: float
    total_carbon_tco2e: float
    water_consumption_liters: float
    waste_kg: float
    recycling_rate_pct: float
    sustainability_score: float  # 0–100
    vs_target_carbon_pct: float  # % of carbon target used


# ── Executive Brief ───────────────────────────────────────────────────────────

class ExecutiveBrief(BaseModel):
    brief_id: str
    venue_id: str
    generated_at: datetime
    overall_status: str  # "NOMINAL" | "ELEVATED" | "CRITICAL"
    attendance: int
    capacity: int
    active_alert_count: int
    alerts_summary: list[str]
    transport_summary: str
    energy_summary: str
    medical_summary: str
    security_summary: str
    crowd_summary: str
    sustainability_summary: str
    ai_recommendation: str
    next_brief_at: datetime


# ── Generic ───────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    environment: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    services: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
    request_id: str | None = None
