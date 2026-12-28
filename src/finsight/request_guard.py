"""Small, process-local HTTP safeguards for the single-worker portfolio API."""
from __future__ import annotations

import asyncio
from collections import deque
import math
from threading import BoundedSemaphore, Lock
import time

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY_BYTES = 64 * 1024
MAX_TARGET_BYTES = 4096
BODY_READ_SECONDS = 10
API_PER_MINUTE = 300
PEER_PER_MINUTE = 120
GUEST_PER_15_MINUTES = 4
PASSWORD_PER_MINUTE = 12
GLOBAL_PASSWORD_PER_MINUTE = 30
MAX_API_IN_FLIGHT = 16
MAX_PASSWORD_IN_FLIGHT = 2


class WindowBudget:
    """Bounded in-memory sliding window; refuse new keys when all slots are busy."""

    def __init__(self, limit: int, seconds: float, max_keys: int = 1024):
        self.limit = limit
        self.seconds = seconds
        self.max_keys = max_keys
        self._events: dict[str, deque[float]] = {}
        self._lock = Lock()

    def reserve(self, key: str) -> int:
        """Return zero on success, otherwise a positive Retry-After in seconds."""
        now = time.monotonic()
        cutoff = now - self.seconds
        with self._lock:
            # Remove keys whose most recent event has expired. A live key is
            # never evicted to let an attacker reset another client's budget.
            for old_key, events in list(self._events.items()):
                if events[-1] <= cutoff:
                    del self._events[old_key]
            events = self._events.get(key)
            if events is None:
                if len(self._events) >= self.max_keys:
                    return max(1, math.ceil(self.seconds))
                events = self._events[key] = deque()
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.limit:
                return max(1, math.ceil(events[0] + self.seconds - now))
            events.append(now)
            return 0


class RequestGuard:
    """ASGI wrapper: bound API input/traffic before parsing or database access."""

    def __init__(self, app):
        self.app = app
        self.global_api = WindowBudget(API_PER_MINUTE, 60, max_keys=1)
        self.peer_api = WindowBudget(PEER_PER_MINUTE, 60)
        self.guest_entry = WindowBudget(GUEST_PER_15_MINUTES, 900)
        self.password_peer = WindowBudget(PASSWORD_PER_MINUTE, 60)
        self.password_global = WindowBudget(GLOBAL_PASSWORD_PER_MINUTE, 60, max_keys=1)
        self.api_slots = BoundedSemaphore(MAX_API_IN_FLIGHT)
        self.password_slots = BoundedSemaphore(MAX_PASSWORD_IN_FLIGHT)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        is_api = path == "/api" or path.startswith("/api/")
        method = scope.get("method")
        auth_path = path.rstrip("/")
        password_request = method == "POST" and auth_path in (
            "/api/v1/auth/login", "/api/v1/auth/register"
        )

        async def protected_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                if is_api:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        async def reject(status, detail, retry_after=None):
            headers = {"Retry-After": str(retry_after)} if retry_after is not None else {}
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(
                scope, receive, protected_send
            )

        if not is_api:
            return await self.app(scope, receive, protected_send)

        # Use the ASGI peer only. Forwarded headers may be interpreted by the
        # server solely for its configured trusted proxies, not by this app.
        client = scope.get("client")
        peer = client[0] if client else "unknown"
        budgets = [(self.global_api, "all"), (self.peer_api, peer)]
        if password_request:
            budgets += [(self.password_global, "all"), (self.password_peer, peer)]
        elif method == "POST" and auth_path == "/api/v1/auth/guest":
            budgets += [(self.guest_entry, peer)]

        for budget, key in budgets:
            retry = budget.reserve(key)
            if retry:
                return await reject(429, "Too many requests. Please try again later.", retry)

        target = scope.get("raw_path") or path.encode("utf-8")
        if len(target) + len(scope.get("query_string", b"")) > MAX_TARGET_BYTES:
            return await reject(414, "Request URL is too long.")

        lengths = [v for k, v in scope.get("headers", []) if k.lower() == b"content-length"]
        if lengths:
            if len(lengths) != 1 or not lengths[0].isdigit() or len(lengths[0]) > 12:
                return await reject(400, "Invalid Content-Length.")
            if int(lengths[0]) > MAX_BODY_BYTES:
                return await reject(413, "Request body exceeds 64 KiB.")

        if not self.api_slots.acquire(blocking=False):
            return await reject(429, "The service is busy. Please try again shortly.", 2)
        password_acquired = False
        try:
            if password_request:
                password_acquired = self.password_slots.acquire(blocking=False)
                if not password_acquired:
                    return await reject(429, "Authentication is busy. Please try again shortly.", 2)

            async def read_body():
                body = bytearray()
                while True:
                    msg = await receive()
                    if msg["type"] == "http.disconnect":
                        return None
                    chunk = msg.get("body", b"")
                    if len(body) + len(chunk) > MAX_BODY_BYTES:
                        raise OverflowError
                    body.extend(chunk)
                    if not msg.get("more_body", False):
                        return bytes(body)

            try:
                body = await asyncio.wait_for(read_body(), timeout=BODY_READ_SECONDS)
            except OverflowError:
                return await reject(413, "Request body exceeds 64 KiB.")
            except asyncio.TimeoutError:
                return await reject(408, "Request body read timed out.")
            if body is None:
                return
            if lengths and len(body) != int(lengths[0]):
                return await reject(400, "Content-Length does not match request body.")

            delivered = False

            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, replay, protected_send)
        finally:
            if password_acquired:
                self.password_slots.release()
            self.api_slots.release()
