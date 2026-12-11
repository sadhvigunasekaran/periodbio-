"""Automated tests for pre-testing application hardening:

1. Managed shared httpx.AsyncClient connection pooling & FastAPI lifespan cleanup
2. Sliding-window API rate limiting (BioPulse priority, per-user fairness, IP ceiling)
3. HTTP security response headers (including conditional HSTS & API CSP/no-store)
4. PeriodLogUpdate validation (future end_date, invalid date range, empty PATCH) & PostgREST error mapping
5. Profile preference persistence (unit_system, show_scientific_disclaimers, cycle_reminders_enabled)
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.auth import AuthenticatedUser, JWTVerifier, get_jwt_verifier
from app.config import Settings, get_settings
from app.db.repository import SQLiteRepository, SupabasePostgRESTRepository, get_repository
from app.domain.cycle_engine import calculate_cycle_status
from app.main import create_app
from app.services.biopulse import BioPulseService, build_daily_insight_messages
from tests.conftest import TEST_JWT_SECRET, auth_headers


# ── 1. Pooled httpx.AsyncClient & FastAPI Lifespan ───────────────────────────


@pytest.mark.asyncio
async def test_app_lifespan_initialises_and_closes_http_pool(test_settings: Settings) -> None:
    app = create_app(test_settings)
    async with app.router.lifespan_context(app):
        pool = app.state.http_pool
        assert pool is not None
        assert not pool.supabase_client.is_closed
        assert not pool.groq_client.is_closed

    assert pool.supabase_client.is_closed
    assert pool.groq_client.is_closed
    assert app.state.http_pool is None


@pytest.mark.asyncio
async def test_supabase_repository_reuses_pooled_client_without_leaking_user_tokens() -> None:
    observed_auth_headers: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        uid = request.url.params.get("id", "").replace("eq.", "")
        observed_auth_headers.append((uid, request.headers.get("authorization")))
        if request.url.path.endswith("/profiles"):
            return httpx.Response(
                200,
                json=[
                    {
                        "id": uid,
                        "full_name": f"User {uid}",
                        "default_cycle_length": 28,
                        "default_period_length": 5,
                        "age_years": None,
                        "height_cm": None,
                        "weight_kg": None,
                    }
                ],
            )
        return httpx.Response(
            200,
            json=[
                {
                    "user_id": uid,
                    "dietary_preference": "indian_balanced",
                    "unit_system": "metric",
                    "show_scientific_disclaimers": True,
                    "cycle_reminders_enabled": False,
                }
            ],
        )

    shared_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        repo = SupabasePostgRESTRepository(
            supabase_url="https://example.supabase.co",
            publishable_key="sb_publishable_test_key",
            http_client=shared_client,
        )
        user_a = AuthenticatedUser(user_id="user-a", email="a@example.invalid", access_token="token-A")
        user_b = AuthenticatedUser(user_id="user-b", email="b@example.invalid", access_token="token-B")

        prof_a, prof_b = await asyncio.gather(
            repo.get_or_create_profile(user_a),
            repo.get_or_create_profile(user_b),
        )

        assert prof_a["id"] == "user-a"
        assert prof_b["id"] == "user-b"
        assert not shared_client.is_closed
        # Every request carrying id=eq.user-a must have used token-A and vice versa
        profile_calls = [item for item in observed_auth_headers if item[0] in {"user-a", "user-b"}]
        assert ("user-a", "Bearer token-A") in profile_calls
        assert ("user-b", "Bearer token-B") in profile_calls
        assert ("user-a", "Bearer token-B") not in profile_calls
        assert ("user-b", "Bearer token-A") not in profile_calls
    finally:
        await shared_client.aclose()


@pytest.mark.asyncio
async def test_biopulse_service_reuses_pooled_groq_client(test_settings: Settings) -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": f"Pooled BioPulse reply #{call_count}."},
                    }
                ]
            },
        )

    settings = test_settings.model_copy(update={"groq_api_key": "gsk_test_pooled_key"})
    shared_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        svc = BioPulseService(settings=settings, http_client=shared_client)
        status = calculate_cycle_status([], default_cycle_length=28)
        msgs = build_daily_insight_messages(status)

        r1, r2 = await asyncio.gather(svc.complete(msgs), svc.complete(msgs))
        assert r1.ok and r2.ok
        assert call_count == 2
        assert not shared_client.is_closed
    finally:
        await shared_client.aclose()


# ── 2. API Rate Limiting ─────────────────────────────────────────────────────


def _build_limited_app(tmp_path: Path, **overrides: Any):
    cfg = Settings(
        app_env=overrides.pop("app_env", "test"),
        db_backend="sqlite",
        local_dev_db_path=tmp_path / "unused_dev.db",
        test_db_path=tmp_path / "rate_limit_test.db",
        supabase_url="",
        supabase_publishable_key="",
        supabase_jwt_secret=TEST_JWT_SECRET,
        groq_api_key="",
        **overrides,
    )
    repo = SQLiteRepository(cfg.active_sqlite_path)
    app = create_app(cfg)
    app.dependency_overrides[get_settings] = lambda: cfg
    app.dependency_overrides[get_jwt_verifier] = lambda: JWTVerifier(cfg)
    app.dependency_overrides[get_repository] = lambda: repo
    return app


@pytest.mark.asyncio
async def test_rate_limit_prioritises_biopulse_and_isolates_per_user(tmp_path: Path) -> None:
    app = _build_limited_app(
        tmp_path,
        rate_limit_enabled=True,
        rate_limit_biopulse_per_minute=2,
        rate_limit_general_per_minute=50,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        headers_a = auth_headers("rate-user-a", "a@example.invalid")
        headers_b = auth_headers("rate-user-b", "b@example.invalid")

        # User A succeeds twice (up to limit=2)
        r1 = await client.post("/api/v1/biopulse/daily-insight", headers=headers_a)
        r2 = await client.post("/api/v1/biopulse/daily-insight", headers=headers_a)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.headers.get("x-ratelimit-limit") == "2"
        assert r2.headers.get("x-ratelimit-remaining") == "0"

        # Third request from User A is throttled with 429 + Retry-After
        r3 = await client.post("/api/v1/biopulse/daily-insight", headers=headers_a)
        assert r3.status_code == 429
        assert int(r3.headers["retry-after"]) >= 1
        assert "rate limit" in r3.json()["detail"].lower()

        # User B on the same IP still has their own independent quota
        r_b = await client.post("/api/v1/biopulse/daily-insight", headers=headers_b)
        assert r_b.status_code == 200

        # /health and OPTIONS remain exempt even after hitting limits
        health = await client.get("/health")
        assert health.status_code == 200
        opt = await client.options(
            "/api/v1/biopulse/daily-insight",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert opt.status_code == 200


@pytest.mark.asyncio
async def test_rate_limit_auth_endpoints_bound_by_ip_even_with_fake_bearer(tmp_path: Path) -> None:
    app = _build_limited_app(
        tmp_path,
        rate_limit_enabled=True,
        rate_limit_auth_per_minute=2,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for idx in range(2):
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": f"nobody{idx}@example.com", "password": "wrongpassword"},
                headers=auth_headers(f"spoofed-{idx}"),
            )
            assert res.status_code == 401

        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody3@example.com", "password": "wrongpassword"},
            headers=auth_headers("spoofed-3"),
        )
        assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_ip_ceiling_stops_spoofed_sub_flood(tmp_path: Path) -> None:
    app = _build_limited_app(
        tmp_path,
        rate_limit_enabled=True,
        rate_limit_biopulse_per_minute=1,  # IP ceiling = 1 * 4 = 4
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for idx in range(4):
            res = await client.post(
                "/api/v1/biopulse/daily-insight",
                headers=auth_headers(f"distinct-user-{idx}"),
            )
            assert res.status_code == 200

        # 5th distinct sub from the same IP hits the per-IP ceiling (4x)
        throttled = await client.post(
            "/api/v1/biopulse/daily-insight",
            headers=auth_headers("distinct-user-4"),
        )
        assert throttled.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_can_be_disabled(tmp_path: Path) -> None:
    app = _build_limited_app(
        tmp_path,
        rate_limit_enabled=False,
        rate_limit_biopulse_per_minute=1,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        headers = auth_headers("unlimited-user")
        for _ in range(3):
            res = await client.post("/api/v1/biopulse/daily-insight", headers=headers)
            assert res.status_code == 200


# ── 3. HTTP Security Response Headers ────────────────────────────────────────


@pytest.mark.asyncio
async def test_security_headers_attached_to_api_and_health(
    api_client: httpx.AsyncClient,
) -> None:
    health = await api_client.get("/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert health.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert health.headers["cross-origin-opener-policy"] == "same-origin"
    assert "frame-ancestors 'none'" in health.headers["content-security-policy"]
    assert "strict-transport-security" not in health.headers

    api_res = await api_client.get("/api/v1/insights/learn")
    assert api_res.status_code == 200
    assert api_res.headers["cache-control"] == "no-store"
    assert api_res.headers["x-content-type-options"] == "nosniff"

    # HSTS is emitted when behind HTTPS reverse proxy
    https_res = await api_client.get(
        "/api/v1/insights/learn", headers={"x-forwarded-proto": "https"}
    )
    assert "max-age=31536000" in https_res.headers["strict-transport-security"]


@pytest.mark.asyncio
async def test_security_headers_emit_hsts_in_production(tmp_path: Path) -> None:
    app = _build_limited_app(tmp_path, app_env="production")
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        res = await client.get("/health")
        assert res.status_code == 200
        assert "max-age=31536000" in res.headers["strict-transport-security"]


# ── 4. PeriodLogUpdate Validation & PostgREST Error Mapping ──────────────────


@pytest.mark.asyncio
async def test_period_log_update_rejects_empty_patch_future_end_and_inverted_range(
    api_client: httpx.AsyncClient,
) -> None:
    headers = auth_headers("period-val-user", "pv@example.invalid")
    start = date.today() - timedelta(days=10)

    created = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers,
        json={"start_date": start.isoformat(), "flow_intensity": "moderate"},
    )
    assert created.status_code == 201
    period_id = created.json()["id"]

    # 1. Empty PATCH body rejected with 422
    empty_res = await api_client.patch(
        f"/api/v1/cycles/periods/{period_id}", headers=headers, json={}
    )
    assert empty_res.status_code == 422
    assert "at least one field" in json.dumps(empty_res.json()).lower()

    # 2. Future end_date rejected with 422
    future_end = date.today() + timedelta(days=3)
    future_res = await api_client.patch(
        f"/api/v1/cycles/periods/{period_id}",
        headers=headers,
        json={"end_date": future_end.isoformat()},
    )
    assert future_res.status_code == 422
    assert "future" in json.dumps(future_res.json()).lower()

    # 3. end_date before start_date rejected with 422
    before_start = start - timedelta(days=2)
    inverted_res = await api_client.patch(
        f"/api/v1/cycles/periods/{period_id}",
        headers=headers,
        json={"end_date": before_start.isoformat()},
    )
    assert inverted_res.status_code == 422
    assert "earlier than start date" in inverted_res.json()["detail"].lower()

    # 4. Valid end_date succeeds
    valid_end = start + timedelta(days=4)
    ok_res = await api_client.patch(
        f"/api/v1/cycles/periods/{period_id}",
        headers=headers,
        json={"end_date": valid_end.isoformat(), "notes": "Normal flow"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["end_date"] == valid_end.isoformat()

    # 5. Explicitly clearing end_date to null succeeds
    clear_res = await api_client.patch(
        f"/api/v1/cycles/periods/{period_id}",
        headers=headers,
        json={"end_date": None},
    )
    assert clear_res.status_code == 200
    assert clear_res.json()["end_date"] is None


@pytest.mark.asyncio
async def test_supabase_repository_validates_period_range_and_maps_postgrest_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path.endswith("/period_logs"):
            return httpx.Response(
                200,
                json=[{"id": "p-1", "start_date": "2026-12-05"}],
            )
        if request.method == "POST" and request.url.path.endswith("/period_logs"):
            return httpx.Response(
                409,
                json={"code": "23505", "message": "duplicate key value violates unique constraint"},
            )
        if request.method == "PATCH" and request.url.path.endswith("/profiles"):
            return httpx.Response(
                400,
                json={"code": "23514", "message": "check constraint violated"},
            )
        return httpx.Response(200, json=[])

    shared_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        repo = SupabasePostgRESTRepository(
            supabase_url="https://example.supabase.co",
            publishable_key="sb_publishable_test_key",
            http_client=shared_client,
        )
        user = AuthenticatedUser(user_id="u-err", email="e@example.invalid", access_token="jwt")

        # Pre-flight validation catches end_date < start_date -> 422
        with pytest.raises(Exception) as exc_info:
            await repo.update_period_log(user, "p-1", {"end_date": date(2026, 12, 1)})
        assert getattr(exc_info.value, "status_code", None) == 422

        # Duplicate unique constraint -> 409
        with pytest.raises(Exception) as dup_exc:
            await repo.upsert_period_log(
                user, {"start_date": date(2026, 12, 5), "flow_intensity": "moderate"}
            )
        assert getattr(dup_exc.value, "status_code", None) == 409

        # Check constraint violation -> 422 (no raw DB SQL leaked)
        with pytest.raises(Exception) as chk_exc:
            await repo.update_profile(user, {"default_cycle_length": 99})
        assert getattr(chk_exc.value, "status_code", None) == 422
        assert "allowed range" in getattr(chk_exc.value, "detail", "").lower()
    finally:
        await shared_client.aclose()


# ── 5. Profile Preferences Persistence ───────────────────────────────────────


@pytest.mark.asyncio
async def test_profile_preferences_persist_unit_system_and_disclaimers(
    api_client: httpx.AsyncClient,
) -> None:
    headers = auth_headers("pref-user", "pref@example.invalid")

    put_res = await api_client.put(
        "/api/v1/profile/preferences",
        headers=headers,
        json={
            "dietary_preference": "vegetarian",
            "unit_system": "imperial",
            "show_scientific_disclaimers": False,
            "cycle_reminders_enabled": False,
        },
    )
    assert put_res.status_code == 200
    prefs = put_res.json()["preferences"]
    assert prefs["dietary_preference"] == "vegetarian"
    assert prefs["unit_system"] == "imperial"
    assert prefs["show_scientific_disclaimers"] is False
    assert prefs["cycle_reminders_enabled"] is False

    get_res = await api_client.get("/api/v1/profile", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["preferences"] == prefs
