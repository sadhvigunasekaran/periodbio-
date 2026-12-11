"""Stage 1 comprehensive end-to-end backend workflow & edge-case tests."""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest

from app.domain.physiology_data import BASE_REFERENCE_KCAL


@pytest.mark.asyncio
async def test_e2e_onboarding_cycle_history_edit_clear_and_delete(
    api_client: httpx.AsyncClient,
) -> None:
    today = date.today()
    p1_start = today - timedelta(days=75)
    p2_start = today - timedelta(days=46)  # 29d cycle
    p3_start = today - timedelta(days=10)  # 36d cycle -> variability 7d

    # 1. Onboarding registration with initial period
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Kavya Menon",
            "email": "kavya@example.com",
            "password": "KavyaPassword123!",
            "last_period_date": p1_start.isoformat(),
            "cycle_length": 28,
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # 2. Log 2nd and 3rd periods with end_date and notes
    r2 = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers,
        json={
            "start_date": p2_start.isoformat(),
            "end_date": (p2_start + timedelta(days=4)).isoformat(),
            "flow_intensity": "heavy",
            "notes": "Heavy day 2",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["duration_days"] == 5

    r3 = await api_client.post(
        "/api/v1/cycles/periods",
        headers=headers,
        json={
            "start_date": p3_start.isoformat(),
            "end_date": (p3_start + timedelta(days=3)).isoformat(),
            "flow_intensity": "moderate",
            "notes": "Normal cycle",
        },
    )
    assert r3.status_code == 201
    p3_id = r3.json()["id"]

    # 3. Verify observed cycle average & forward status
    status_resp = await api_client.get("/api/v1/cycles/status", headers=headers)
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert st["cycle_day"] == 11
    assert st["history"]["observed_cycle_lengths"] == [29, 36]
    assert st["history"]["average_cycle_length"] == 32.5
    assert st["history"]["variability_days"] == 7
    assert st["estimated_next_period"] > today.isoformat()

    # 4. Edit period log: clear end_date and notes back to null
    patch_clear = await api_client.patch(
        f"/api/v1/cycles/periods/{p3_id}",
        headers=headers,
        json={"end_date": None, "flow_intensity": "light", "notes": None},
    )
    assert patch_clear.status_code == 200
    assert patch_clear.json()["end_date"] is None
    assert patch_clear.json()["duration_days"] is None
    assert patch_clear.json()["notes"] is None
    assert patch_clear.json()["flow_intensity"] == "light"

    # 5. Delete 3rd period and verify cycle status recalculates cleanly
    del_resp = await api_client.delete(f"/api/v1/cycles/periods/{p3_id}", headers=headers)
    assert del_resp.status_code == 204
    periods_after = (await api_client.get("/api/v1/cycles/periods", headers=headers)).json()
    assert len(periods_after) == 2


@pytest.mark.asyncio
async def test_e2e_profile_biometrics_bmr_toggle_and_clear(
    api_client: httpx.AsyncClient,
) -> None:
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Riya Sen",
            "email": "riya@example.com",
            "password": "RiyaPassword123!",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Baseline uses 1,700 kcal reference
    ins1 = (await api_client.get("/api/v1/insights/today", headers=headers)).json()
    assert ins1["physiology"]["base_bmr_kcal"] == BASE_REFERENCE_KCAL

    # Add optional biometrics -> switches to Mifflin-St Jeor estimate
    upd = await api_client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "full_name": "Riya Sen",
            "default_cycle_length": 30,
            "default_period_length": 5,
            "age_years": 26,
            "height_cm": 165.0,
            "weight_kg": 60.0,
        },
    )
    assert upd.status_code == 200
    ins2 = (await api_client.get("/api/v1/insights/today", headers=headers)).json()
    expected_msj = round(10 * 60.0 + 6.25 * 165.0 - 5 * 26 - 161)
    assert ins2["physiology"]["base_bmr_kcal"] == expected_msj
    assert "mifflin" in ins2["physiology"]["bmr_source_label"].lower()

    # Clear optional biometrics back to null -> reverts to 1,700 kcal reference
    cleared = await api_client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "full_name": "Riya Sen",
            "default_cycle_length": 30,
            "default_period_length": 5,
            "age_years": None,
            "height_cm": None,
            "weight_kg": None,
        },
    )
    assert cleared.status_code == 200
    assert cleared.json()["age_years"] is None
    assert cleared.json()["height_cm"] is None
    assert cleared.json()["weight_kg"] is None

    ins3 = (await api_client.get("/api/v1/insights/today", headers=headers)).json()
    assert ins3["physiology"]["base_bmr_kcal"] == BASE_REFERENCE_KCAL

    # Display name update persists across subsequent login
    rename = await api_client.put(
        "/api/v1/profile",
        headers=headers,
        json={"full_name": "Riya Sen Updated"},
    )
    assert rename.status_code == 200
    relogin = await api_client.post(
        "/api/v1/auth/login",
        json={"email": "riya@example.com", "password": "RiyaPassword123!"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["full_name"] == "Riya Sen Updated"


@pytest.mark.asyncio
async def test_e2e_calendar_edge_months_and_empty_state(
    api_client: httpx.AsyncClient,
) -> None:
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Tara Rao",
            "email": "tara@example.com",
            "password": "TaraPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Empty state (no periods logged yet) returns valid calendar days with null cycle_day
    cal_empty = await api_client.get("/api/v1/cycles/calendar?year=2028&month=2", headers=headers)
    assert cal_empty.status_code == 200
    assert len(cal_empty.json()["days"]) == 29  # Leap year Feb 2028
    assert all(d["cycle_day"] is None for d in cal_empty.json()["days"])

    # Non-leap Feb 2026 has 28 days
    cal_2026 = await api_client.get("/api/v1/cycles/calendar?year=2026&month=2", headers=headers)
    assert cal_2026.status_code == 200
    assert len(cal_2026.json()["days"]) == 28


@pytest.mark.asyncio
async def test_e2e_symptoms_multi_phase_analytics_upsert_and_delete(
    api_client: httpx.AsyncClient,
) -> None:
    today = date.today()
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Neha Joshi",
            "email": "neha@example.com",
            "password": "NehaPassword123!",
            "last_period_date": (today - timedelta(days=20)).isoformat(),
            "cycle_length": 28,
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Menstrual day 2
    s_men = await api_client.post(
        "/api/v1/symptoms",
        headers=headers,
        json={
            "log_date": (today - timedelta(days=19)).isoformat(),
            "symptoms": ["Cramps", "Fatigue"],
            "mood": 4,
            "energy": 3,
        },
    )
    assert s_men.status_code == 201
    assert s_men.json()["phase_snapshot"] == "menstrual"

    # Follicular day 10
    s_fol = await api_client.post(
        "/api/v1/symptoms",
        headers=headers,
        json={
            "log_date": (today - timedelta(days=11)).isoformat(),
            "symptoms": [],
            "mood": 8,
            "energy": 9,
        },
    )
    assert s_fol.status_code == 201
    assert s_fol.json()["phase_snapshot"] == "follicular"

    # Luteal day 21 (today) + overwrite via upsert
    await api_client.post(
        "/api/v1/symptoms",
        headers=headers,
        json={"log_date": today.isoformat(), "symptoms": ["Bloating"], "mood": 5, "energy": 5},
    )
    s_lut = await api_client.post(
        "/api/v1/symptoms",
        headers=headers,
        json={
            "log_date": today.isoformat(),
            "symptoms": ["Bloating", "Fatigue"],
            "mood": 6,
            "energy": 5,
            "notes": "Updated evening entry",
        },
    )
    assert s_lut.status_code == 201
    assert s_lut.json()["phase_snapshot"] == "luteal"
    assert s_lut.json()["notes"] == "Updated evening entry"

    # Verify analytics across all 3 phases
    ana = (await api_client.get("/api/v1/symptoms/analytics", headers=headers)).json()
    assert ana["total_logs"] == 3
    phases_seen = {p["phase"] for p in ana["by_phase"]}
    assert phases_seen == {"menstrual", "follicular", "luteal"}
    top_map = {item["symptom"]: item["count"] for item in ana["top_symptoms"]}
    assert top_map["Fatigue"] == 2

    # Delete today's entry and verify analytics updates
    del_r = await api_client.delete(f"/api/v1/symptoms/{today.isoformat()}", headers=headers)
    assert del_r.status_code == 204
    ana2 = (await api_client.get("/api/v1/symptoms/analytics", headers=headers)).json()
    assert ana2["total_logs"] == 2


@pytest.mark.asyncio
async def test_e2e_validation_boundaries_and_error_responses(
    api_client: httpx.AsyncClient,
) -> None:
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Boundary Tester",
            "email": "bounds@example.com",
            "password": "BoundsPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    today = date.today()

    # Cycle length out of 21..45 range
    assert (
        await api_client.put("/api/v1/profile", headers=headers, json={"default_cycle_length": 18})
    ).status_code == 422
    assert (
        await api_client.put("/api/v1/profile", headers=headers, json={"default_cycle_length": 50})
    ).status_code == 422

    # Future symptom log date rejected
    assert (
        await api_client.post(
            "/api/v1/symptoms",
            headers=headers,
            json={"log_date": (today + timedelta(days=1)).isoformat(), "mood": 5, "energy": 5},
        )
    ).status_code == 422

    # Mood out of 1..10 range rejected
    assert (
        await api_client.post(
            "/api/v1/symptoms",
            headers=headers,
            json={"log_date": today.isoformat(), "mood": 11, "energy": 5},
        )
    ).status_code == 422

    # Invalid dietary preference rejected
    assert (
        await api_client.put(
            "/api/v1/profile/preferences",
            headers=headers,
            json={"dietary_preference": "keto_invalid"},
        )
    ).status_code == 422

    # Nonexistent resources return 404
    assert (await api_client.delete("/api/v1/cycles/periods/nonexistent-id", headers=headers)).status_code == 404
    assert (await api_client.delete("/api/v1/symptoms/2020-01-01", headers=headers)).status_code == 404
    assert (await api_client.get("/api/v1/biopulse/conversations/nonexistent-id", headers=headers)).status_code == 404
