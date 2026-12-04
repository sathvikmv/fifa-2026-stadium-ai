-- =============================================================================
-- StadiumIQ — BigQuery Schema Definitions
-- Run order: execute each CREATE TABLE statement in sequence.
-- All tables use TIMESTAMP for time columns and JSON-safe field names.
-- =============================================================================

-- ── Dataset declarations (run once via bq CLI or Terraform) ──────────────────
-- bq mk --dataset --location=US stadiumiq-prod:crowd_analytics
-- bq mk --dataset --location=US stadiumiq-prod:incident_log
-- bq mk --dataset --location=US stadiumiq-prod:energy_telemetry
-- bq mk --dataset --location=US stadiumiq-prod:fan_sessions
-- bq mk --dataset --location=US stadiumiq-prod:sustainability_metrics
-- bq mk --dataset --location=US stadiumiq-prod:parking_events
-- bq mk --dataset --location=US stadiumiq-prod:maintenance_history

-- =============================================================================
-- DATASET: crowd_analytics
-- =============================================================================

CREATE TABLE IF NOT EXISTS `crowd_analytics.density_events`
(
  event_id        STRING    NOT NULL OPTIONS(description='UUID for the event'),
  venue_id        STRING    NOT NULL OPTIONS(description='FIFA venue identifier'),
  zone_id         STRING    NOT NULL OPTIONS(description='Zone within the venue'),
  sensor_id       STRING             OPTIONS(description='Physical sensor that reported the reading'),
  timestamp       TIMESTAMP NOT NULL OPTIONS(description='UTC time of reading'),
  density_per_sqm FLOAT64   NOT NULL OPTIONS(description='People per square metre'),
  fruin_level     STRING    NOT NULL OPTIONS(description='A-F Fruin Level of Service'),
  people_count    INT64              OPTIONS(description='Estimated occupancy count'),
  capacity        INT64              OPTIONS(description='Zone design capacity'),
  trend           STRING             OPTIONS(description='increasing | decreasing | stable'),
  lat             FLOAT64,
  lng             FLOAT64
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, zone_id
OPTIONS(
  description = 'IoT crowd density readings — 30-second cadence, ~5M rows/venue/day',
  require_partition_filter = FALSE
);

CREATE TABLE IF NOT EXISTS `crowd_analytics.gate_scans`
(
  scan_id          STRING    NOT NULL,
  venue_id         STRING    NOT NULL,
  gate_id          STRING    NOT NULL,
  timestamp        TIMESTAMP NOT NULL,
  ticket_id        STRING,
  fan_tier         STRING,
  scan_result      STRING    NOT NULL OPTIONS(description='VALID | DUPLICATE | INVALID | EXPIRED'),
  queue_length     INT64,
  scans_per_minute FLOAT64,
  minutes_to_kickoff INT64
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, gate_id;

CREATE TABLE IF NOT EXISTS `crowd_analytics.bottleneck_predictions`
(
  prediction_id     STRING    NOT NULL,
  venue_id          STRING    NOT NULL,
  zone_id           STRING    NOT NULL,
  predicted_at      TIMESTAMP NOT NULL,
  target_minutes    INT64     NOT NULL OPTIONS(description='Minutes ahead of prediction: 30, 60, 90'),
  predicted_density FLOAT64   NOT NULL,
  predicted_fruin   STRING    NOT NULL,
  actual_density    FLOAT64            OPTIONS(description='Filled in post-hoc for model evaluation'),
  model_version     STRING
)
PARTITION BY DATE(predicted_at)
CLUSTER BY venue_id, zone_id;

-- =============================================================================
-- DATASET: incident_log
-- =============================================================================

CREATE TABLE IF NOT EXISTS `incident_log.incidents`
(
  incident_id           STRING    NOT NULL,
  venue_id              STRING    NOT NULL,
  match_id              STRING,
  incident_type         STRING    NOT NULL OPTIONS(description='MEDICAL | SECURITY | CROWD | FIRE | WEATHER | EQUIPMENT | OTHER'),
  severity              STRING    NOT NULL OPTIONS(description='INFO | WARNING | HIGH | CRITICAL | EMERGENCY'),
  status                STRING    NOT NULL OPTIONS(description='OPEN | RESPONDING | RESOLVED | CLOSED'),
  location_description  STRING    NOT NULL,
  zone_id               STRING,
  lat                   FLOAT64,
  lng                   FLOAT64,
  description           STRING    NOT NULL,
  reported_by_fan_id    STRING,
  responding_team       STRING,
  resolution_notes      STRING,
  ai_summary            STRING    OPTIONS(description='Gemini-generated incident summary'),
  created_at            TIMESTAMP NOT NULL,
  updated_at            TIMESTAMP NOT NULL,
  response_time_seconds INT64      OPTIONS(description='Seconds from OPEN to RESPONDING'),
  resolution_time_seconds INT64    OPTIONS(description='Seconds from OPEN to RESOLVED')
)
PARTITION BY DATE(created_at)
CLUSTER BY venue_id, incident_type, severity;

CREATE TABLE IF NOT EXISTS `incident_log.incident_timeline`
(
  timeline_id  STRING    NOT NULL,
  incident_id  STRING    NOT NULL,
  timestamp    TIMESTAMP NOT NULL,
  action_type  STRING    NOT NULL OPTIONS(description='STATUS_CHANGE | AGENT_DISPATCH | NOTE | RESOLUTION'),
  actor        STRING             OPTIONS(description='agent name or staff ID'),
  description  STRING    NOT NULL,
  previous_status STRING,
  new_status      STRING
)
PARTITION BY DATE(timestamp)
CLUSTER BY incident_id;

-- =============================================================================
-- DATASET: energy_telemetry
-- =============================================================================

CREATE TABLE IF NOT EXISTS `energy_telemetry.telemetry`
(
  reading_id           STRING    NOT NULL,
  venue_id             STRING    NOT NULL,
  timestamp            TIMESTAMP NOT NULL,
  system_type          STRING    NOT NULL OPTIONS(description='HVAC | LIGHTING | SCREENS | CONCESSIONS | EV_CHARGING | TOTAL'),
  zone_id              STRING,
  consumption_kwh      FLOAT64   NOT NULL,
  solar_generation_kwh FLOAT64   NOT NULL DEFAULT 0.0,
  carbon_intensity     FLOAT64            OPTIONS(description='gCO2 per kWh'),
  renewable_pct        FLOAT64,
  demand_kw            FLOAT64,
  cost_usd             FLOAT64
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, system_type;

CREATE TABLE IF NOT EXISTS `energy_telemetry.hvac_setpoints`
(
  setpoint_id         STRING    NOT NULL,
  venue_id            STRING    NOT NULL,
  zone_id             STRING    NOT NULL,
  timestamp           TIMESTAMP NOT NULL,
  supply_air_temp_c   FLOAT64,
  airflow_rate_pct    INT64,
  co2_ppm             FLOAT64,
  occupancy           INT64,
  outdoor_temp_c      FLOAT64,
  estimated_savings_kw FLOAT64,
  set_by              STRING    OPTIONS(description='energy_agent | manual | schedule')
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, zone_id;

-- =============================================================================
-- DATASET: fan_sessions
-- =============================================================================

CREATE TABLE IF NOT EXISTS `fan_sessions.session_events`
(
  event_id           STRING    NOT NULL,
  session_id         STRING    NOT NULL,
  fan_id             STRING    NOT NULL,
  venue_id           STRING    NOT NULL,
  match_id           STRING,
  timestamp          TIMESTAMP NOT NULL,
  message_length     INT64,
  response_latency_ms INT64,
  intent             STRING    OPTIONS(description='Classified intent: navigation | food | emergency | match_info | etc'),
  language           STRING,
  emergency          BOOL      NOT NULL DEFAULT FALSE,
  tool_calls         STRING    OPTIONS(description='JSON array of tool names called by ARIA'),
  satisfaction_rating INT64    OPTIONS(description='1-5 from thumbs feedback; NULL if not rated'),
  session_start      BOOL      NOT NULL DEFAULT FALSE
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, intent;

CREATE TABLE IF NOT EXISTS `fan_sessions.feedback`
(
  feedback_id  STRING    NOT NULL,
  session_id   STRING    NOT NULL,
  fan_id       STRING    NOT NULL,
  venue_id     STRING    NOT NULL,
  timestamp    TIMESTAMP NOT NULL,
  rating       INT64     NOT NULL OPTIONS(description='1=thumbs down, 5=thumbs up'),
  category     STRING    OPTIONS(description='navigation | food | emergency | general'),
  comment      STRING
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id;

-- =============================================================================
-- DATASET: sustainability_metrics
-- =============================================================================

CREATE TABLE IF NOT EXISTS `sustainability_metrics.match_summary`
(
  summary_id           STRING    NOT NULL,
  venue_id             STRING    NOT NULL,
  match_id             STRING    NOT NULL,
  match_date           DATE      NOT NULL,
  total_energy_mwh     FLOAT64   NOT NULL,
  solar_generation_kwh FLOAT64   NOT NULL,
  renewable_pct        FLOAT64   NOT NULL,
  total_carbon_tco2e   FLOAT64   NOT NULL,
  carbon_target_tco2e  FLOAT64   NOT NULL,
  water_liters         FLOAT64   NOT NULL,
  waste_kg             FLOAT64   NOT NULL,
  recycling_rate_pct   FLOAT64   NOT NULL,
  sustainability_score FLOAT64   NOT NULL,
  attendance           INT64,
  carbon_per_fan_kg    FLOAT64   GENERATED ALWAYS AS (SAFE_DIVIDE(total_carbon_tco2e * 1000, attendance)) STORED
)
PARTITION BY match_date
CLUSTER BY venue_id;

-- =============================================================================
-- DATASET: parking_events
-- =============================================================================

CREATE TABLE IF NOT EXISTS `parking_events.lot_readings`
(
  reading_id       STRING    NOT NULL,
  lot_id           STRING    NOT NULL,
  venue_id         STRING    NOT NULL,
  timestamp        TIMESTAMP NOT NULL,
  total_spaces     INT64     NOT NULL,
  occupied_spaces  INT64     NOT NULL,
  available_spaces INT64     NOT NULL,
  occupancy_pct    FLOAT64   NOT NULL,
  entry_rate       INT64     OPTIONS(description='Vehicles per minute entering'),
  exit_rate        INT64     OPTIONS(description='Vehicles per minute exiting')
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, lot_id;

-- =============================================================================
-- DATASET: maintenance_history
-- =============================================================================

CREATE TABLE IF NOT EXISTS `maintenance_history.work_orders`
(
  work_order_id        STRING    NOT NULL,
  venue_id             STRING    NOT NULL,
  asset_id             STRING    NOT NULL,
  asset_type           STRING    NOT NULL,
  location             STRING    NOT NULL,
  issue_description    STRING    NOT NULL,
  sensor_evidence      STRING    OPTIONS(description='JSON snapshot of anomalous readings'),
  priority             STRING    NOT NULL OPTIONS(description='SAFETY_CRITICAL | HIGH | MEDIUM | LOW'),
  is_safety_critical   BOOL      NOT NULL DEFAULT FALSE,
  failure_probability  FLOAT64,
  estimated_minutes    INT64,
  parts_required       STRING    OPTIONS(description='JSON array of part names'),
  assigned_technician  STRING,
  status               STRING    NOT NULL OPTIONS(description='OPEN | IN_PROGRESS | COMPLETED | DEFERRED'),
  created_at           TIMESTAMP NOT NULL,
  started_at           TIMESTAMP,
  completed_at         TIMESTAMP,
  actual_minutes       INT64,
  gemini_work_order    STRING    OPTIONS(description='Full Gemini-generated work order text')
)
PARTITION BY DATE(created_at)
CLUSTER BY venue_id, priority, status;

CREATE TABLE IF NOT EXISTS `maintenance_history.asset_telemetry`
(
  reading_id       STRING    NOT NULL,
  asset_id         STRING    NOT NULL,
  venue_id         STRING    NOT NULL,
  timestamp        TIMESTAMP NOT NULL,
  temperature_c    FLOAT64,
  vibration_mm_s   FLOAT64,
  current_draw_a   FLOAT64,
  cycle_count      INT64,
  health_score     FLOAT64,
  anomaly_detected BOOL      NOT NULL DEFAULT FALSE,
  anomaly_type     STRING
)
PARTITION BY DATE(timestamp)
CLUSTER BY venue_id, asset_id;

-- =============================================================================
-- Useful views for dashboards
-- =============================================================================

CREATE OR REPLACE VIEW `crowd_analytics.v_hotspot_zones` AS
SELECT
  venue_id,
  zone_id,
  DATE(timestamp)           AS date,
  MAX(density_per_sqm)      AS peak_density,
  MAX(fruin_level)          AS peak_fruin_level,
  AVG(density_per_sqm)      AS avg_density,
  COUNTIF(fruin_level IN ('D','E','F')) AS minutes_above_level_d,
  COUNT(*)                  AS total_readings
FROM `crowd_analytics.density_events`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY venue_id, zone_id, DATE(timestamp)
HAVING peak_fruin_level >= 'D'
ORDER BY peak_density DESC;

CREATE OR REPLACE VIEW `incident_log.v_response_metrics` AS
SELECT
  venue_id,
  incident_type,
  severity,
  COUNT(*)                                   AS total_incidents,
  AVG(response_time_seconds)                 AS avg_response_seconds,
  APPROX_QUANTILES(response_time_seconds, 100)[OFFSET(50)] AS median_response_seconds,
  AVG(resolution_time_seconds)               AS avg_resolution_seconds,
  COUNTIF(status = 'RESOLVED')               AS resolved_count,
  SAFE_DIVIDE(COUNTIF(status = 'RESOLVED'), COUNT(*)) * 100 AS resolution_rate_pct
FROM `incident_log.incidents`
GROUP BY venue_id, incident_type, severity;

CREATE OR REPLACE VIEW `fan_sessions.v_aria_performance` AS
SELECT
  venue_id,
  DATE(timestamp)             AS date,
  COUNT(*)                    AS total_interactions,
  COUNT(DISTINCT fan_id)      AS unique_fans,
  AVG(response_latency_ms)    AS avg_latency_ms,
  APPROX_QUANTILES(response_latency_ms, 100)[OFFSET(95)] AS p95_latency_ms,
  AVG(satisfaction_rating)    AS avg_satisfaction,
  COUNTIF(emergency = TRUE)   AS emergency_activations,
  COUNTIF(language != 'en')   AS multilingual_interactions,
  SAFE_DIVIDE(COUNTIF(emergency), COUNT(*)) * 100 AS emergency_rate_pct
FROM `fan_sessions.session_events`
GROUP BY venue_id, DATE(timestamp)
ORDER BY date DESC;
