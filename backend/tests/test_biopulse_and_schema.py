"""Tests for BioPulse AI error handling, multi-turn history, SQL RLS audit, and SQLite migrator."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.main import create_app
from app.routers.biopulse import get_ai_service
from app.services.biopulse import BioPulseService
from tests.conftest import auth_headers

USER_A = "11111111-1111-4111-8111-111111111111"
USER_B = "22222222-2222-4222-8222-222222222222"


# ── 1. BIOPULSE AI ERROR HANDLING & MULTI-TURN CONTEXT ────────────────────────


@pytest.mark.asyncio
async def test_biopulse_missing_key_falls_back_gracefully(api_client: httpx.AsyncClient) -> None:
    headers = auth_headers(USER_A)
    resp = await api_client.post("/api/v1/biopulse/daily-insight", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is False
    assert body["fallback_used"] is True
    assert body["error_code"] == "API_KEY_NOT_CONFIGURED"
    assert body["model_used"] == "openai/gpt-oss-120b"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_error_code"),
    [
        (429, "UPSTREAM_RATE_LIMITED"),
        (401, "UPSTREAM_AUTH_ERROR"),
        (500, "UPSTREAM_HTTP_500"),
    ],
)
async def test_biopulse_handles_upstream_http_errors(
    test_settings: Settings, status_code: int, expected_error_code: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=status_code, json={"error": "upstream"})

    cfg = test_settings.model_copy(update={"groq_api_key": "gsk_test_fake_key_12345"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_http:
        service = BioPulseService(settings=cfg, http_client=mock_http)
        result = await service.complete([{"role": "user", "content": "Hello"}])

    assert result.ok is False
    assert result.fallback_used is True
    assert result.error_code == expected_error_code
    assert "gsk_test_fake_key" not in result.reply


@pytest.mark.asyncio
async def test_biopulse_handles_timeout_and_malformed_json(test_settings: Settings) -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    cfg = test_settings.model_copy(update={"groq_api_key": "gsk_test_fake_key_12345"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as mock_http:
        res_timeout = await BioPulseService(cfg, mock_http).complete([{"role": "user", "content": "Hi"}])
    assert res_timeout.ok is False
    assert res_timeout.error_code == "UPSTREAM_TIMEOUT"

    def malformed_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, json={"unexpected": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(malformed_handler)) as mock_http:
        res_bad = await BioPulseService(cfg, mock_http).complete([{"role": "user", "content": "Hi"}])
    assert res_bad.ok is False
    assert res_bad.error_code == "UPSTREAM_CONNECTION_ERROR"


@pytest.mark.asyncio
async def test_biopulse_recovers_from_finish_reason_length_partial_and_empty(
    test_settings: Settings,
) -> None:
    cfg = test_settings.model_copy(update={"groq_api_key": "gsk_test_fake_key_12345"})

    # Case 1: partial content cut off mid-sentence -> auto-continues and stitches cleanly
    partial_calls: list[dict[str, Any]] = []

    def partial_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        partial_calls.append(body)
        if len(partial_calls) == 1:
            return httpx.Response(
                status_code=200,
                json={
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": "A gentle 10"},
                        }
                    ]
                },
            )
        return httpx.Response(
            status_code=200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": "-minute walk and warm ginger tea can help ease cramps."},
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(partial_handler)) as mock_http:
        res = await BioPulseService(cfg, mock_http).complete(
            [{"role": "user", "content": "Daily insight"}], max_completion_tokens=1536
        )
    assert res.ok is True
    assert res.finish_reason == "stop"
    assert len(partial_calls) == 2
    assert res.reply.startswith("A gentle 10")
    assert res.reply.endswith("ease cramps.")

    # Case 2: reasoning exhausted budget leaving empty content -> retries with larger limit
    empty_calls: list[dict[str, Any]] = []

    def empty_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        empty_calls.append(body)
        if len(empty_calls) == 1:
            return httpx.Response(
                status_code=200,
                json={
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": "", "reasoning": "internal thought..."},
                        }
                    ]
                },
            )
        return httpx.Response(
            status_code=200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": "Complete response after retry."},
                    }
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(empty_handler)) as mock_http:
        res2 = await BioPulseService(cfg, mock_http).complete(
            [{"role": "user", "content": "Daily insight"}], max_completion_tokens=1024
        )
    assert res2.ok is True
    assert res2.finish_reason == "stop"
    assert len(empty_calls) == 2
    assert empty_calls[1]["max_completion_tokens"] > empty_calls[0]["max_completion_tokens"]
    assert res2.reply == "Complete response after retry."


@pytest.mark.asyncio
async def test_biopulse_chat_persists_multi_turn_history_and_isolates_users(
    test_settings: Settings, test_repo: Any
) -> None:
    captured_payloads: list[dict[str, Any]] = []

    def ok_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_payloads.append(body)
        return httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "Stay hydrated and pair **ragi** with protein."}}]},
        )

    cfg = test_settings.model_copy(update={"groq_api_key": "gsk_test_valid_mock_key"})
    app = create_app(cfg)

    from app.auth import JWTVerifier, get_jwt_verifier
    from app.config import get_settings
    from app.db.repository import get_repository

    async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as mock_groq:
        ai_svc = BioPulseService(settings=cfg, http_client=mock_groq)
        app.dependency_overrides[get_settings] = lambda: cfg
        app.dependency_overrides[get_jwt_verifier] = lambda: JWTVerifier(cfg)
        app.dependency_overrides[get_repository] = lambda: test_repo
        app.dependency_overrides[get_ai_service] = lambda: ai_svc

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            h_a = auth_headers(USER_A, "a@example.com")
            h_b = auth_headers(USER_B, "b@example.com")

            # Turn 1 creates a new conversation
            r1 = await client.post(
                "/api/v1/biopulse/chat",
                headers=h_a,
                json={"message": "What Indian foods help with luteal cravings?"},
            )
            assert r1.status_code == 200
            assert r1.json()["ok"] is True
            conv_id = r1.json()["conversation_id"]
            assert conv_id is not None
            assert captured_payloads[0]["model"] == "openai/gpt-oss-120b"
            assert "max_completion_tokens" in captured_payloads[0]
            assert "max_tokens" not in captured_payloads[0]
            assert captured_payloads[0]["max_completion_tokens"] >= 2048
            assert captured_payloads[0]["reasoning_effort"] == "low"
            assert captured_payloads[0]["messages"][0]["role"] == "system"

            # Turn 2 passes prior conversation history to Groq!
            r2 = await client.post(
                "/api/v1/biopulse/chat",
                headers=h_a,
                json={"message": "Can I have dark chocolate too?", "conversation_id": conv_id},
            )
            assert r2.status_code == 200
            sent_roles = [m["role"] for m in captured_payloads[1]["messages"]]
            assert sent_roles == ["system", "user", "assistant", "user"]

            # Conversation history has all 4 messages
            detail = await client.get(f"/api/v1/biopulse/conversations/{conv_id}", headers=h_a)
            assert detail.status_code == 200
            assert len(detail.json()["messages"]) == 4

            # Isolation: User B cannot read, append to, or delete User A's conversation
            assert (await client.get(f"/api/v1/biopulse/conversations/{conv_id}", headers=h_b)).status_code == 404
            assert (
                await client.post(
                    "/api/v1/biopulse/chat",
                    headers=h_b,
                    json={"message": "snooping", "conversation_id": conv_id},
                )
            ).status_code == 404
            assert (await client.delete(f"/api/v1/biopulse/conversations/{conv_id}", headers=h_b)).status_code == 404


# ── 2. SUPABASE SQL SCHEMA & RLS STATIC AUDIT ────────────────────────────────


def test_supabase_migration_enforces_rls_and_security_best_practices() -> None:
    root = Path(__file__).resolve().parents[2] / "supabase"
    sql_path = root / "migrations" / "001_initial_schema.sql"
    schema_path = root / "schema.sql"
    raw_text = sql_path.read_text(encoding="utf-8")
    assert schema_path.read_text(encoding="utf-8") == raw_text

    raw_lines = raw_text.splitlines()
    # Strip SQL line comments so assertions inspect executable DDL/DML only.
    sql = "\n".join(line for line in raw_lines if not line.lstrip().startswith("--")).lower()

    # Purely additive migration: zero DROP or TRUNCATE statements
    assert "drop " not in sql
    assert "truncate " not in sql
    # Balanced parentheses & dollar-quoted blocks
    assert sql.count("(") == sql.count(")")
    assert sql.count("$$") % 2 == 0

    no_client_delete_tables = {"profiles", "user_preferences"}
    all_tables = [
        "profiles",
        "user_preferences",
        "period_logs",
        "symptom_logs",
        "ai_conversations",
        "ai_messages",
    ]
    for tbl in all_tables:
        assert f"alter table public.{tbl} enable row level security;" in sql
        assert f"revoke all on public.{tbl} from anon;" in sql
        assert f"on public.{tbl} for select" in sql
        assert f"on public.{tbl} for insert" in sql
        assert f"on public.{tbl} for update" in sql
        if tbl in no_client_delete_tables:
            assert f"on public.{tbl} for delete" not in sql
            assert f"grant select, insert, update on public.{tbl} to authenticated;" in sql
        else:
            assert f"on public.{tbl} for delete" in sql
            assert f"grant select, insert, update, delete on public.{tbl} to authenticated;" in sql

    # ai_messages UPDATE policy must validate conversation ownership in BOTH using & with check
    update_block = sql.split('create policy "ai_messages_update_own"')[1].split('create policy "ai_messages_delete_own"')[0]
    assert update_block.count("from public.ai_conversations c") == 2

    # Never use deprecated auth.role()
    assert "auth.role()" not in sql
    # Every auth.uid() must be wrapped in (select auth.uid())
    assert sql.count("auth.uid()") == sql.count("(select auth.uid())")
    # Trigger function lives in private schema with search_path locked down
    assert "create or replace function private.handle_new_user()" in sql
    assert "revoke execute on function private.handle_new_user() from public, anon, authenticated;" in sql


# ── 3. NON-DESTRUCTIVE SQLITE MIGRATION SCRIPT TEST ───────────────────────────


def test_sqlite_migrator_is_read_only_and_generates_idempotent_sql(tmp_path: Path) -> None:
    script_path = Path(__file__).resolve().parents[2] / "supabase" / "scripts" / "migrate_sqlite.py"
    spec = importlib.util.spec_from_file_location("migrate_sqlite", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Create a disposable mock of legacy periodbio.db (never touching the real legacy DB!)
    legacy_db = tmp_path / "mock_legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript(
        """
        CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT, created_at TEXT);
        CREATE TABLE cycle_data (user_id TEXT PRIMARY KEY, cycle_length INTEGER, periods TEXT, updated_at TEXT);
        CREATE TABLE symptom_logs (id TEXT PRIMARY KEY, user_id TEXT, date TEXT, symptoms TEXT, mood INTEGER, energy INTEGER, logged_at TEXT);
        INSERT INTO users VALUES ('u1', 'Ananya', 'ananya@example.com', 'legacyhash', '2026-01-01');
        INSERT INTO cycle_data VALUES ('u1', 30, '["2026-01-05", "2026-02-04"]', '2026-02-04');
        INSERT INTO symptom_logs VALUES ('s1', 'u1', '2026-02-05', '["Cramps", "Fatigue"]', 4, 3, '2026-02-05');
        """
    )
    conn.close()

    before_sha = hashlib.sha256(legacy_db.read_bytes()).hexdigest()
    records = mod.read_legacy_user_records(legacy_db, "ananya@example.com")
    after_sha = hashlib.sha256(legacy_db.read_bytes()).hexdigest()

    # Exact byte-for-byte preservation of source DB
    assert before_sha == after_sha
    assert records["full_name"] == "Ananya"
    assert records["default_cycle_length"] == 30
    assert records["period_start_dates"] == ["2026-01-05", "2026-02-04"]
    assert len(records["symptom_logs"]) == 1

    sql_out = mod.render_idempotent_sql(records, USER_A)
    assert "on conflict (user_id, start_date) do nothing" in sql_out
    assert "on conflict (user_id, log_date) do nothing" in sql_out
    assert "legacyhash" not in sql_out
