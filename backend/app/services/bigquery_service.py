"""
StadiumIQ — BigQuery Service
Handles all streaming inserts and analytical queries.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

from google.cloud import bigquery
from google.cloud.bigquery import Client, QueryJobConfig

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


@lru_cache
def get_bq_client() -> Client:
    return bigquery.Client(project=settings.google_cloud_project)


class BigQueryService:
    """High-level BigQuery operations for StadiumIQ analytics."""

    def __init__(self):
        self.client = get_bq_client()
        self.project = settings.google_cloud_project

    def _table(self, dataset: str, table: str) -> str:
        return f"{self.project}.{dataset}.{table}"

    # ── Streaming Inserts ─────────────────────────────────────────────────────

    def insert_crowd_event(self, rows: list[dict]) -> None:
        """Stream crowd density events to BigQuery (fire-and-forget)."""
        errors = self.client.insert_rows_json(
            self._table(settings.bq_dataset_crowd, "density_events"), rows
        )
        if errors:
            log.error("BigQuery insert errors (crowd): %s", errors)

    def insert_incident(self, row: dict) -> None:
        errors = self.client.insert_rows_json(
            self._table(settings.bq_dataset_incidents, "incidents"), [row]
        )
        if errors:
            log.error("BigQuery insert errors (incident): %s", errors)

    def insert_fan_session_event(self, row: dict) -> None:
        errors = self.client.insert_rows_json(
            self._table(settings.bq_dataset_fan, "session_events"), [row]
        )
        if errors:
            log.error("BigQuery insert errors (fan_session): %s", errors)

    def insert_energy_telemetry(self, rows: list[dict]) -> None:
        errors = self.client.insert_rows_json(
            self._table(settings.bq_dataset_energy, "telemetry"), rows
        )
        if errors:
            log.error("BigQuery insert errors (energy): %s", errors)

    # ── Analytics Queries ─────────────────────────────────────────────────────

    def get_crowd_peak_zones(self, venue_id: str, hours_back: int = 2) -> list[dict]:
        """Return the top 10 highest-density zones in the last N hours."""
        query = f"""
            SELECT
                zone_id,
                AVG(density_per_sqm)  AS avg_density,
                MAX(density_per_sqm)  AS peak_density,
                MAX(fruin_level)      AS peak_fruin_level,
                COUNT(*)              AS sample_count
            FROM `{self._table(settings.bq_dataset_crowd, 'density_events')}`
            WHERE venue_id = @venue_id
              AND timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @hours HOUR)
            GROUP BY zone_id
            ORDER BY peak_density DESC
            LIMIT 10
        """
        job_config = QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("venue_id", "STRING", venue_id),
                bigquery.ScalarQueryParameter("hours", "INT64", hours_back),
            ]
        )
        return list(self.client.query(query, job_config=job_config).result())

    def get_incident_stats(self, venue_id: str, match_id: str | None = None) -> dict:
        """Return incident counts grouped by type and status."""
        match_filter = "AND match_id = @match_id" if match_id else ""
        params = [bigquery.ScalarQueryParameter("venue_id", "STRING", venue_id)]
        if match_id:
            params.append(bigquery.ScalarQueryParameter("match_id", "STRING", match_id))

        query = f"""
            SELECT
                incident_type,
                status,
                severity,
                COUNT(*) AS count,
                AVG(TIMESTAMP_DIFF(updated_at, created_at, SECOND)) AS avg_response_seconds
            FROM `{self._table(settings.bq_dataset_incidents, 'incidents')}`
            WHERE venue_id = @venue_id {match_filter}
            GROUP BY incident_type, status, severity
            ORDER BY count DESC
        """
        rows = list(self.client.query(
            query, job_config=QueryJobConfig(query_parameters=params)
        ).result())
        return {"rows": [dict(r) for r in rows]}

    def get_energy_summary(self, venue_id: str, hours_back: int = 24) -> dict:
        """Aggregate energy consumption and solar generation."""
        query = f"""
            SELECT
                SUM(consumption_kwh)      AS total_consumption_kwh,
                SUM(solar_generation_kwh) AS total_solar_kwh,
                AVG(carbon_intensity)     AS avg_carbon_intensity,
                SAFE_DIVIDE(
                    SUM(solar_generation_kwh),
                    SUM(consumption_kwh)
                ) * 100                   AS renewable_pct
            FROM `{self._table(settings.bq_dataset_energy, 'telemetry')}`
            WHERE venue_id = @venue_id
              AND timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @hours HOUR)
        """
        job_config = QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("venue_id", "STRING", venue_id),
                bigquery.ScalarQueryParameter("hours", "INT64", hours_back),
            ]
        )
        rows = list(self.client.query(query, job_config=job_config).result())
        return dict(rows[0]) if rows else {}

    def get_fan_engagement_stats(self, venue_id: str, match_id: str) -> dict:
        """Return ARIA usage metrics for a match day."""
        query = f"""
            SELECT
                COUNT(DISTINCT fan_id)    AS unique_fans,
                COUNT(*)                  AS total_interactions,
                AVG(response_latency_ms)  AS avg_latency_ms,
                COUNTIF(emergency = TRUE) AS emergency_interactions,
                AVG(satisfaction_rating)  AS avg_satisfaction
            FROM `{self._table(settings.bq_dataset_fan, 'session_events')}`
            WHERE venue_id = @venue_id
              AND match_id = @match_id
        """
        job_config = QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("venue_id", "STRING", venue_id),
                bigquery.ScalarQueryParameter("match_id", "STRING", match_id),
            ]
        )
        rows = list(self.client.query(query, job_config=job_config).result())
        return dict(rows[0]) if rows else {}
