"""Session authentication, Argon2id password hashing, CSRF protection, and login throttling."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
import hashlib
import os
import re
import secrets
from threading import Lock
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, Response

SESSION_COOKIE_NAME = "finsight_session"
CSRF_HEADER_NAME = "X-CSRF-Token"

ABSOLUTE_TTL = timedelta(days=7)
IDLE_TTL = timedelta(hours=24)
GUEST_TTL = timedelta(hours=2)
GUEST_WRITE_LIMIT = 60
GUEST_ISSUANCE_LIMIT = 20
# Leave a grace period for requests accepted immediately before expiration.
GUEST_PURGE_GRACE = timedelta(hours=1)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PH = PasswordHasher()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    return _PH.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return bool(_PH.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def validate_email(email: str) -> str:
    norm = (email or "").strip().lower()
    if not _EMAIL_RE.fullmatch(norm):
        raise ValueError("Enter a valid email address.")
    return norm


def validate_password(password: str) -> str:
    if not password or len(password) < 8 or len(password) > 128:
        raise ValueError("Password must be between 8 and 128 characters.")
    return password


def registration_enabled() -> bool:
    raw = os.getenv("FINSIGHT_ALLOW_REGISTRATION", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def guest_enabled() -> bool:
    return os.getenv("FINSIGHT_ALLOW_GUEST", "0").strip().lower() in {"1", "true", "yes", "on"}


def cleanup_guests(app_store) -> None:
    app_store.purge_expired_guests((_utc_now() - GUEST_PURGE_GRACE).isoformat())


def issue_guest_session(app_store) -> tuple[dict, str, str]:
    cleanup_guests(app_store)
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    expires_at = (_utc_now() + GUEST_TTL).isoformat()
    user = app_store.create_guest(_hash_token(token), csrf_token, expires_at, GUEST_ISSUANCE_LIMIT)
    if user is None:
        raise HTTPException(429, "Guest capacity is currently full. Please try again later.")
    return user, token, csrf_token


def cookie_secure_flag(request: Request) -> bool:
    env_flag = os.getenv("FINSIGHT_COOKIE_SECURE", "").strip().lower()
    if env_flag in {"1", "true", "yes"}:
        return True
    if env_flag in {"0", "false", "no"}:
        return False
    # ASGI scheme is resolved by the server; do not trust raw forwarded headers.
    return request.url.scheme == "https"


def set_session_cookie(response: Response, request: Request, token: str, *, guest: bool = False) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
        secure=cookie_secure_flag(request),
        max_age=int((GUEST_TTL if guest else ABSOLUTE_TTL).total_seconds()),
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=cookie_secure_flag(request),
    )


class AuthThrottle:
    """Bounded sliding-window failure limiter keyed by client host + email."""

    def __init__(self, max_failures: int = 10, window_seconds: int = 900, max_keys: int = 1024):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _prune(self, dq: deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while dq and dq[0] < cutoff:
            dq.popleft()

    def _prune_keys(self, now: float) -> None:
        cutoff = now - self.window_seconds
        for key, dq in list(self._failures.items()):
            if not dq or dq[-1] <= cutoff:
                del self._failures[key]

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._prune_keys(now)
            dq = self._failures.get(key)
            if not dq:
                if len(self._failures) >= self.max_keys:
                    raise HTTPException(429, "Authentication is busy. Please try again later.")
                return
            self._prune(dq, now)
            if len(dq) >= self.max_failures:
                raise HTTPException(429, "Too many failed login attempts. Wait before retrying.")

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._prune_keys(now)
            if key not in self._failures and len(self._failures) >= self.max_keys:
                raise HTTPException(429, "Authentication is busy. Please try again later.")
            dq = self._failures.setdefault(key, deque(maxlen=self.max_failures))
            self._prune(dq, now)
            dq.append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


def check_trusted_origin(request: Request, allowed_origins: list[str]) -> None:
    """Validate Origin (when sent by browser) and JSON content-type on credential/state-changing requests."""
    origin = request.headers.get("origin")
    if origin:
        req_origin = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
        allowed = {o.rstrip("/") for o in allowed_origins} | {req_origin}
        if origin.rstrip("/") not in allowed:
            raise HTTPException(403, "Untrusted request origin.")


def check_json_content_type(request: Request) -> None:
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        raise HTTPException(415, "Expected application/json request body.")


def issue_session(app_store, user_id: str) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    now = _utc_now()
    abs_exp = (now + ABSOLUTE_TTL).isoformat()
    idle_exp = (now + IDLE_TTL).isoformat()
    app_store.create_session(_hash_token(token), user_id, csrf_token, abs_exp, idle_exp)
    return token, csrf_token


def resolve_session(app_store, request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    sess = app_store.get_session(_hash_token(token))
    if not sess:
        return None
    now = _utc_now()
    try:
        abs_exp = datetime.fromisoformat(sess["expires_at"])
        idle_exp = datetime.fromisoformat(sess["idle_expires_at"])
    except ValueError:
        app_store.delete_session(sess["token_hash"])
        return None
    if now >= abs_exp or now >= idle_exp:
        app_store.delete_session(sess["token_hash"])
        return None
    is_guest = sess["guest_expires_at"] is not None
    if is_guest:
        if not guest_enabled():
            return None
        try:
            if now >= datetime.fromisoformat(sess["guest_expires_at"]):
                app_store.delete_session(sess["token_hash"])
                return None
        except (ValueError, TypeError):
            return None
    else:
        app_store.touch_session(sess["token_hash"], min(abs_exp, now + IDLE_TTL).isoformat())
    return {
        "token_hash": sess["token_hash"],
        "csrf_token": sess["csrf_token"],
        "user": {
            "id": sess["user_id"],
            "email": "" if is_guest else sess["email"],
            "is_guest": is_guest,
            "guest_expires_at": sess["guest_expires_at"],
            "display_name": sess["display_name"],
            "created_at": sess["user_created_at"],
        },
    }


def provision_optional_demo_user(app_store) -> None:
    """Create a demo account only when explicitly supplied via environment variables (never hardcoded)."""
    email = os.getenv("FINSIGHT_DEMO_EMAIL", "").strip()
    password = os.getenv("FINSIGHT_DEMO_PASSWORD", "")
    name = os.getenv("FINSIGHT_DEMO_NAME", "Research Analyst").strip() or "Research Analyst"
    if not email or not password:
        return
    try:
        norm = validate_email(email)
        validate_password(password)
    except ValueError:
        return
    if not app_store.get_user_by_email(norm):
        app_store.create_user(norm, name, hash_password(password))
