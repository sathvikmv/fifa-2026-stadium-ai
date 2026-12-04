#!/usr/bin/env bash
# StadiumIQ — BigQuery dataset and table setup script
# Usage: bash database/bigquery_setup.sh [PROJECT_ID]
set -euo pipefail

PROJECT="${1:-stadiumiq-prod}"
LOCATION="US"
echo "Setting up BigQuery datasets in project: $PROJECT (location: $LOCATION)"

DATASETS=(
  "crowd_analytics"
  "incident_log"
  "energy_telemetry"
  "fan_sessions"
  "sustainability_metrics"
  "parking_events"
  "maintenance_history"
)

for ds in "${DATASETS[@]}"; do
  if bq --project_id="$PROJECT" show "$ds" &>/dev/null; then
    echo "  ✓ Dataset $ds already exists — skipping"
  else
    bq --project_id="$PROJECT" mk \
      --dataset \
      --location="$LOCATION" \
      --description="StadiumIQ — $ds" \
      "$PROJECT:$ds"
    echo "  ✓ Created dataset: $ds"
  fi
done

echo ""
echo "Running schema DDL…"
bq --project_id="$PROJECT" query \
  --use_legacy_sql=false \
  --nouse_cache \
  < database/bigquery_schema.sql

echo ""
echo "✅  BigQuery setup complete for project: $PROJECT"
echo "   Tables created in: ${DATASETS[*]}"
