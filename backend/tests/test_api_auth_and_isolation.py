"""API authentication, user data isolation, and CRUD integration tests."""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest

from tests.conftest import auth_headers, make_test_token

USER_A = "11111111-1111-4111-8111-111111111111"
USER_B = "22222222-2222-4222-8222-222222222222"


@pytest.mark.asyncio
async def test_health_endpoint_does_not_leak_secrets(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["biopulse_model"] == "openai/gpt-oss-120b"
    assert body["biopulse_configured"] is False
    assert "groq_api_key" not in str(body).lower()


@pytest.mark.asyncio
async def test_auth_rejects_missing_invalid_expired_and_anon_tokens(
    api_client: httpx.AsyncClient,
) -> None:
    # Missing Authorization header
    assert (await api_client.get("/api/v1/profile")).status_code == 401

    # Malformed token
    assert (
        await api_client.get("/api/v1/profile", headers={"Authorization": "Bearer not.a.jwt"})
    ).status_code == 401

    # Expired token
    expired = make_test_token(USER_A, expired=True)
    assert (
        await api_client.get("/api/v1/profile", headers={"Authorization": f"Bearer {expired}"})
    ).status_code == 401

    # Wrong signature
    bad_sig = make_test_token(USER_A, secret="wrong-secret-key-at-least-32-bytes-long")
    assert (
        await api_client.get("/api/v1/profile", headers={"Authorization": f"Bearer {bad_sig}"})
    ).status_code == 401

    # Anonymous role rejected
    anon = make_test_token(USER_A, role="anon")
    assert (
        await api_client.get("/api/v1/profile", headers={"Authorization": f"Bearer {anon}"})
    ).status_code == 403


@pytest.mark.asyncio
async def test_profile_and_preferences_crud(api_client: httpx.AsyncClient) -> None:
    headers = auth_headers(USER_A, "priya@example.com")

    # Auto-provisions profile on first read
    r1 = await api_client.get("/api/v1/profile", headers=headers)
    assert r1.status_code == 200
    assert r1.json()["default_cycle_length"] == 28

    # Update profile including optional biometrics for BMR estimate
    r2 = await api_client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "full_name": "Priya Sharma",
            "default_cycle_length": 30,
            "default_period_length": 5,
            "age_years": 25,
            "height_cm": 164.0,
            "weight_kg": 57.0,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["full_name"] == "Priya Sharma"
    assert r2.json()["default_cycle_length"] == 30

    # Update preferences
    r3 = await api_client.put(
        "/api/v1/profile/preferences",
        headers=headers,
        json={"dietary_preference": "vegetarian", "cycle_reminders_enabled": True},
    )
    assert r3.status_code == 200
    assert r3.json()["preferences"]["dietary_preference"] == "vegetarian"
    assert r3.json()["preferences"]["cycle_reminders_enabled"] is True


@pytest.mark.asyncio
async def test_period_logging_calendar_and_strict_user_isolation(
    api_client: httpx.AsyncClient,
) -> None:
    headers_a = auth_headers(USER_A, "a@example.com")
    headers_b = auth_headers(USER_B, "b@example.com")

    today = date.today()
    start_1 = today - timedelta(days=38)
    end_1 = start_1 + timedelta(days=4)
    start_2 = today - timedelta(days=9)

    # Reject future period start date
    bad_future = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers_a,
        json={"start_date": (today + timedelta(days=3)).isoformat()},
    )
    assert bad_future.status_code == 422

    # Reject end_date < start_date
    bad_order = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers_a,
        json={
            "start_date": start_2.isoformat(),
            "end_date": (start_2 - timedelta(days=1)).isoformat(),
        },
    )
    assert bad_order.status_code == 422

    # User A logs two periods
    p1 = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers_a,
        json={
            "start_date": start_1.isoformat(),
            "end_date": end_1.isoformat(),
            "flow_intensity": "heavy",
            "notes": "First tracked cycle",
        },
    )
    assert p1.status_code == 201
    assert p1.json()["duration_days"] == 5
    period_1_id = p1.json()["id"]

    p2 = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers_a,
        json={"start_date": start_2.isoformat(), "flow_intensity": "moderate"},
    )
    assert p2.status_code == 201

    # User A cycle status reflects Day 10 & Follicular phase with 29-day observed cycle
    status_a = await api_client.get("/api/v1/cycles/status", headers=headers_a)
    assert status_a.status_code == 200
    s_body = status_a.json()
    assert s_body["has_period_data"] is True
    assert s_body["is_estimate"] is True
    assert s_body["cycle_day"] == 10
    assert s_body["effective_cycle_length"] == 29
    assert s_body["phase_key"] == "follicular"
    assert s_body["estimated_next_period"] > today.isoformat()

    # Calendar endpoint returns all days of current month
    cal_a = await api_client.get(
        f"/api/v1/cycles/calendar?year={today.year}&month={today.month}", headers=headers_a
    )
    assert cal_a.status_code == 200
    assert cal_a.json()["is_estimate"] is True
    assert len(cal_a.json()["days"]) >= 28

    # STRICT DATA ISOLATION: User B sees ZERO periods from User A
    list_b = await api_client.get("/api/v1/cycles/periods", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json() == []

    # User B cannot update or delete User A's period log
    patch_b = await api_client.patch(
        f"/api/v1/cycles/periods/{period_1_id}",
        headers=headers_b,
        json={"notes": "tampered"},
    )
    assert patch_b.status_code == 404

    del_b = await api_client.delete(f"/api/v1/cycles/periods/{period_1_id}", headers=headers_b)
    assert del_b.status_code == 404

    # User A still has both records intact
    list_a = await api_client.get("/api/v1/cycles/periods", headers=headers_a)
    assert len(list_a.json()) == 2


@pytest.mark.asyncio
async def test_symptom_logging_analytics_and_isolation(api_client: httpx.AsyncClient) -> None:
    headers_a = auth_headers(USER_A, "a@example.com")
    headers_b = auth_headers(USER_B, "b@example.com")

    today = date.today()
    # Log period first so symptom entries receive cycle-day & phase snapshots
    await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers_a,
        json={"start_date": (today - timedelta(days=2)).isoformat()},
    )

    # Day 1 symptom log (with symptoms)
    s1 = await api_client.post(
        "/api/v1/symptoms",
        headers=headers_a,
        json={
            "log_date": (today - timedelta(days=1)).isoformat(),
            "symptoms": ["Cramps", "Fatigue"],
            "mood": 4,
            "energy": 3,
            "notes": "Warm ginger tea helped",
        },
    )
    assert s1.status_code == 201
    assert s1.json()["phase_snapshot"] == "menstrual"
    assert s1.json()["cycle_day_snapshot"] == 2

    # Mood-only log (empty symptoms list now allowed!)
    s2 = await api_client.post(
        "/api/v1/symptoms",
        headers=headers_a,
        json={"log_date": today.isoformat(), "symptoms": [], "mood": 7, "energy": 6},
    )
    assert s2.status_code == 201
    assert s2.json()["symptoms"] == []

    # Analytics aggregates frequency & phase averages
    analytics = await api_client.get("/api/v1/symptoms/analytics", headers=headers_a)
    assert analytics.status_code == 200
    a_body = analytics.json()
    assert a_body["total_logs"] == 2
    assert len(a_body["top_symptoms"]) == 2
    assert a_body["by_phase"][0]["phase"] == "menstrual"
    assert a_body["by_phase"][0]["avg_mood"] == 5.5

    # Isolation: User B cannot see or delete User A's symptom logs
    assert (await api_client.get("/api/v1/symptoms", headers=headers_b)).json() == []
    assert (
        await api_client.delete(f"/api/v1/symptoms/{today.isoformat()}", headers=headers_b)
    ).status_code == 404


