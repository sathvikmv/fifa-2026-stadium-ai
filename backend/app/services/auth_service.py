"""
StadiumIQ — Authentication & Authorisation Service
Validates Firebase ID tokens and issues internal JWTs for service-to-service calls.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import Any

import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.models.schemas import FanProfile, UserRole

log = logging.getLogger(__name__)
settings = get_settings()

bearer_scheme = HTTPBearer(auto_error=False)

# Initialise Firebase Admin SDK once
try:
    firebase_admin.get_app()
except ValueError:
    cred = credentials.ApplicationDefault()
    firebase_admin.initialize_app(cred, {"projectId": settings.firebase_project_id})


# ── Token utilities ───────────────────────────────────────────────────────────

def create_internal_token(subject: str, role: str, extra: dict | None = None) -> str:
    """Mint a short-lived internal JWT for service-to-service calls."""
    payload = {
        "sub": subject,
        "role": role,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes),
        **(extra or {}),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_internal_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret_key,
                          algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
        ) from exc


async def verify_firebase_token(id_token: str) -> dict:
    """Verify a Firebase ID token. Returns the decoded claims dict."""
    try:
        decoded = firebase_auth.verify_id_token(id_token)
        return decoded
    except Exception as exc:
        log.warning("Firebase token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Firebase ID token.",
        ) from exc


# ── FastAPI dependency injectors ──────────────────────────────────────────────

async def get_current_fan(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> FanProfile:
    """
    Dependency: extracts and validates the Bearer token.
    Returns a FanProfile. Anonymous access returns a guest profile.
    """
    if credentials is None:
        # Anonymous fan — limited access
        return FanProfile(
            fan_id="anonymous",
            display_name="Guest",
            role=UserRole.ANONYMOUS_FAN,
        )

    token = credentials.credentials

    # Try Firebase ID token first (fan-facing)
    try:
        claims = await verify_firebase_token(token)
        return FanProfile(
            fan_id=claims["uid"],
            display_name=claims.get("name", "Fan"),
            language=claims.get("language", "en"),
            section=claims.get("section"),
            row=claims.get("row"),
            seat_number=claims.get("seat_number"),
            venue_id=claims.get("venue_id"),
            match_id=claims.get("match_id"),
            role=UserRole(claims.get("role", UserRole.REGISTERED_FAN)),
        )
    except HTTPException:
        pass

    # Fall back to internal JWT (operator / service account)
    try:
        payload = decode_internal_token(token)
        return FanProfile(
            fan_id=payload["sub"],
            display_name=payload.get("name", "Operator"),
            role=UserRole(payload.get("role", UserRole.VENUE_STAFF)),
        )
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
        )


def require_role(*allowed_roles: UserRole):
    """Dependency factory — raises 403 if the user's role is not in allowed_roles."""
    async def _check(fan: FanProfile = Depends(get_current_fan)) -> FanProfile:
        if fan.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{fan.role}' is not authorised for this endpoint.",
            )
        return fan
    return _check


# Convenience pre-built role guards
require_operator = require_role(
    UserRole.VENUE_STAFF, UserRole.ZONE_SUPERVISOR, UserRole.SECURITY_COMMANDER,
    UserRole.MEDICAL_CHIEF, UserRole.VENUE_DIRECTOR, UserRole.TOURNAMENT_DIRECTOR,
)
require_security = require_role(
    UserRole.SECURITY_COMMANDER, UserRole.VENUE_DIRECTOR, UserRole.TOURNAMENT_DIRECTOR,
)
require_medical = require_role(
    UserRole.MEDICAL_CHIEF, UserRole.VENUE_DIRECTOR, UserRole.TOURNAMENT_DIRECTOR,
)
require_director = require_role(
    UserRole.VENUE_DIRECTOR, UserRole.TOURNAMENT_DIRECTOR,
)
