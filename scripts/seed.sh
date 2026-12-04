#!/usr/bin/env bash
# StadiumIQ — Seed Firestore and BigQuery with demo data
# Usage:
#   bash scripts/seed.sh                    # local emulator
#   bash scripts/seed.sh --project=my-proj  # real GCP project
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

PROJECT="stadiumiq-dev"
VENUE="demo_stadium"
TARGET="emulator"

for arg in "$@"; do
    case "$arg" in
        --project=*) PROJECT="${arg#--project=}" ;;
        --venue=*)   VENUE="${arg#--venue=}"     ;;
        --prod)      TARGET="prod"               ;;
    esac
done

echo -e "${GREEN}[seed]${NC} Seeding project=$PROJECT venue=$VENUE target=$TARGET"

# ── Firestore seed ────────────────────────────────────────────────────────────
if [ "$TARGET" = "emulator" ]; then
    FIRESTORE_EMULATOR_HOST="${FIRESTORE_EMULATOR_HOST:-localhost:8200}" \
        python3 "$ROOT/database/firestore_seed.py" \
        --project="$PROJECT" --venue-id="$VENUE"
else
    echo -e "${YELLOW}[seed]${NC} Seeding REAL Firestore (project=$PROJECT)"
    read -r -p "Are you sure? [y/N] " confirm
    [[ "$confirm" =~ ^[Yy]$ ]] || { echo "Aborted."; exit 0; }
    python3 "$ROOT/database/firestore_seed.py" --project="$PROJECT" --venue-id="$VENUE"
fi

# ── BigQuery setup (skip in emulator mode — no BQ emulator available) ─────────
if [ "$TARGET" = "prod" ]; then
    echo -e "${GREEN}[seed]${NC} Setting up BigQuery datasets and tables..."
    bash "$ROOT/database/bigquery_setup.sh" "$PROJECT"
else
    echo -e "${YELLOW}[seed]${NC} Skipping BigQuery setup (emulator mode — no BQ emulator)"
fi

echo ""
echo -e "${GREEN}[seed]${NC} Done ✓"
