"""Managed shared httpx.AsyncClient connection pools tied to FastAPI lifespan.

Design & safety guarantees:
- Reuses TCP/TLS connections across concurrent requests to Supabase PostgREST
  and Groq API, eliminating per-request TLS handshakes under load.
- Never stores per-user credentials on shared clients: per-request `Authorization`
  headers are passed on each individual call, guaranteeing zero cross-user leakage.
- Cleanly closes all pooled clients during FastAPI shutdown (`lifespan`).
"""

from __future__ import annotations

import httpx

from app.config import Settings


class HTTPClientPool:
    """Container for application-scoped async HTTP clients."""

    def __init__(self, settings: Settings) -> None:
        self.supabase_client = httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=8.0),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30.0,
            ),
        )
        self.groq_client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.groq_timeout_seconds, connect=10.0),
            limits=httpx.Limits(
                max_connections=40,
                max_keepalive_connections=10,
                keepalive_expiry=30.0,
            ),
        )

    async def aclose(self) -> None:
        await self.supabase_client.aclose()
        await self.groq_client.aclose()
