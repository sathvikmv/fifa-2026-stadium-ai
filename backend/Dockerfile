# ── StadiumIQ Backend — Production Dockerfile ────────────────────────────────
# Multi-stage build: deps stage caches pip installs separately from source.
# Final image runs as non-root user with minimal attack surface.

# ── Stage 1: dependency resolver ─────────────────────────────────────────────
FROM python:3.11-slim AS deps

WORKDIR /build

# Install build tools needed for some native Python extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential gcc libffi-dev libssl-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./

# Export pinned requirements from pyproject.toml
RUN pip install --upgrade pip hatchling \
 && pip install --no-cache-dir -e ".[dev]" 2>/dev/null || true \
 && pip install --no-cache-dir \
        fastapi==0.111.0 \
        uvicorn[standard]==0.29.0 \
        python-multipart==0.0.9 \
        google-cloud-aiplatform==1.57.0 \
        google-generativeai==0.7.2 \
        vertexai==1.57.0 \
        google-cloud-firestore==2.16.0 \
        google-cloud-pubsub==2.21.1 \
        google-cloud-bigquery==3.22.0 \
        google-cloud-storage==2.17.0 \
        google-cloud-discoveryengine==0.13.2 \
        google-cloud-documentai==2.29.0 \
        firebase-admin==6.5.0 \
        langgraph==0.1.14 \
        langchain-google-vertexai==1.0.6 \
        langchain-core==0.2.9 \
        pydantic==2.7.3 \
        pydantic-settings==2.3.1 \
        anyio==4.4.0 \
        httpx==0.27.0 \
        websockets==12.0 \
        python-jose[cryptography]==3.3.0 \
        passlib[bcrypt]==1.7.4 \
        python-dotenv==1.0.1 \
        structlog==24.2.0 \
        tenacity==8.3.0 \
        cachetools==5.3.3

# ── Stage 2: final runtime image ─────────────────────────────────────────────
FROM python:3.11-slim AS runtime

LABEL org.opencontainers.image.title="StadiumIQ Backend"
LABEL org.opencontainers.image.description="AI-powered stadium operations platform — FastAPI backend"
LABEL org.opencontainers.image.version="1.0.0"

WORKDIR /app

# Runtime system dependencies only (no build tools)
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from deps stage
COPY --from=deps /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

# Copy application source
COPY app/ ./app/

# Create non-root user
RUN addgroup --system --gid 1001 appgroup \
 && adduser  --system --uid 1001 --gid 1001 --no-create-home appuser \
 && chown -R appuser:appgroup /app

USER appuser

# Cloud Run listens on $PORT; default 8080
ENV PORT=8080 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

EXPOSE 8080

# Liveness probe endpoint: GET /health
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

CMD ["sh", "-c", \
     "uvicorn app.main:app \
      --host 0.0.0.0 \
      --port ${PORT} \
      --workers ${BACKEND_WORKERS:-4} \
      --loop uvloop \
      --access-log \
      --log-level ${LOG_LEVEL:-info}"]
