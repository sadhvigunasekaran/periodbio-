"""HTTP security headers and sliding-window API rate limiting middleware.

Design notes:
- Pure Python / Starlette ASGI middleware (zero Redis or native-extension deps),
  fully compatible with Python 3.14 and single-instance cloud deployments.
- Rate limits key on authenticated JWT `sub` when a Bearer token is present (so
  multiple users sharing home/campus Wi-Fi NAT do not throttle each other),
  falling back to client IP for unauthenticated/auth routes.
- Prioritises stricter limits on Groq-backed BioPulse endpoints while remaining
  generous for normal human usage.
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Callable

import jwt
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.config import Settings

WINDOW_SECONDS = 60.0


def _extract_ip_key(request: Request) -> str:
    """Derive a client IP identity (respecting single reverse-proxy X-Forwarded-For)."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return f"ip:{first_ip}"

    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


def _extract_user_key(request: Request) -> str | None:
    """Extract JWT `sub` claim if a syntactically valid Bearer token is present."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            try:
                claims = jwt.decode(token, options={"verify_signature": False})
                sub = claims.get("sub")
                if isinstance(sub, str) and sub.strip():
                    return f"user:{sub.strip()}"
            except Exception:
                pass
    return None


def _classify_bucket(method: str, path: str) -> str | None:
    """Map request path/method to a rate-limit bucket, or None if exempt."""
    if method == "OPTIONS" or path == "/health" or not path.startswith("/api/"):
        return None
    if path.startswith("/api/v1/biopulse/") and method == "POST":
        return "biopulse"
    if path.startswith("/api/v1/auth/") and method == "POST":
        return "auth"
    return "general"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Async-safe in-memory sliding-window rate limiter.

    Enforces:
    - Per-IP limits on unauthenticated and `/api/v1/auth/*` endpoints.
    - Per-user (`sub`) limits on authenticated endpoints, paired with a
      per-IP ceiling (4x the per-user limit) so multiple users sharing a NAT
      do not throttle each other while forged-`sub` token floods from a single IP
      are still bounded.
    """

    IP_CEILING_MULTIPLIER = 4

    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        clock: Callable[[], float] | None = None,
    ) -> None:
        super().__init__(app)
        self._enabled = settings.rate_limit_enabled
        self._limits = {
            "biopulse": settings.rate_limit_biopulse_per_minute,
            "auth": settings.rate_limit_auth_per_minute,
            "general": settings.rate_limit_general_per_minute,
        }
        self._clock = clock or time.monotonic
        self._buckets: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()
        self._last_prune = self._clock()

    def _check_bucket(
        self, bucket_key: str, limit: int, now: float, cutoff: float
    ) -> tuple[bool, int, int]:
        entries = self._buckets.setdefault(bucket_key, deque())
        while entries and entries[0] <= cutoff:
            entries.popleft()
        if len(entries) >= limit:
            retry_after = max(1, int(WINDOW_SECONDS - (now - entries[0])) + 1)
            return False, 0, retry_after
        return True, max(0, limit - len(entries) - 1), 0

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        if not self._enabled:
            return await call_next(request)

        bucket_name = _classify_bucket(request.method, request.url.path)
        if bucket_name is None:
            return await call_next(request)

        limit = self._limits[bucket_name]
        ip_key = _extract_ip_key(request)
        # Never trust Authorization headers on auth endpoints (login/register)
        user_key = None if bucket_name == "auth" else _extract_user_key(request)
        now = self._clock()
        cutoff = now - WINDOW_SECONDS

        async with self._lock:
            # Periodic pruning of idle buckets to keep memory bounded
            if now - self._last_prune > WINDOW_SECONDS:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys:
                    del self._buckets[k]
                self._last_prune = now

            checks: list[tuple[str, int]] = []
            if user_key is not None:
                checks.append((f"{bucket_name}:{user_key}", limit))
                checks.append((f"{bucket_name}:nat:{ip_key}", limit * self.IP_CEILING_MULTIPLIER))
            else:
                checks.append((f"{bucket_name}:{ip_key}", limit))

            primary_remaining = limit
            for idx, (b_key, b_limit) in enumerate(checks):
                allowed, rem, retry_after = self._check_bucket(b_key, b_limit, now, cutoff)
                if not allowed:
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": (
                                "Too many requests. Please wait a moment before trying again."
                                if bucket_name != "biopulse"
                                else "BioPulse AI rate limit reached. Please wait a few seconds before sending another message."
                            )
                        },
                        headers={
                            "Retry-After": str(retry_after),
                            "X-RateLimit-Limit": str(b_limit),
                            "X-RateLimit-Remaining": "0",
                            "X-RateLimit-Reset": str(retry_after),
                        },
                    )
                if idx == 0:
                    primary_remaining = rem

            for b_key, _ in checks:
                self._buckets[b_key].append(now)

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(primary_remaining)
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attaches standard HTTP security response headers to all API responses."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        super().__init__(app)
        self._is_production = settings.app_env == "production"

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")

        if request.url.path.startswith("/api/") or request.url.path == "/health":
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")

        forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
        if self._is_production or request.url.scheme == "https" or forwarded_proto == "https":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response
