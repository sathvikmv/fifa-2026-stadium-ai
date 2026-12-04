"""
StadiumIQ — Application Configuration
Loads and validates all settings from environment variables.
"""
from functools import lru_cache
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Server ──────────────────────────────────────────────
    environment: Literal["development", "staging", "production"] = "development"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8080
    backend_workers: int = 4
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    # ── Google Cloud ─────────────────────────────────────────
    google_cloud_project: str = "stadiumiq-prod"
    google_cloud_region: str = "us-central1"

    # ── Gemini / Vertex AI ───────────────────────────────────
    gemini_model: str = "gemini-2.5-pro"
    vertex_ai_location: str = "us-central1"

    # ── Vertex AI Search (data store IDs) ───────────────────
    vertex_search_location: str = "global"
    vertex_search_collection: str = "default_collection"
    ds_stadium_maps: str = "stadiumiq-maps-store"
    ds_emergency: str = "stadiumiq-emergency-store"
    ds_tournament: str = "stadiumiq-tournament-store"
    ds_faq: str = "stadiumiq-faq-store"
    ds_medical: str = "stadiumiq-medical-store"
    ds_transport: str = "stadiumiq-transport-store"
    ds_menus: str = "stadiumiq-menus-store"
    ds_accessibility: str = "stadiumiq-accessibility-store"

    # ── Vertex AI Vector Search ──────────────────────────────
    vector_index_id: str = "stadiumiq-vector-index"
    vector_index_endpoint_id: str = "stadiumiq-vector-endpoint"

    # ── Firestore ────────────────────────────────────────────
    firestore_database: str = "(default)"

    # ── Pub/Sub topics ───────────────────────────────────────
    pubsub_iot_topic: str = "crowd-density-events"
    pubsub_cctv_topic: str = "cctv-anomaly-alerts"
    pubsub_ticket_topic: str = "ticket-scan-events"
    pubsub_agent_alerts_topic: str = "agent-alerts"
    pubsub_commands_topic: str = "operational-commands"
    pubsub_emergency_topic: str = "emergency-broadcasts"
    pubsub_match_events_topic: str = "match-events"

    # ── Firebase ─────────────────────────────────────────────
    firebase_api_key: str = ""
    firebase_project_id: str = "stadiumiq-prod"

    # ── Google Maps ──────────────────────────────────────────
    google_maps_api_key: str = ""

    # ── BigQuery datasets ────────────────────────────────────
    bq_dataset_crowd: str = "crowd_analytics"
    bq_dataset_incidents: str = "incident_log"
    bq_dataset_energy: str = "energy_telemetry"
    bq_dataset_fan: str = "fan_sessions"
    bq_dataset_sustainability: str = "sustainability_metrics"

    # ── Cloud Storage ────────────────────────────────────────
    gcs_rag_bucket: str = "stadiumiq-rag-documents"
    gcs_reports_bucket: str = "stadiumiq-reports"

    # ── External APIs ────────────────────────────────────────
    fifa_data_api_url: str = "https://api.fifa.com/v1"
    fifa_data_api_key: str = ""
    openweather_api_key: str = ""

    # ── Security ─────────────────────────────────────────────
    jwt_secret_key: str = Field(default="change-me-in-production", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # ── Rate Limits ──────────────────────────────────────────
    rate_limit_anonymous: int = 60
    rate_limit_registered: int = 300
    rate_limit_operator: int = 3000

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def data_store_map(self) -> dict[str, str]:
        """Map corpus name → Vertex AI Search data store ID."""
        return {
            "stadium_maps": self.ds_stadium_maps,
            "emergency_procedures": self.ds_emergency,
            "tournament_regulations": self.ds_tournament,
            "venue_faq": self.ds_faq,
            "medical_sops": self.ds_medical,
            "transport_schedules": self.ds_transport,
            "food_menus": self.ds_menus,
            "accessibility_guide": self.ds_accessibility,
        }


@lru_cache
def get_settings() -> Settings:
    """Return the singleton Settings instance (cached after first call)."""
    return Settings()
