#!/usr/bin/env bash
# =============================================================================
# StadiumIQ — Full Local Development Stack Startup
# Starts: Firestore emulator, Pub/Sub emulator, backend, IoT simulator,
#         command-center, and fan-app in the background.
# Usage:  bash scripts/dev.sh
# Stop:   bash scripts/stop.sh
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDS_FILE="$ROOT/.dev-pids"

# Colour helpers
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${GREEN}[dev]${NC} $*"; }
warn()  { echo -e "${YELLOW}[dev]${NC} $*"; }
error() { echo -e "${RED}[dev]${NC} $*" >&2; }

# Check pre-requisites
require() { command -v "$1" &>/dev/null || { error "Required: $1 not found"; exit 1; }; }
require python3
require node
require npm

info "Starting StadiumIQ development stack..."
echo "" > "$PIDS_FILE"

# ── 1. Copy .env if not present ───────────────────────────────────────────────
if [ ! -f "$ROOT/.env" ]; then
    warn ".env not found — copying from .env.example"
    cp "$ROOT/.env.example" "$ROOT/.env"
    warn "Edit .env and add your API keys, then re-run this script."
fi

# ── 2. Start Firestore emulator ───────────────────────────────────────────────
info "Starting Firestore emulator on :8200..."
FIRESTORE_EMULATOR_HOST=localhost:8200 \
    gcloud emulators firestore start \
    --host-port=localhost:8200 \
    --project=stadiumiq-dev \
    &>/tmp/stadiumiq-firestore.log &
echo "$!" >> "$PIDS_FILE"
sleep 3

# ── 3. Start Pub/Sub emulator ─────────────────────────────────────────────────
info "Starting Pub/Sub emulator on :8085..."
PUBSUB_EMULATOR_HOST=localhost:8085 \
    gcloud emulators pubsub start \
    --host-port=localhost:8085 \
    --project=stadiumiq-dev \
    &>/tmp/stadiumiq-pubsub.log &
echo "$!" >> "$PIDS_FILE"
sleep 3

# ── 4. Seed Firestore with demo data ──────────────────────────────────────────
info "Seeding Firestore with demo data..."
FIRESTORE_EMULATOR_HOST=localhost:8200 \
    python3 "$ROOT/database/firestore_seed.py" \
    --project=stadiumiq-dev \
    --venue-id=demo_stadium \
    || warn "Seeding failed — running without demo data"

# ── 5. Install Python backend dependencies ────────────────────────────────────
info "Installing Python dependencies..."
cd "$ROOT/backend"
pip install -e ".[dev]" --quiet || warn "pip install failed — may use cached deps"
cd "$ROOT"

# ── 6. Start FastAPI backend ──────────────────────────────────────────────────
info "Starting FastAPI backend on :8080..."
FIRESTORE_EMULATOR_HOST=localhost:8200 \
PUBSUB_EMULATOR_HOST=localhost:8085 \
GOOGLE_CLOUD_PROJECT=stadiumiq-dev \
ENVIRONMENT=development \
LOG_LEVEL=INFO \
    python3 -m uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 8080 \
    --reload \
    --reload-dir "$ROOT/backend/app" \
    --app-dir "$ROOT/backend" \
    &>/tmp/stadiumiq-backend.log &
echo "$!" >> "$PIDS_FILE"
sleep 3

# ── 7. Start IoT simulator ─────────────────────────────────────────────────────
info "Starting IoT simulator (2× speed, 30s ticks)..."
FIRESTORE_EMULATOR_HOST=localhost:8200 \
PUBSUB_EMULATOR_HOST=localhost:8085 \
GOOGLE_CLOUD_PROJECT=stadiumiq-dev \
PYTHONPATH="$ROOT/backend" \
    python3 -m app.realtime.iot_simulator \
    --venue demo_stadium \
    --speed 2.0 \
    --interval 30 \
    &>/tmp/stadiumiq-simulator.log &
echo "$!" >> "$PIDS_FILE"

# ── 8. Install and start Command Center ──────────────────────────────────────
info "Installing Command Center dependencies..."
cd "$ROOT/frontend/command-center"
npm install --silent
info "Starting Command Center on :3000..."
VITE_API_URL=http://localhost:8080 \
    npm run dev \
    &>/tmp/stadiumiq-command-center.log &
echo "$!" >> "$PIDS_FILE"
cd "$ROOT"

# ── 9. Install and start Fan App ─────────────────────────────────────────────
info "Installing Fan App dependencies..."
cd "$ROOT/frontend/fan-app"
npm install --silent
info "Starting Fan App on :3001..."
VITE_API_URL=http://localhost:8080 \
    npm run dev \
    &>/tmp/stadiumiq-fan-app.log &
echo "$!" >> "$PIDS_FILE"
cd "$ROOT"

# ── Done ───────────────────────────────────────────────────────────────────────
sleep 3
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo -e "${GREEN}  StadiumIQ development stack is running!${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "  Backend API:      http://localhost:8080"
echo "  API Docs:         http://localhost:8080/docs"
echo "  Command Center:   http://localhost:3000"
echo "  Fan App:          http://localhost:3001"
echo "  Firestore:        localhost:8200"
echo "  Pub/Sub:          localhost:8085"
echo ""
echo "  Logs:             /tmp/stadiumiq-*.log"
echo "  Stop all:         bash scripts/stop.sh"
echo ""
