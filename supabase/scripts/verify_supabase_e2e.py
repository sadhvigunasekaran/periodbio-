"""Standalone live Supabase Auth Admin API + RLS Isolation E2E verifier.

Targets ONLY an explicitly designated non-production Supabase project whose
project ref matches `SUPABASE_DEV_PROJECT_REF`.
Uses ONLY RFC 2606 `@example.invalid` temporary accounts created via Supabase
Auth Admin API with `email_confirm=True` (zero external emails sent; zero
direct SQL inserts into `auth.users`).

Verifies:
1. `on_auth_user_created` signup trigger auto-provisions `profiles` and
   `user_preferences` for newly created users.
2. Real Supabase JWTs pass FastAPI JWKS verification and pooled `HTTPClientPool`
   lifespan executes cleanly.
3. Full authenticated CRUD across `profiles`, `period_logs`, `symptom_logs`,
   `ai_conversations`, and `ai_messages` (scoped strictly to the 2 temp UUIDs).
4. Strict cross-user RLS isolation directly on PostgREST:
   - Cross-user SELECT denial across all 6 tables.
   - Cross-user PATCH and DELETE denial on `period_logs`, `symptom_logs`,
     and `profiles` (plus verification that User A's rows remain unchanged).
   - Cross-user PATCH denial on `user_preferences` (no DELETE attempted, since
     `user_preferences` intentionally has SELECT/INSERT/UPDATE policies only).
   - Cross-user INSERT and UPDATE denial on `ai_messages` targeting another
     user's conversation.
   - Direct self-DELETE denial on `profiles`.
5. Independent per-user deletion in `finally:` via Auth Admin API (a failure on
   one user never skips the other) plus 0-leftover verification across all 6
   tables via PostgreSQL `ON DELETE CASCADE`.

Usage (PowerShell — Process-level temporary env vars ONLY; never persisted):
    $env:SUPABASE_DEV_PROJECT_REF = "<your-dev-project-ref>"
    $env:SUPABASE_SERVICE_ROLE_KEY = "<legacy-service-role-jwt>"
    Set-Location "periodbio\\backend"
    .\\.venv\\Scripts\\python.exe ..\\supabase\\scripts\\verify_supabase_e2e.py
    Remove-Item Env:SUPABASE_SERVICE_ROLE_KEY, Env:SUPABASE_DEV_PROJECT_REF
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402

ALL_SIX_TABLES: tuple[tuple[str, str], ...] = (
    ("profiles", "id"),
    ("user_preferences", "user_id"),
    ("period_logs", "user_id"),
    ("symptom_logs", "user_id"),
    ("ai_conversations", "user_id"),
    ("ai_messages", "user_id"),
)


def _assert_rls_blocked_write(resp: httpx.Response, label: str) -> None:
    """PostgreSQL RLS blocks unauthorized PATCH/DELETE by either returning 401/403
    or matching 0 visible rows (HTTP 204 or HTTP 200 with `[]` under return=representation).
    """
    assert resp.status_code in (200, 204, 401, 403), (
        f"Unexpected HTTP {resp.status_code} on blocked {label}"
    )
    if resp.status_code == 200:
        assert resp.json() == [], f"RLS violation: {label} unexpectedly returned/affected rows!"


async def run_verification() -> None:
    settings = get_settings()
    expected_project_ref = os.environ.get("SUPABASE_DEV_PROJECT_REF", "").strip()
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be loaded from periodbio/backend/.env "
            "(run this script with working directory set to periodbio/backend)."
        )
    if not expected_project_ref:
        raise RuntimeError(
            "Safety abort: set SUPABASE_DEV_PROJECT_REF to your dedicated non-production "
            "Supabase project ref before running live verification."
        )
    if expected_project_ref not in settings.supabase_url:
        raise RuntimeError(
            f"Safety abort: SUPABASE_URL does not match SUPABASE_DEV_PROJECT_REF ('{expected_project_ref}')."
        )
    if not service_key:
        raise RuntimeError(
            "Set a Process-level SUPABASE_SERVICE_ROLE_KEY env var temporarily before running."
        )

    base_url = settings.supabase_url.rstrip("/")
    pub_key = settings.supabase_publishable_key
    admin_headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
    }
    pub_headers = {"apikey": pub_key, "Content-Type": "application/json"}

    run_tag = uuid.uuid4().hex[:8]
    email_a = f"pb_test_a_{run_tag}@example.invalid"
    email_b = f"pb_test_b_{run_tag}@example.invalid"
    password = f"Stage3Verify!{run_tag}"
    created_ids: list[str] = []

    async with httpx.AsyncClient(timeout=30.0) as http:
        try:
            # 1. Create 2 temporary confirmed users via Auth Admin API (zero emails sent)
            for email, name in ((email_a, "Stage3 Alice"), (email_b, "Stage3 Bella")):
                r = await http.post(
                    f"{base_url}/auth/v1/admin/users",
                    headers=admin_headers,
                    json={
                        "email": email,
                        "password": password,
                        "email_confirm": True,
                        "user_metadata": {"full_name": name},
                    },
                )
                r.raise_for_status()
                created_ids.append(r.json()["id"])
            uid_a, uid_b = created_ids
            print("[PASS] Created 2 temporary @example.invalid users via Auth Admin API (0 emails sent)")

            # 2. Sign in both users via password grant to obtain real Supabase JWTs
            tokens: list[str] = []
            for email in (email_a, email_b):
                r = await http.post(
                    f"{base_url}/auth/v1/token?grant_type=password",
                    headers=pub_headers,
                    json={"email": email, "password": password},
                )
                r.raise_for_status()
                tokens.append(r.json()["access_token"])
            tok_a, tok_b = tokens
            h_a = {"Authorization": f"Bearer {tok_a}"}
            h_b = {"Authorization": f"Bearer {tok_b}"}
            rest_a = {**pub_headers, **h_a}
            rest_b = {**pub_headers, **h_b}
            rest_a_rep = {**rest_a, "Prefer": "return=representation"}
            rest_b_rep = {**rest_b, "Prefer": "return=representation"}
            print("[PASS] Signed in both temporary users via Supabase Auth (real JWTs issued)")

            # 3. Verify signup trigger auto-created profiles & user_preferences for both users
            for uid, expected_name, hdrs in (
                (uid_a, "Stage3 Alice", rest_a),
                (uid_b, "Stage3 Bella", rest_b),
            ):
                p = await http.get(f"{base_url}/rest/v1/profiles?id=eq.{uid}", headers=hdrs)
                pref = await http.get(f"{base_url}/rest/v1/user_preferences?user_id=eq.{uid}", headers=hdrs)
                assert p.status_code == 200 and len(p.json()) == 1 and p.json()[0]["full_name"] == expected_name
                assert pref.status_code == 200 and len(pref.json()) == 1
            print("[PASS] Signup trigger auto-provisioned public.profiles & public.user_preferences for both users")

            # 4. Verify FastAPI JWKS validation + pooled HTTPClientPool + full CRUD against live Supabase
            app = create_app(settings)
            async with (
                app.router.lifespan_context(app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=45.0
                ) as api,
            ):
                # Profile CRUD + biometrics null-clear
                r_prof = await api.put(
                    "/api/v1/profile",
                    headers=h_a,
                    json={
                        "full_name": "Alice Updated",
                        "default_cycle_length": 30,
                        "age_years": 26,
                        "height_cm": 164,
                        "weight_kg": 58,
                    },
                )
                assert r_prof.status_code == 200 and r_prof.json()["age_years"] == 26
                r_clear = await api.put(
                    "/api/v1/profile",
                    headers=h_a,
                    json={"age_years": None, "height_cm": None, "weight_kg": None},
                )
                assert r_clear.status_code == 200 and r_clear.json()["age_years"] is None

                # Period CRUD + null-clear end_date/notes
                start = (date.today() - timedelta(days=5)).isoformat()
                end = (date.today() - timedelta(days=1)).isoformat()
                r_per = await api.post(
                    "/api/v1/cycles/periods",
                    headers=h_a,
                    json={"start_date": start, "end_date": end, "flow_intensity": "heavy", "notes": "Test"},
                )
                assert r_per.status_code == 201
                pid = r_per.json()["id"]
                r_patch = await api.patch(
                    f"/api/v1/cycles/periods/{pid}",
                    headers=h_a,
                    json={"end_date": None, "flow_intensity": "light", "notes": None},
                )
                assert r_patch.status_code == 200 and r_patch.json()["end_date"] is None

                # Symptom CRUD
                today_iso = date.today().isoformat()
                r_sym = await api.post(
                    "/api/v1/symptoms",
                    headers=h_a,
                    json={"log_date": today_iso, "symptoms": ["Cramps"], "mood": 5, "energy": 4},
                )
                assert r_sym.status_code == 201
                sym_id = r_sym.json()["id"]

                # Conversation + message creation for RLS tests (0 Groq API calls)
                conv_a = (
                    await http.post(
                        f"{base_url}/rest/v1/ai_conversations",
                        headers=rest_a_rep,
                        json={"user_id": uid_a, "title": "Alice Private Chat"},
                    )
                ).json()[0]
                conv_b = (
                    await http.post(
                        f"{base_url}/rest/v1/ai_conversations",
                        headers=rest_b_rep,
                        json={"user_id": uid_b, "title": "Bella Private Chat"},
                    )
                ).json()[0]
                msg_b = (
                    await http.post(
                        f"{base_url}/rest/v1/ai_messages",
                        headers=rest_b_rep,
                        json={
                            "conversation_id": conv_b["id"],
                            "user_id": uid_b,
                            "role": "user",
                            "content": "Bella msg",
                        },
                    )
                ).json()[0]
                print("[PASS] FastAPI JWKS verification, HTTPClientPool & authenticated CRUD succeeded")

                # 5A. Cross-user SELECT denial across all 6 tables (User B cannot read User A)
                for tbl, col in ALL_SIX_TABLES:
                    leak = await http.get(f"{base_url}/rest/v1/{tbl}?{col}=eq.{uid_a}", headers=rest_b)
                    assert leak.status_code == 200 and leak.json() == [], f"RLS SELECT leak on {tbl}!"
                print("[PASS] Cross-user SELECT isolation verified across all 6 tables")

                # 5B. Cross-user PATCH & DELETE denial on period_logs (User B -> User A's pid)
                bad_per_patch = await http.patch(
                    f"{base_url}/rest/v1/period_logs?id=eq.{pid}",
                    headers=rest_b_rep,
                    json={"flow_intensity": "spotting", "notes": "cross-user-tamper"},
                )
                _assert_rls_blocked_write(bad_per_patch, "cross-user period_logs PATCH")
                bad_per_del = await http.delete(
                    f"{base_url}/rest/v1/period_logs?id=eq.{pid}",
                    headers=rest_b_rep,
                )
                _assert_rls_blocked_write(bad_per_del, "cross-user period_logs DELETE")
                per_check = await http.get(f"{base_url}/rest/v1/period_logs?id=eq.{pid}", headers=rest_a)
                assert (
                    per_check.status_code == 200
                    and len(per_check.json()) == 1
                    and per_check.json()[0]["flow_intensity"] == "light"
                    and per_check.json()[0]["notes"] is None
                ), "User A period_logs row was modified or deleted by User B!"
                print("[PASS] Cross-user period_logs PATCH & DELETE denial verified (row intact)")

                # 5C. Cross-user PATCH & DELETE denial on symptom_logs (User B -> User A's sym_id)
                bad_sym_patch = await http.patch(
                    f"{base_url}/rest/v1/symptom_logs?id=eq.{sym_id}",
                    headers=rest_b_rep,
                    json={"mood": 1, "notes": "cross-user-tamper"},
                )
                _assert_rls_blocked_write(bad_sym_patch, "cross-user symptom_logs PATCH")
                bad_sym_del = await http.delete(
                    f"{base_url}/rest/v1/symptom_logs?id=eq.{sym_id}",
                    headers=rest_b_rep,
                )
                _assert_rls_blocked_write(bad_sym_del, "cross-user symptom_logs DELETE")
                sym_check = await http.get(f"{base_url}/rest/v1/symptom_logs?id=eq.{sym_id}", headers=rest_a)
                assert (
                    sym_check.status_code == 200
                    and len(sym_check.json()) == 1
                    and sym_check.json()[0]["mood"] == 5
                    and sym_check.json()[0]["notes"] is None
                ), "User A symptom_logs row was modified or deleted by User B!"
                print("[PASS] Cross-user symptom_logs PATCH & DELETE denial verified (row intact)")

                # 5D. Cross-user PATCH & DELETE + self-DELETE denial on profiles
                bad_prof_patch = await http.patch(
                    f"{base_url}/rest/v1/profiles?id=eq.{uid_a}",
                    headers=rest_b_rep,
                    json={"full_name": "Tampered By Bella"},
                )
                _assert_rls_blocked_write(bad_prof_patch, "cross-user profiles PATCH")
                bad_prof_cross_del = await http.delete(
                    f"{base_url}/rest/v1/profiles?id=eq.{uid_a}",
                    headers=rest_b_rep,
                )
                _assert_rls_blocked_write(bad_prof_cross_del, "cross-user profiles DELETE")
                bad_prof_self_del = await http.delete(
                    f"{base_url}/rest/v1/profiles?id=eq.{uid_a}",
                    headers=rest_a_rep,
                )
                _assert_rls_blocked_write(bad_prof_self_del, "self profiles DELETE")
                prof_check = await http.get(f"{base_url}/rest/v1/profiles?id=eq.{uid_a}", headers=rest_a)
                assert (
                    prof_check.status_code == 200
                    and len(prof_check.json()) == 1
                    and prof_check.json()[0]["full_name"] == "Alice Updated"
                ), "User A profile was modified or deleted unexpectedly!"
                print("[PASS] Cross-user profiles PATCH/DELETE & self-DELETE denial verified (row intact)")

                # 5E. Cross-user PATCH denial on user_preferences (no DELETE policy exists on this table)
                bad_pref_patch = await http.patch(
                    f"{base_url}/rest/v1/user_preferences?user_id=eq.{uid_a}",
                    headers=rest_b_rep,
                    json={
                        "dietary_preference": "vegan",
                        "unit_system": "imperial",
                        "show_scientific_disclaimers": False,
                    },
                )
                _assert_rls_blocked_write(bad_pref_patch, "cross-user user_preferences PATCH")
                pref_check = await http.get(
                    f"{base_url}/rest/v1/user_preferences?user_id=eq.{uid_a}",
                    headers=rest_a,
                )
                assert (
                    pref_check.status_code == 200
                    and len(pref_check.json()) == 1
                    and pref_check.json()[0]["dietary_preference"] == "indian_balanced"
                    and pref_check.json()[0]["unit_system"] == "metric"
                    and pref_check.json()[0]["show_scientific_disclaimers"] is True
                    and pref_check.json()[0]["cycle_reminders_enabled"] is False
                ), "User A user_preferences row was modified by User B!"
                print("[PASS] Cross-user user_preferences PATCH denial verified (row intact)")

                # 5F. Cross-conversation ai_messages INSERT & UPDATE denial
                bad_ins = await http.post(
                    f"{base_url}/rest/v1/ai_messages",
                    headers=rest_b,
                    json={
                        "conversation_id": conv_a["id"],
                        "user_id": uid_b,
                        "role": "user",
                        "content": "hijack",
                    },
                )
                assert bad_ins.status_code in (401, 403), (
                    f"Expected 401/403 on cross-conv ai_messages INSERT, got {bad_ins.status_code}"
                )
                bad_upd = await http.patch(
                    f"{base_url}/rest/v1/ai_messages?id=eq.{msg_b['id']}",
                    headers=rest_b,
                    json={"conversation_id": conv_a["id"]},
                )
                assert bad_upd.status_code in (401, 403), (
                    f"Expected 401/403 on cross-conv ai_messages UPDATE, got {bad_upd.status_code}"
                )
                print("[PASS] Cross-conversation ai_messages INSERT & UPDATE denial verified")

                # 5G. Authorized owner deletes via FastAPI endpoints
                assert (await api.delete(f"/api/v1/cycles/periods/{pid}", headers=h_a)).status_code == 204
                assert (await api.delete(f"/api/v1/symptoms/{today_iso}", headers=h_a)).status_code == 204
                print("[PASS] Authorized owner period & symptom deletion verified")
        finally:
            # 6. Independent per-user deletion + 6-table cascade verification
            cleanup_errors: list[str] = []
            for uid in created_ids:
                try:
                    d = await http.delete(
                        f"{base_url}/auth/v1/admin/users/{uid}", headers=admin_headers
                    )
                    if d.status_code in (200, 204):
                        print(f"[CLEANUP] Deleted temporary auth user {uid}: HTTP {d.status_code}")
                    else:
                        msg = f"Failed to delete temporary auth user {uid}: HTTP {d.status_code}"
                        print(f"[CLEANUP-ERROR] {msg}")
                        cleanup_errors.append(msg)
                except Exception as exc:
                    msg = f"Exception deleting temporary auth user {uid}: {exc}"
                    print(f"[CLEANUP-ERROR] {msg}")
                    cleanup_errors.append(msg)

            if created_ids:
                id_filter = ",".join(created_ids)
                for tbl, col in ALL_SIX_TABLES:
                    try:
                        rem = await http.get(
                            f"{base_url}/rest/v1/{tbl}?{col}=in.({id_filter})",
                            headers=admin_headers,
                        )
                        if rem.status_code != 200:
                            msg = f"Cascade check query failed on {tbl}: HTTP {rem.status_code}"
                            print(f"[CLEANUP-ERROR] {msg}")
                            cleanup_errors.append(msg)
                        elif rem.json() != []:
                            msg = f"Leftover rows found in {tbl} for temp UUIDs: {len(rem.json())}"
                            print(f"[CLEANUP-ERROR] {msg}")
                            cleanup_errors.append(msg)
                    except Exception as exc:
                        msg = f"Exception checking leftover rows in {tbl}: {exc}"
                        print(f"[CLEANUP-ERROR] {msg}")
                        cleanup_errors.append(msg)

            if cleanup_errors:
                raise RuntimeError("Cleanup verification reported errors:\n- " + "\n- ".join(cleanup_errors))
            if created_ids:
                print("[PASS] Verified 0 leftover rows across all 6 tables via ON DELETE CASCADE")


if __name__ == "__main__":
    asyncio.run(run_verification())
