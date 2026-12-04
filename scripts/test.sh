#!/usr/bin/env bash
# StadiumIQ — Run the full backend test suite
# Usage: bash scripts/test.sh [--coverage] [--watch]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GREEN='\033[0;32m'; NC='\033[0m'

COVERAGE=0
WATCH=0
VERBOSE=0
for arg in "$@"; do
    case "$arg" in
        --coverage) COVERAGE=1 ;;
        --watch)    WATCH=1    ;;
        -v|--verbose) VERBOSE=1 ;;
    esac
done

cd "$ROOT/backend"

# Ensure test deps installed
pip install -e ".[dev]" --quiet

echo -e "${GREEN}[test]${NC} Running StadiumIQ test suite..."
echo ""

PYTEST_ARGS=(
    "tests/"
    "--tb=short"
    "-x"            # Stop on first failure
    "-q"
)

if [ "$VERBOSE" -eq 1 ]; then
    PYTEST_ARGS+=("-v")
fi

if [ "$COVERAGE" -eq 1 ]; then
    PYTEST_ARGS+=(
        "--cov=app"
        "--cov-report=term-missing"
        "--cov-report=html:htmlcov"
        "--cov-report=xml:coverage.xml"
    )
fi

if [ "$WATCH" -eq 1 ]; then
    # ptw = pytest-watch
    pip install pytest-watch --quiet
    ptw -- "${PYTEST_ARGS[@]}"
else
    # Set emulator env vars so tests can connect to local emulators if running
    FIRESTORE_EMULATOR_HOST="${FIRESTORE_EMULATOR_HOST:-localhost:8200}" \
    PUBSUB_EMULATOR_HOST="${PUBSUB_EMULATOR_HOST:-localhost:8085}" \
    GOOGLE_CLOUD_PROJECT="stadiumiq-test" \
    ENVIRONMENT="development" \
    JWT_SECRET_KEY="test-secret-key-that-is-32-chars!!" \
    LOG_LEVEL="WARNING" \
        python3 -m pytest "${PYTEST_ARGS[@]}"

    if [ "$COVERAGE" -eq 1 ]; then
        echo ""
        echo -e "${GREEN}[test]${NC} Coverage report written to: backend/htmlcov/index.html"
    fi
fi
