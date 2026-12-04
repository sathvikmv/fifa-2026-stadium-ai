#!/usr/bin/env bash
# StadiumIQ — Stop all development processes
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIDS_FILE="$ROOT/.dev-pids"

GREEN='\033[0;32m'; NC='\033[0m'

if [ ! -f "$PIDS_FILE" ]; then
    echo "No .dev-pids file found — nothing to stop."
    exit 0
fi

echo -e "${GREEN}[dev]${NC} Stopping StadiumIQ development stack..."

while IFS= read -r pid; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null && echo "  Stopped PID $pid"
    fi
done < "$PIDS_FILE"

rm -f "$PIDS_FILE"

# Also kill by port in case PIDs drifted
for port in 8080 3000 3001 8200 8085; do
    if command -v lsof &>/dev/null; then
        lsof -ti:"$port" | xargs kill -9 2>/dev/null || true
    fi
done

echo -e "${GREEN}[dev]${NC} All processes stopped."
