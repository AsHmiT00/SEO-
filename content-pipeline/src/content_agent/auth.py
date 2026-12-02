"""Cookie-based session authentication for the dashboard.

Design choices, given the actual scale here (a handful of named
teammates via a staging link -- not public signup):

- Users live in the `AUTH_USERS_JSON` env var (a JSON object, managed via
  `manage_users.py`), password hashed with bcrypt -- never stored or
  logged in plain text. This used to be a local `auth_users.json` file;
  it's an env var now so it survives on read-only/ephemeral deployments
  like Vercel.
- A session is a signed, expiring JWT stored in an httpOnly cookie. It is
  never readable by JavaScript, unlike a token kept in localStorage --
  that matters because an XSS bug anywhere in the frontend could read
  localStorage but cannot read an httpOnly cookie.
- No refresh-token machinery: sessions just expire after
  `session_max_age_minutes` and the person logs in again. That's the
  right amount of complexity for an internal tool with a few users.
- Failed login attempts are rate-limited per (IP, username) in memory.
  This resets on server restart -- an acceptable tradeoff here; a
  persistent store would be overkill for this scale.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Cookie, HTTPException, Request

from content_agent.config import get_settings

_JWT_ALGORITHM = "HS256"

# --- login rate limiting (in-memory; resets on restart) --------------------
_MAX_ATTEMPTS = 5
_LOCKOUT_SECONDS = 300  # 5 minutes
_failed_attempts: dict[str, list[float]] = {}


def _rate_limit_key(request: Request, username: str) -> str:
    client_ip = request.client.host if request.client else "unknown"
    return f"{client_ip}:{username.lower()}"


def check_rate_limit(request: Request, username: str) -> None:
    key = _rate_limit_key(request, username)
    now = time.time()
    recent = [t for t in _failed_attempts.get(key, []) if now - t < _LOCKOUT_SECONDS]
    _failed_attempts[key] = recent
    if len(recent) >= _MAX_ATTEMPTS:
        raise HTTPException(429, "Too many failed login attempts. Try again in a few minutes.")


def record_failed_attempt(request: Request, username: str) -> None:
    key = _rate_limit_key(request, username)
    _failed_attempts.setdefault(key, []).append(time.time())


def clear_failed_attempts(request: Request, username: str) -> None:
    _failed_attempts.pop(_rate_limit_key(request, username), None)


# --- user store --------------------------------------------------------------


def _load_users() -> dict:
    raw = get_settings().auth_users_json
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        # Fail loudly rather than silently treating a malformed env var as
        # "no users" -- that would look like every login is a wrong
        # password, which is confusing to debug on a deployed environment
        # where you can't just print() and check.
        raise RuntimeError(
            f"AUTH_USERS_JSON is not valid JSON: {exc}. "
            "Re-generate it with `python manage_users.py list --json`, "
            "or add/remove a user with manage_users.py."
        ) from exc


def verify_credentials(username: str, password: str) -> Optional[dict]:
    """Returns {'username', 'role'} if valid, else None."""
    users = _load_users()
    user = users.get(username.lower())
    if not user:
        # Run a dummy bcrypt check anyway so a nonexistent username doesn't
        # respond measurably faster than a wrong password (basic
        # timing-attack hygiene -- avoids leaking which usernames exist).
        bcrypt.checkpw(b"x", bcrypt.hashpw(b"x", bcrypt.gensalt()))
        return None
    if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
        return None
    return {"username": username.lower(), "role": user.get("role", "member")}


# --- session tokens -----------------------------------------------------------


def create_session_token(username: str, role: str) -> str:
    settings = get_settings()
    if not settings.secret_key:
        raise RuntimeError(
            "SECRET_KEY is not set. Generate one with: "
            "python -c \"import secrets; print(secrets.token_hex(32))\" "
            "and add it to .env before enabling login."
        )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.session_max_age_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=_JWT_ALGORITHM)


def decode_session_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[_JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Session expired, please log in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid session.")


def get_current_user(session: Optional[str] = Cookie(default=None)) -> dict:
    """FastAPI dependency. Add to any route (or a whole router) that
    requires a logged-in user."""
    if not session:
        raise HTTPException(401, "Not authenticated.")
    payload = decode_session_token(session)
    return {"username": payload["sub"], "role": payload.get("role", "member")}