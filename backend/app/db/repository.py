"""Repository layer supporting Supabase PostgREST (RLS-enforced) and isolated SQLite.

Design guarantees:
- Development (`LOCAL_DEV_DB_PATH`) and automated tests (`TEST_DB_PATH` or pytest
  `tmp_path`) use completely separate database files and never touch legacy DBs.
- Every query is scoped strictly to `AuthenticatedUser.user_id`.
- `SupabasePostgRESTRepository` forwards the user's Bearer JWT + publishable key
  so PostgreSQL Row Level Security enforces isolation at the database layer.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Protocol

import httpx
from fastapi import Depends, HTTPException, Request, status

from app.auth import AuthenticatedUser
from app.config import Settings, get_settings


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DataRepository(Protocol):
    async def get_or_create_profile(self, user: AuthenticatedUser) -> dict[str, Any]: ...
    async def update_profile(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]: ...
    async def update_preferences(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]: ...

    async def list_period_logs(self, user: AuthenticatedUser) -> list[dict[str, Any]]: ...
    async def upsert_period_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def update_period_log(
        self, user: AuthenticatedUser, period_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None: ...
    async def delete_period_log(self, user: AuthenticatedUser, period_id: str) -> bool: ...

    async def list_symptom_logs(self, user: AuthenticatedUser, limit: int = 90) -> list[dict[str, Any]]: ...
    async def upsert_symptom_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def delete_symptom_log(self, user: AuthenticatedUser, log_date: date) -> bool: ...

    async def list_conversations(self, user: AuthenticatedUser, limit: int = 20) -> list[dict[str, Any]]: ...
    async def create_conversation(
        self, user: AuthenticatedUser, title: str, context_type: str
    ) -> dict[str, Any]: ...
    async def get_conversation(
        self, user: AuthenticatedUser, conversation_id: str
    ) -> dict[str, Any] | None: ...
    async def add_message(
        self,
        user: AuthenticatedUser,
        conversation_id: str,
        role: str,
        content: str,
        model_used: str | None = None,
        cycle_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...
    async def delete_conversation(self, user: AuthenticatedUser, conversation_id: str) -> bool: ...


# ── SQLITE IMPLEMENTATION (ISOLATED DEV / TEST) ──────────────────────────────


class SQLiteRepository:
    """User-isolated SQLite repository mirroring the Supabase PostgreSQL schema."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS local_users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL DEFAULT '',
                    default_cycle_length INTEGER NOT NULL DEFAULT 28 CHECK (default_cycle_length BETWEEN 21 AND 45),
                    default_period_length INTEGER NOT NULL DEFAULT 5 CHECK (default_period_length BETWEEN 2 AND 10),
                    age_years INTEGER CHECK (age_years IS NULL OR age_years BETWEEN 13 AND 100),
                    height_cm REAL CHECK (height_cm IS NULL OR height_cm BETWEEN 100 AND 230),
                    weight_kg REAL CHECK (weight_kg IS NULL OR weight_kg BETWEEN 30 AND 250),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
                    dietary_preference TEXT NOT NULL DEFAULT 'indian_balanced',
                    unit_system TEXT NOT NULL DEFAULT 'metric',
                    show_scientific_disclaimers INTEGER NOT NULL DEFAULT 1,
                    cycle_reminders_enabled INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS period_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    start_date TEXT NOT NULL,
                    end_date TEXT,
                    flow_intensity TEXT NOT NULL DEFAULT 'moderate',
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    CHECK (end_date IS NULL OR end_date >= start_date),
                    UNIQUE (user_id, start_date)
                );
                CREATE INDEX IF NOT EXISTS idx_period_logs_user_start
                    ON period_logs (user_id, start_date DESC);

                CREATE TABLE IF NOT EXISTS symptom_logs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    log_date TEXT NOT NULL,
                    symptoms TEXT NOT NULL DEFAULT '[]',
                    mood INTEGER NOT NULL DEFAULT 5 CHECK (mood BETWEEN 1 AND 10),
                    energy INTEGER NOT NULL DEFAULT 5 CHECK (energy BETWEEN 1 AND 10),
                    notes TEXT,
                    cycle_day_snapshot INTEGER,
                    phase_snapshot TEXT,
                    logged_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (user_id, log_date)
                );
                CREATE INDEX IF NOT EXISTS idx_symptom_logs_user_date
                    ON symptom_logs (user_id, log_date DESC);

                CREATE TABLE IF NOT EXISTS ai_conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    title TEXT NOT NULL DEFAULT 'BioPulse Chat',
                    context_type TEXT NOT NULL DEFAULT 'chat',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_ai_conv_user_updated
                    ON ai_conversations (user_id, updated_at DESC);

                CREATE TABLE IF NOT EXISTS ai_messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    model_used TEXT,
                    cycle_context TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_ai_msg_conv_created
                    ON ai_messages (conversation_id, created_at ASC);
                """
            )

    def _ensure_profile_sync(self, conn: sqlite3.Connection, user: AuthenticatedUser) -> None:
        now = _utc_now_iso()
        default_name = user.email.split("@")[0].title() if user.email else "Member"
        conn.execute(
            """
            INSERT OR IGNORE INTO profiles (id, full_name, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (user.user_id, default_name, now, now),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO user_preferences (user_id, updated_at)
            VALUES (?, ?)
            """,
            (user.user_id, now),
        )

    def _read_profile_sync(self, conn: sqlite3.Connection, user: AuthenticatedUser) -> dict[str, Any]:
        prof = conn.execute("SELECT * FROM profiles WHERE id = ?", (user.user_id,)).fetchone()
        pref = conn.execute(
            "SELECT * FROM user_preferences WHERE user_id = ?", (user.user_id,)
        ).fetchone()
        return {
            "id": prof["id"],
            "email": user.email,
            "full_name": prof["full_name"],
            "default_cycle_length": prof["default_cycle_length"],
            "default_period_length": prof["default_period_length"],
            "age_years": prof["age_years"],
            "height_cm": prof["height_cm"],
            "weight_kg": prof["weight_kg"],
            "preferences": {
                "dietary_preference": pref["dietary_preference"],
                "unit_system": pref["unit_system"],
                "show_scientific_disclaimers": bool(pref["show_scientific_disclaimers"]),
                "cycle_reminders_enabled": bool(pref["cycle_reminders_enabled"]),
            },
        }

    async def get_or_create_profile(self, user: AuthenticatedUser) -> dict[str, Any]:
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            return self._read_profile_sync(conn, user)

    async def update_profile(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]:
        non_nullable = {"full_name", "default_cycle_length", "default_period_length"}
        nullable = {"age_years", "height_cm", "weight_kg"}
        filtered: dict[str, Any] = {}
        for k, v in updates.items():
            if k in non_nullable and v is not None:
                filtered[k] = v
            elif k in nullable:
                filtered[k] = v
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            if filtered:
                filtered["updated_at"] = _utc_now_iso()
                set_clause = ", ".join(f"{col} = ?" for col in filtered)
                conn.execute(
                    f"UPDATE profiles SET {set_clause} WHERE id = ?",
                    (*filtered.values(), user.user_id),
                )
                if "full_name" in filtered:
                    conn.execute(
                        "UPDATE local_users SET full_name = ? WHERE id = ?",
                        (filtered["full_name"], user.user_id),
                    )
            return self._read_profile_sync(conn, user)

    async def update_preferences(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "dietary_preference",
            "unit_system",
            "show_scientific_disclaimers",
            "cycle_reminders_enabled",
        }
        filtered: dict[str, Any] = {}
        for k, v in updates.items():
            if k in allowed and v is not None:
                filtered[k] = int(v) if isinstance(v, bool) else v
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            if filtered:
                filtered["updated_at"] = _utc_now_iso()
                set_clause = ", ".join(f"{col} = ?" for col in filtered)
                conn.execute(
                    f"UPDATE user_preferences SET {set_clause} WHERE user_id = ?",
                    (*filtered.values(), user.user_id),
                )
            return self._read_profile_sync(conn, user)

    async def list_period_logs(self, user: AuthenticatedUser) -> list[dict[str, Any]]:
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            rows = conn.execute(
                "SELECT * FROM period_logs WHERE user_id = ? ORDER BY start_date DESC",
                (user.user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    async def upsert_period_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]:
        now = _utc_now_iso()
        start_str = (
            payload["start_date"].isoformat()
            if isinstance(payload["start_date"], date)
            else str(payload["start_date"])
        )
        end_val = payload.get("end_date")
        end_str = end_val.isoformat() if isinstance(end_val, date) else end_val
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            conn.execute(
                """
                INSERT INTO period_logs (id, user_id, start_date, end_date, flow_intensity, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, start_date) DO UPDATE SET
                    end_date = COALESCE(excluded.end_date, period_logs.end_date),
                    flow_intensity = excluded.flow_intensity,
                    notes = COALESCE(excluded.notes, period_logs.notes),
                    updated_at = excluded.updated_at
                """,
                (
                    str(uuid.uuid4()),
                    user.user_id,
                    start_str,
                    end_str,
                    payload.get("flow_intensity", "moderate"),
                    payload.get("notes"),
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM period_logs WHERE user_id = ? AND start_date = ?",
                (user.user_id, start_str),
            ).fetchone()
        return dict(row)

    async def update_period_log(
        self, user: AuthenticatedUser, period_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM period_logs WHERE id = ? AND user_id = ?",
                (period_id, user.user_id),
            ).fetchone()
            if not existing:
                return None

            if "end_date" in updates:
                new_end = updates["end_date"]
                new_end_str = new_end.isoformat() if isinstance(new_end, date) else new_end
            else:
                new_end_str = existing["end_date"]

            if new_end_str and new_end_str < existing["start_date"]:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Period end date cannot be earlier than start date.",
                )

            new_flow = updates.get("flow_intensity") or existing["flow_intensity"]
            new_notes = updates["notes"] if "notes" in updates else existing["notes"]
            conn.execute(
                """
                UPDATE period_logs
                SET end_date = ?, flow_intensity = ?, notes = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (new_end_str, new_flow, new_notes, _utc_now_iso(), period_id, user.user_id),
            )
            row = conn.execute(
                "SELECT * FROM period_logs WHERE id = ? AND user_id = ?",
                (period_id, user.user_id),
            ).fetchone()
        return dict(row)

    async def delete_period_log(self, user: AuthenticatedUser, period_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM period_logs WHERE id = ? AND user_id = ?",
                (period_id, user.user_id),
            )
        return cur.rowcount > 0

    async def list_symptom_logs(self, user: AuthenticatedUser, limit: int = 90) -> list[dict[str, Any]]:
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            rows = conn.execute(
                "SELECT * FROM symptom_logs WHERE user_id = ? ORDER BY log_date DESC LIMIT ?",
                (user.user_id, limit),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["symptoms"] = json.loads(item["symptoms"] or "[]")
            results.append(item)
        return results

    async def upsert_symptom_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]:
        now = _utc_now_iso()
        d_str = (
            payload["log_date"].isoformat()
            if isinstance(payload["log_date"], date)
            else str(payload["log_date"])
        )
        symptoms_json = json.dumps(payload.get("symptoms", []))
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            conn.execute(
                """
                INSERT INTO symptom_logs (
                    id, user_id, log_date, symptoms, mood, energy, notes,
                    cycle_day_snapshot, phase_snapshot, logged_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, log_date) DO UPDATE SET
                    symptoms = excluded.symptoms,
                    mood = excluded.mood,
                    energy = excluded.energy,
                    notes = excluded.notes,
                    cycle_day_snapshot = excluded.cycle_day_snapshot,
                    phase_snapshot = excluded.phase_snapshot,
                    updated_at = excluded.updated_at
                """,
                (
                    str(uuid.uuid4()),
                    user.user_id,
                    d_str,
                    symptoms_json,
                    int(payload.get("mood", 5)),
                    int(payload.get("energy", 5)),
                    payload.get("notes"),
                    payload.get("cycle_day_snapshot"),
                    payload.get("phase_snapshot"),
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM symptom_logs WHERE user_id = ? AND log_date = ?",
                (user.user_id, d_str),
            ).fetchone()
        item = dict(row)
        item["symptoms"] = json.loads(item["symptoms"] or "[]")
        return item

    async def delete_symptom_log(self, user: AuthenticatedUser, log_date: date) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM symptom_logs WHERE user_id = ? AND log_date = ?",
                (user.user_id, log_date.isoformat()),
            )
        return cur.rowcount > 0

    async def list_conversations(self, user: AuthenticatedUser, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            rows = conn.execute(
                "SELECT * FROM ai_conversations WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
                (user.user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    async def create_conversation(
        self, user: AuthenticatedUser, title: str, context_type: str
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        conv_id = str(uuid.uuid4())
        with self._connect() as conn:
            self._ensure_profile_sync(conn, user)
            conn.execute(
                """
                INSERT INTO ai_conversations (id, user_id, title, context_type, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conv_id, user.user_id, title[:120], context_type, now, now),
            )
            row = conn.execute(
                "SELECT * FROM ai_conversations WHERE id = ? AND user_id = ?",
                (conv_id, user.user_id),
            ).fetchone()
        return dict(row)

    async def get_conversation(
        self, user: AuthenticatedUser, conversation_id: str
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            conv = conn.execute(
                "SELECT * FROM ai_conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user.user_id),
            ).fetchone()
            if not conv:
                return None
            msgs = conn.execute(
                """
                SELECT * FROM ai_messages
                WHERE conversation_id = ? AND user_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id, user.user_id),
            ).fetchall()
        data = dict(conv)
        data["messages"] = [dict(m) for m in msgs]
        return data

    async def add_message(
        self,
        user: AuthenticatedUser,
        conversation_id: str,
        role: str,
        content: str,
        model_used: str | None = None,
        cycle_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        msg_id = str(uuid.uuid4())
        with self._connect() as conn:
            owner = conn.execute(
                "SELECT id FROM ai_conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user.user_id),
            ).fetchone()
            if not owner:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conversation not found.",
                )
            conn.execute(
                """
                INSERT INTO ai_messages (id, conversation_id, user_id, role, content, model_used, cycle_context, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    conversation_id,
                    user.user_id,
                    role,
                    content,
                    model_used,
                    json.dumps(cycle_context or {}),
                    now,
                ),
            )
            conn.execute(
                "UPDATE ai_conversations SET updated_at = ? WHERE id = ? AND user_id = ?",
                (now, conversation_id, user.user_id),
            )
            row = conn.execute("SELECT * FROM ai_messages WHERE id = ?", (msg_id,)).fetchone()
        return dict(row)

    async def delete_conversation(self, user: AuthenticatedUser, conversation_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM ai_conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user.user_id),
            )
        return cur.rowcount > 0


# ── SUPABASE POSTGREST IMPLEMENTATION (RLS-ENFORCED) ─────────────────────────


class SupabasePostgRESTRepository:
    """User-scoped Supabase PostgREST repository enforcing PostgreSQL RLS."""

    def __init__(
        self,
        supabase_url: str,
        publishable_key: str,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not supabase_url or not publishable_key:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY are required when DB_BACKEND=supabase."
            )
        self.rest_base = supabase_url.rstrip("/") + "/rest/v1"
        self.publishable_key = publishable_key
        self._http_client = http_client

    def _headers(self, user: AuthenticatedUser, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.publishable_key,
            "Authorization": f"Bearer {user.access_token}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    @staticmethod
    def _map_postgrest_error(resp: httpx.Response) -> HTTPException:
        code = ""
        message = ""
        try:
            err_body = resp.json()
            if isinstance(err_body, dict):
                code = str(err_body.get("code") or "")
                message = str(err_body.get("message") or "").lower()
        except Exception:
            pass

        if resp.status_code >= 500:
            return HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Database service is temporarily unavailable. Please try again shortly.",
            )
        if code == "23514":  # PostgreSQL CHECK constraint violation
            if "period_logs_date_order_check" in message:
                return HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Period end date cannot be earlier than start date.",
                )
            return HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="One or more field values are outside the allowed range.",
            )
        if code == "23505":  # PostgreSQL UNIQUE violation
            return HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A record for this date already exists.",
            )
        if code == "22P02":  # Invalid UUID / syntax
            return HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid identifier or field format.",
            )
        if resp.status_code in {401, 403}:
            return HTTPException(
                status_code=resp.status_code,
                detail="Your session is invalid or you do not have permission for this record.",
            )
        return HTTPException(
            status_code=resp.status_code,
            detail=f"Database request rejected ({resp.status_code}).",
        )

    async def _request(
        self,
        method: str,
        path: str,
        user: AuthenticatedUser,
        params: dict[str, str] | None = None,
        json_body: Any = None,
        prefer: str | None = None,
    ) -> Any:
        url = f"{self.rest_base}/{path.lstrip('/')}"
        headers = self._headers(user, prefer=prefer)
        try:
            if self._http_client is not None:
                resp = await self._http_client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=json_body,
                )
            else:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                    )
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Database request timed out. Please try again.",
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not reach database service. Please try again.",
            ) from exc
        if resp.status_code >= 400:
            raise self._map_postgrest_error(resp)
        if not resp.content:
            return None
        return resp.json()

    async def get_or_create_profile(self, user: AuthenticatedUser) -> dict[str, Any]:
        rows = await self._request(
            "GET", "profiles", user, params={"id": f"eq.{user.user_id}", "select": "*"}
        )
        if not rows:
            default_name = user.email.split("@")[0].title() if user.email else "Member"
            rows = await self._request(
                "POST",
                "profiles",
                user,
                json_body={"id": user.user_id, "full_name": default_name},
                prefer="return=representation,resolution=merge-duplicates",
            )
        prefs = await self._request(
            "GET", "user_preferences", user, params={"user_id": f"eq.{user.user_id}", "select": "*"}
        )
        if not prefs:
            prefs = await self._request(
                "POST",
                "user_preferences",
                user,
                json_body={"user_id": user.user_id},
                prefer="return=representation,resolution=merge-duplicates",
            )
        prof = rows[0]
        pref = prefs[0]
        return {
            "id": prof["id"],
            "email": user.email,
            "full_name": prof["full_name"],
            "default_cycle_length": prof["default_cycle_length"],
            "default_period_length": prof["default_period_length"],
            "age_years": prof.get("age_years"),
            "height_cm": float(prof["height_cm"]) if prof.get("height_cm") is not None else None,
            "weight_kg": float(prof["weight_kg"]) if prof.get("weight_kg") is not None else None,
            "preferences": {
                "dietary_preference": pref["dietary_preference"],
                "unit_system": pref["unit_system"],
                "show_scientific_disclaimers": pref["show_scientific_disclaimers"],
                "cycle_reminders_enabled": pref["cycle_reminders_enabled"],
            },
        }

    async def update_profile(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]:
        non_nullable = {"full_name", "default_cycle_length", "default_period_length"}
        nullable = {"age_years", "height_cm", "weight_kg"}
        clean: dict[str, Any] = {}
        for k, v in updates.items():
            if k in non_nullable and v is not None:
                clean[k] = v
            elif k in nullable:
                clean[k] = v
        if clean:
            await self._request(
                "PATCH",
                "profiles",
                user,
                params={"id": f"eq.{user.user_id}"},
                json_body=clean,
                prefer="return=representation",
            )
        return await self.get_or_create_profile(user)

    async def update_preferences(self, user: AuthenticatedUser, updates: dict[str, Any]) -> dict[str, Any]:
        clean = {k: v for k, v in updates.items() if v is not None}
        if clean:
            await self._request(
                "PATCH",
                "user_preferences",
                user,
                params={"user_id": f"eq.{user.user_id}"},
                json_body=clean,
                prefer="return=representation",
            )
        return await self.get_or_create_profile(user)

    async def list_period_logs(self, user: AuthenticatedUser) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            "period_logs",
            user,
            params={"user_id": f"eq.{user.user_id}", "order": "start_date.desc"},
        )

    async def upsert_period_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]:
        body = {
            "user_id": user.user_id,
            "start_date": payload["start_date"].isoformat()
            if isinstance(payload["start_date"], date)
            else payload["start_date"],
            "end_date": payload["end_date"].isoformat()
            if isinstance(payload.get("end_date"), date)
            else payload.get("end_date"),
            "flow_intensity": payload.get("flow_intensity", "moderate"),
            "notes": payload.get("notes"),
        }
        rows = await self._request(
            "POST",
            "period_logs",
            user,
            params={"on_conflict": "user_id,start_date"},
            json_body=body,
            prefer="return=representation,resolution=merge-duplicates",
        )
        return rows[0]

    async def update_period_log(
        self, user: AuthenticatedUser, period_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        body: dict[str, Any] = {}
        if "end_date" in updates:
            val = updates["end_date"]
            body["end_date"] = val.isoformat() if isinstance(val, date) else val
        if updates.get("flow_intensity") is not None:
            body["flow_intensity"] = updates["flow_intensity"]
        if "notes" in updates:
            body["notes"] = updates["notes"]

        if not body:
            existing_rows = await self._request(
                "GET",
                "period_logs",
                user,
                params={"id": f"eq.{period_id}", "user_id": f"eq.{user.user_id}", "select": "*"},
            )
            return existing_rows[0] if existing_rows else None

        if body.get("end_date") is not None:
            existing_rows = await self._request(
                "GET",
                "period_logs",
                user,
                params={"id": f"eq.{period_id}", "user_id": f"eq.{user.user_id}", "select": "id,start_date"},
            )
            if not existing_rows:
                return None
            if str(body["end_date"]) < str(existing_rows[0]["start_date"]):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Period end date cannot be earlier than start date.",
                )

        rows = await self._request(
            "PATCH",
            "period_logs",
            user,
            params={"id": f"eq.{period_id}", "user_id": f"eq.{user.user_id}"},
            json_body=body,
            prefer="return=representation",
        )
        return rows[0] if rows else None

    async def delete_period_log(self, user: AuthenticatedUser, period_id: str) -> bool:
        rows = await self._request(
            "DELETE",
            "period_logs",
            user,
            params={"id": f"eq.{period_id}", "user_id": f"eq.{user.user_id}"},
            prefer="return=representation",
        )
        return bool(rows)

    async def list_symptom_logs(self, user: AuthenticatedUser, limit: int = 90) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            "symptom_logs",
            user,
            params={
                "user_id": f"eq.{user.user_id}",
                "order": "log_date.desc",
                "limit": str(limit),
            },
        )

    async def upsert_symptom_log(self, user: AuthenticatedUser, payload: dict[str, Any]) -> dict[str, Any]:
        body = {
            "user_id": user.user_id,
            "log_date": payload["log_date"].isoformat()
            if isinstance(payload["log_date"], date)
            else payload["log_date"],
            "symptoms": payload.get("symptoms", []),
            "mood": int(payload.get("mood", 5)),
            "energy": int(payload.get("energy", 5)),
            "notes": payload.get("notes"),
            "cycle_day_snapshot": payload.get("cycle_day_snapshot"),
            "phase_snapshot": payload.get("phase_snapshot"),
        }
        rows = await self._request(
            "POST",
            "symptom_logs",
            user,
            params={"on_conflict": "user_id,log_date"},
            json_body=body,
            prefer="return=representation,resolution=merge-duplicates",
        )
        return rows[0]

    async def delete_symptom_log(self, user: AuthenticatedUser, log_date: date) -> bool:
        rows = await self._request(
            "DELETE",
            "symptom_logs",
            user,
            params={"user_id": f"eq.{user.user_id}", "log_date": f"eq.{log_date.isoformat()}"},
            prefer="return=representation",
        )
        return bool(rows)

    async def list_conversations(self, user: AuthenticatedUser, limit: int = 20) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            "ai_conversations",
            user,
            params={
                "user_id": f"eq.{user.user_id}",
                "order": "updated_at.desc",
                "limit": str(limit),
            },
        )

    async def create_conversation(
        self, user: AuthenticatedUser, title: str, context_type: str
    ) -> dict[str, Any]:
        rows = await self._request(
            "POST",
            "ai_conversations",
            user,
            json_body={
                "user_id": user.user_id,
                "title": title[:120],
                "context_type": context_type,
            },
            prefer="return=representation",
        )
        return rows[0]

    async def get_conversation(
        self, user: AuthenticatedUser, conversation_id: str
    ) -> dict[str, Any] | None:
        convs = await self._request(
            "GET",
            "ai_conversations",
            user,
            params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user.user_id}"},
        )
        if not convs:
            return None
        msgs = await self._request(
            "GET",
            "ai_messages",
            user,
            params={
                "conversation_id": f"eq.{conversation_id}",
                "user_id": f"eq.{user.user_id}",
                "order": "created_at.asc",
            },
        )
        conv = convs[0]
        conv["messages"] = msgs
        return conv

    async def add_message(
        self,
        user: AuthenticatedUser,
        conversation_id: str,
        role: str,
        content: str,
        model_used: str | None = None,
        cycle_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        rows = await self._request(
            "POST",
            "ai_messages",
            user,
            json_body={
                "conversation_id": conversation_id,
                "user_id": user.user_id,
                "role": role,
                "content": content,
                "model_used": model_used,
                "cycle_context": cycle_context or {},
            },
            prefer="return=representation",
        )
        # Keep conversation list ordered by most recent message activity
        await self._request(
            "PATCH",
            "ai_conversations",
            user,
            params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user.user_id}"},
            json_body={"updated_at": _utc_now_iso()},
        )
        return rows[0]

    async def delete_conversation(self, user: AuthenticatedUser, conversation_id: str) -> bool:
        rows = await self._request(
            "DELETE",
            "ai_conversations",
            user,
            params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user.user_id}"},
            prefer="return=representation",
        )
        return bool(rows)


def get_repository(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> DataRepository:
    if settings.db_backend == "supabase":
        pool = getattr(request.app.state, "http_pool", None)
        http_client = pool.supabase_client if pool is not None else None
        return SupabasePostgRESTRepository(
            supabase_url=settings.supabase_url,
            publishable_key=settings.supabase_publishable_key,
            http_client=http_client,
        )
    return SQLiteRepository(settings.active_sqlite_path)
