"""
StadiumIQ — FastAPI Application Entry Point

Starts the AI-powered stadium operations platform backend.
All routes are versioned under /api/v1/
"""
from __future__ import annotations
import logging
import sys
from contextlib import asynccontextmanager
from datetime import datetime

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.middleware import (
    RequestLoggingMiddleware,
    RateLimitMiddleware,
    global_exception_handler,
)
from app.routers import alerts, chat, crowd, incidents, match, navigation, parking, sustainability, operations

# ── Logging setup ─────────────────────────────────────────────────────────────
settings = get_settings()

structlog.configure(
    wrapper_class=structlog.make_filtering_bound_logger(
        getattr(logging, settings.log_level.upper(), logging.INFO)
    ),
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer() if settings.is_production
        else structlog.dev.ConsoleRenderer(),
    ],
)
logging.basicConfig(
    stream=sys.stdout,
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
)
log = logging.getLogger(__name__)


# ── Application lifecycle ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown tasks."""
    log.info(
        "StadiumIQ backend starting  env=%s  project=%s",
        settings.environment,
        settings.google_cloud_project,
    )
    # Pre-warm the Firestore client and ARIA agent on startup
    from app.services.firestore_service import get_firestore_client
    from app.agents.aria_agent import ARIAAgent
    get_firestore_client()
    ARIAAgent()
    log.info("StadiumIQ backend ready ✓")
    yield
    log.info("StadiumIQ backend shutting down.")


# ── FastAPI app ────────────────────────────────────────────────────────────────

app = FastAPI(
    title="StadiumIQ API",
    description=(
        "AI-powered smart stadium operations platform for FIFA World Cup 2026. "
        "Powered by Gemini 2.5 Pro and Google Cloud."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ── Middleware (order matters — outermost added last) ──────────────────────────
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time"],
)
app.add_middleware(RateLimitMiddleware, window_seconds=60)
app.add_middleware(RequestLoggingMiddleware)

# ── Exception handler ──────────────────────────────────────────────────────────
app.add_exception_handler(Exception, global_exception_handler)

# ── Routers ────────────────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"

app.include_router(chat.router,           prefix=API_PREFIX)
app.include_router(crowd.router,          prefix=API_PREFIX)
app.include_router(incidents.router,      prefix=API_PREFIX)
app.include_router(match.router,          prefix=API_PREFIX)
app.include_router(parking.router,        prefix=API_PREFIX)
app.include_router(alerts.router,         prefix=API_PREFIX)
app.include_router(sustainability.router, prefix=API_PREFIX)
app.include_router(navigation.router,     prefix=API_PREFIX)
app.include_router(operations.router,     prefix=API_PREFIX)


# ── System endpoints ───────────────────────────────────────────────────────────

@app.get("/health", tags=["System"], summary="Health check")
async def health_check() -> dict:
    """
    Returns system health status. Used by Cloud Run liveness probes
    and docker-compose healthchecks.
    """
    from app.services.firestore_service import get_firestore_client
    services: dict[str, str] = {}

    # Firestore ping
    try:
        client = get_firestore_client()
        services["firestore"] = "ok"
    except Exception as exc:
        services["firestore"] = f"error: {exc}"

    overall = "ok" if all(v == "ok" for v in services.values()) else "degraded"

    return {
        "status": overall,
        "version": "1.0.0",
        "environment": settings.environment,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "services": services,
    }


@app.get("/", tags=["System"], include_in_schema=False)
async def root() -> JSONResponse:
    return JSONResponse({
        "name": "StadiumIQ API",
        "version": "1.0.0",
        "tagline": "Every fan. Every second. Every decision — powered by AI.",
        "docs": "/docs",
    })


# ── Dev server entrypoint ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        workers=1 if settings.environment == "development" else settings.backend_workers,
        reload=settings.environment == "development",
        log_level=settings.log_level.lower(),
    )