@pytest.mark.asyncio
async def test_insights_nutrition_and_learn_endpoints(api_client: httpx.AsyncClient) -> None:
    headers_a = auth_headers(USER_A, "a@example.com")
    today_resp = await api_client.get("/api/v1/insights/today", headers=headers_a)
    assert today_resp.status_code == 200
    body = today_resp.json()
    assert body["physiology"]["is_illustrative_indicator"] is True
    assert "educational" in body["educational_disclaimer"].lower()
    assert len(body["physiology"]["foods"]) == 5
    assert len(body["physiology"]["nutrients"]) == 4

    nutr = await api_client.get("/api/v1/insights/nutrition", headers=headers_a)
    assert nutr.status_code == 200
    assert len(nutr.json()) == 4

    learn = await api_client.get("/api/v1/insights/learn")
    assert learn.status_code == 200
    assert len(learn.json()) == 4


@pytest.mark.asyncio
async def test_local_auth_register_login_and_session_restore(
    api_client: httpx.AsyncClient,
) -> None:
    last_period = (date.today() - timedelta(days=6)).isoformat()

    # Register with initial period and cycle length
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meera Nair",
            "email": "meera@example.com",
            "password": "StrongPassword123!",
            "last_period_date": last_period,
            "cycle_length": 30,
            "period_length": 5,
        },
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["email"] == "meera@example.com"
    token = reg_body["access_token"]

    # Duplicate email rejected with 409
    dup = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meera Clone",
            "email": "MEERA@example.com",
            "password": "AnotherPassword123!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected with 401
    bad_login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "meera@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds and returns working JWT
    good_login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "meera@example.com", "password": "StrongPassword123!"},
    )
    assert good_login.status_code == 200
    login_token = good_login.json()["access_token"]

    # /auth/me validates session & initial cycle status reflects Day 7 (Follicular)
    me = await api_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login_token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Meera Nair"

    status_resp = await api_client.get(
        "/api/v1/cycles/status", headers={"Authorization": f"Bearer {token}"}
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["has_period_data"] is True
    assert status_resp.json()["cycle_day"] == 7
    assert status_resp.json()["effective_cycle_length"] == 30

