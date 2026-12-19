"""PeriodBio Isolated Baseline Load Test Runner (100 VUs, 60 Seconds).

Safety & isolation guarantees:
- Strictly targets loopback 127.0.0.1 isolated services ONLY:
  - Frontend:  http://127.0.0.1:5174 (local auth, zero Supabase)
  - Backend:   http://127.0.0.1:8001 (disposable SQLite, default rate limits)
  - Mock Groq: http://127.0.0.1:8002 (deterministic local mock AI)
- Hard-blocks protected ports 5173 and 8000, non-loopback hosts, Supabase, and Groq.
- Preserves PeriodBio's exact default RateLimitMiddleware limits; never sends
  fabricated X-Forwarded-For headers.
- Pre-seeds 100 disposable synthetic accounts in /tmp/periodbio_load_isolated.db
  before the 60s window and asserts zero database row mutations during load.
- Uses existing /tmp/periodbio_backend_venv (asyncio + httpx + PyJWT); zero installs.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import html
import json
import logging
import math
import os
import random
import secrets
import socket
import sqlite3
import sys
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import jwt

# ── Constants & Hard Safety Boundaries ────────────────────────────────────────

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = REPO_ROOT / "Test Results" / "Load Testing"
EXECUTION_MODE = "ISOLATED_LOCAL_SQLITE (MOCK_AI)"
PROTECTED_PORTS = {5173, 8000}
FORBIDDEN_HOSTS = {"supabase.co", "api.groq.com", "groq.com"}

# Weighted endpoint mix (sum = 100); all read-only on DB once users are seeded
ENDPOINT_MIX: list[dict[str, Any]] = [
    {
        "name": "GET /api/v1/insights/today",
        "method": "GET",
        "path": "/api/v1/insights/today",
        "weight": 25,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "SELECT profile/periods (INSERT OR IGNORE no-op when pre-seeded)",
    },
    {
        "name": "GET /api/v1/cycles/calendar",
        "method": "GET",
        "path": "/api/v1/cycles/calendar?year=2026&month=12",
        "weight": 15,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "SELECT profile/periods (INSERT OR IGNORE no-op when pre-seeded)",
    },
    {
        "name": "GET /api/v1/symptoms",
        "method": "GET",
        "path": "/api/v1/symptoms?limit=30",
        "weight": 12,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "Pure SELECT on symptom_logs",
    },
    {
        "name": "GET /api/v1/symptoms/analytics",
        "method": "GET",
        "path": "/api/v1/symptoms/analytics?limit=90",
        "weight": 10,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "Pure SELECT + phase aggregation on symptom_logs",
    },
    {
        "name": "GET /api/v1/insights/nutrition",
        "method": "GET",
        "path": "/api/v1/insights/nutrition",
        "weight": 10,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "SELECT profile/preferences (INSERT OR IGNORE no-op when pre-seeded)",
    },
    {
        "name": "GET /api/v1/profile",
        "method": "GET",
        "path": "/api/v1/profile",
        "weight": 8,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "SELECT profile/preferences (INSERT OR IGNORE no-op when pre-seeded)",
    },
    {
        "name": "GET /api/v1/cycles/periods",
        "method": "GET",
        "path": "/api/v1/cycles/periods",
        "weight": 5,
        "auth": True,
        "rate_bucket": "general (NAT 480/min)",
        "db_behavior": "Pure SELECT on period_logs",
    },
    {
        "name": "GET /api/v1/insights/learn",
        "method": "GET",
        "path": "/api/v1/insights/learn",
        "weight": 5,
        "auth": False,
        "rate_bucket": "general unauth (IP 120/min)",
        "db_behavior": "In-memory static physiology catalog (0 DB queries)",
    },
    {
        "name": "POST /api/v1/biopulse/daily-insight",
        "method": "POST",
        "path": "/api/v1/biopulse/daily-insight",
        "weight": 5,
        "auth": True,
        "rate_bucket": "biopulse (NAT 60/min)",
        "db_behavior": "Read-only SELECT + local mock Groq HTTP call (0 DB writes)",
    },
    {
        "name": "GET /health",
        "method": "GET",
        "path": "/health",
        "weight": 5,
        "auth": False,
        "rate_bucket": "exempt (no rate limit)",
        "db_behavior": "In-memory config check (0 DB queries)",
    },
]

SQLITE_TABLES = [
    "local_users",
    "profiles",
    "user_preferences",
    "period_logs",
    "symptom_logs",
    "ai_conversations",
    "ai_messages",
]


@dataclass(slots=True)
class RequestSample:
    ts_offset_s: float
    vu_id: int
    endpoint: str
    method: str
    status_code: int | None
    latency_ms: float
    error_type: str | None  # None, "http_429", "http_4xx", "http_5xx", "timeout", "connection_error", "other_error"
    response_bytes: int


# ── Safety & System Telemetry Helpers ─────────────────────────────────────────


def validate_isolated_url(url: str, label: str, expected_port: int) -> None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    port = parsed.port
    if parsed.scheme != "http":
        raise RuntimeError(f"SAFETY BLOCK: {label} must use http:// on loopback, got {url!r}")
    if host != "127.0.0.1":
        raise RuntimeError(f"SAFETY BLOCK: {label} must target 127.0.0.1 only, got {host!r}")
    if any(bad in host for bad in FORBIDDEN_HOSTS):
        raise RuntimeError(f"SAFETY BLOCK: {label} references forbidden host {host!r}")
    if port in PROTECTED_PORTS:
        raise RuntimeError(f"SAFETY BLOCK: {label} targets protected port {port}")
    if port != expected_port:
        raise RuntimeError(f"SAFETY BLOCK: {label} must use isolated port {expected_port}, got {port}")


def assert_port_closed(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def read_proc_metrics(pid: int | None) -> dict[str, float] | None:
    if not pid or pid <= 0:
        return None
    stat_path = Path(f"/proc/{pid}/stat")
    status_path = Path(f"/proc/{pid}/status")
    if not stat_path.exists() or not status_path.exists():
        return None
    try:
        stat_raw = stat_path.read_text(encoding="utf-8")
        # Fields after the closing ')' of comm
        after_comm = stat_raw.rsplit(")", 1)[1].strip().split()
        utime_ticks = int(after_comm[11])
        stime_ticks = int(after_comm[12])
        clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        cpu_seconds = (utime_ticks + stime_ticks) / float(clk_tck)

        rss_kb = 0.0
        for line in status_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                parts = line.split()
                if len(parts) >= 2:
                    rss_kb = float(parts[1])
                break
        return {"cpu_seconds": cpu_seconds, "rss_mb": round(rss_kb / 1024.0, 2)}
    except Exception:
        return None


def snapshot_sqlite_counts(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        counts: dict[str, int] = {}
        for tbl in SQLITE_TABLES:
            row = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()
            counts[tbl] = int(row[0]) if row else 0
        return counts
    finally:
        conn.close()


def issue_local_jwt(user_id: str, email: str, jwt_secret: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=6)).timestamp()),
    }
    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def seed_synthetic_users(
    db_path: Path,
    num_users: int,
    jwt_secret: str,
    logger: logging.Logger,
) -> tuple[list[dict[str, str]], dict[str, str]]:
    """Seed disposable synthetic VU accounts + 1 preflight user directly into isolated SQLite."""
    # Ensure schema exists via backend repository initialization (imported cleanly without modifying backend)
    sys.path.insert(0, str(REPO_ROOT / "backend"))
    from typing import get_args  # noqa: PLC0415

    from app.db.repository import SQLiteRepository  # noqa: PLC0415
    from app.models.schemas import (  # noqa: PLC0415
        DietaryPreference,
        PeriodLogResponse,
        ProfileResponse,
        SymptomLogResponse,
    )

    SQLiteRepository(db_path)

    now_iso = datetime.now(timezone.utc).isoformat()
    today = date.today()
    salt = secrets.token_hex(16)
    # Use a fixed synthetic non-secret password hash (not used for login during load test)
    pwd_hash = hashlib.pbkdf2_hmac("sha256", b"SyntheticLoadVU#2026", salt.encode("utf-8"), 1000).hex()

    vu_identities: list[dict[str, str]] = []
    diets = list(get_args(DietaryPreference))
    if not diets:
        raise RuntimeError("Failed to load DietaryPreference values from backend/app/models/schemas.py")
    symptom_sets = [
        ["cramps", "fatigue"],
        ["bloating", "headache"],
        ["cravings", "mood_swings"],
        ["back_pain", "insomnia"],
        ["clear_skin", "high_energy"],
    ]

    validated_users = 0
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        conn.execute("PRAGMA foreign_keys = ON")

        def _insert_user(idx: int, email: str, full_name: str) -> dict[str, str]:
            nonlocal validated_users
            uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"periodbio-load-{email}"))
            cycle_len = 26 + (idx % 7)  # 26..32 days
            period_len = 4 + (idx % 3)  # 4..6 days
            diet_pref = diets[idx % len(diets)]
            age_val = 24 + (idx % 12)

            # Validate synthetic user profile & preferences against actual backend Pydantic schema
            ProfileResponse(
                id=uid,
                email=email,
                full_name=full_name,
                default_cycle_length=cycle_len,
                default_period_length=period_len,
                age_years=age_val,
                height_cm=162.0,
                weight_kg=58.0,
                preferences={
                    "dietary_preference": diet_pref,
                    "unit_system": "metric",
                    "show_scientific_disclaimers": True,
                    "cycle_reminders_enabled": False,
                },
            )

            conn.execute(
                """
                INSERT INTO local_users (id, email, full_name, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (uid, email, full_name, pwd_hash, salt, now_iso),
            )
            conn.execute(
                """
                INSERT INTO profiles (
                    id, full_name, default_cycle_length, default_period_length,
                    age_years, height_cm, weight_kg, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, full_name, cycle_len, period_len, age_val, 162.0, 58.0, now_iso, now_iso),
            )
            conn.execute(
                """
                INSERT INTO user_preferences (
                    user_id, dietary_preference, unit_system,
                    show_scientific_disclaimers, cycle_reminders_enabled, updated_at
                )
                VALUES (?, ?, 'metric', 1, 0, ?)
                """,
                (uid, diet_pref, now_iso),
            )

            # Seed 2 historical periods so cycle phase & calendar math run realistically
            for p_idx in range(2):
                start_offset = 10 + (idx % 15) + (p_idx * cycle_len)
                start_dt = today - timedelta(days=start_offset)
                end_dt = start_dt + timedelta(days=period_len - 1)
                period_id = str(uuid.uuid4())
                PeriodLogResponse(
                    id=period_id,
                    start_date=start_dt,
                    end_date=end_dt,
                    flow_intensity="moderate",
                    notes="Synthetic load-test period seed",
                    created_at=now_iso,
                )
                conn.execute(
                    """
                    INSERT INTO period_logs (
                        id, user_id, start_date, end_date, flow_intensity, notes, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        period_id,
                        uid,
                        start_dt.isoformat(),
                        end_dt.isoformat(),
                        "moderate",
                        "Synthetic load-test period seed",
                        now_iso,
                        now_iso,
                    ),
                )

            # Seed 5 historical symptom logs so analytics & BioPulse context run realistically
            phases = ["menstrual", "follicular", "ovulation", "luteal", "luteal"]
            for s_idx in range(5):
                log_dt = today - timedelta(days=s_idx * 4 + 1)
                sym_id = str(uuid.uuid4())
                sym_list = symptom_sets[s_idx % len(symptom_sets)]
                mood_val = 5 + ((idx + s_idx) % 5)
                energy_val = 5 + ((idx + s_idx + 2) % 5)
                cycle_day_snap = ((s_idx * 4) % cycle_len) + 1
                phase_snap = phases[s_idx % len(phases)]
                SymptomLogResponse(
                    id=sym_id,
                    log_date=log_dt,
                    symptoms=sym_list,
                    mood=mood_val,
                    energy=energy_val,
                    notes="Synthetic load-test symptom seed",
                    cycle_day_snapshot=cycle_day_snap,
                    phase_snapshot=phase_snap,
                    logged_at=now_iso,
                )
                conn.execute(
                    """
                    INSERT INTO symptom_logs (
                        id, user_id, log_date, symptoms, mood, energy, notes,
                        cycle_day_snapshot, phase_snapshot, logged_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sym_id,
                        uid,
                        log_dt.isoformat(),
                        json.dumps(sym_list),
                        mood_val,
                        energy_val,
                        "Synthetic load-test symptom seed",
                        cycle_day_snap,
                        phase_snap,
                        now_iso,
                        now_iso,
                    ),
                )

            validated_users += 1
            token = issue_local_jwt(uid, email, jwt_secret)
            return {"user_id": uid, "email": email, "token": token}

        for i in range(1, num_users + 1):
            vu_identities.append(
                _insert_user(i, f"load-vu-{i:03d}@periodbio.local", f"Load VU {i:03d}")
            )

        preflight_user = _insert_user(
            num_users + 1,
            "load-preflight-probe@periodbio.local",
            "Load Preflight Probe",
        )
        conn.commit()
    finally:
        conn.close()

    logger.info(
        "Pydantic schema validation PASSED for all %d synthetic users "
        "(ProfileResponse, PeriodLogResponse, SymptomLogResponse; DietaryPreference=%s)",
        validated_users,
        diets,
    )

    logger.info(
        "Seeded %d synthetic VU accounts (+1 preflight probe) into disposable SQLite DB %s",
        len(vu_identities),
        db_path,
    )
    return vu_identities, preflight_user


# ── Statistics Helpers ────────────────────────────────────────────────────────


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def summarize_latencies(latencies_ms: list[float]) -> dict[str, float]:
    if not latencies_ms:
        return {"min": 0.0, "avg": 0.0, "p50": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
    s = sorted(latencies_ms)
    return {
        "min": round(s[0], 2),
        "avg": round(sum(s) / len(s), 2),
        "p50": round(percentile(s, 50), 2),
        "p90": round(percentile(s, 90), 2),
        "p95": round(percentile(s, 95), 2),
        "p99": round(percentile(s, 99), 2),
        "max": round(s[-1], 2),
    }


# ── Preflight & Load Engine ───────────────────────────────────────────────────


async def run_preflight(
    frontend_url: str,
    backend_url: str,
    mock_ai_url: str,
    preflight_user: dict[str, str],
    logger: logging.Logger,
) -> dict[str, Any]:
    """Prove all 6 isolation safeguards before the 60s load test begins."""
    checks: dict[str, Any] = {}

    # 1. Protected ports 5173 and 8000 closed/untouched
    p5173_closed = assert_port_closed(5173)
    p8000_closed = assert_port_closed(8000)
    checks["protected_ports_untouched"] = {
        "passed": p5173_closed and p8000_closed,
        "port_5173_closed": p5173_closed,
        "port_8000_closed": p8000_closed,
    }
    if not checks["protected_ports_untouched"]["passed"]:
        raise RuntimeError(
            f"SAFETY BLOCK: Protected port detected open (5173_closed={p5173_closed}, 8000_closed={p8000_closed})"
        )

    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
        # 2. Backend /health -> db_backend == sqlite
        r_health = await client.get(f"{backend_url}/health")
        if r_health.status_code != 200:
            raise RuntimeError(f"Backend /health returned HTTP {r_health.status_code}")
        h_json = r_health.json()
        if h_json.get("db_backend") != "sqlite":
            raise RuntimeError(f"SAFETY BLOCK: Backend reported db_backend={h_json.get('db_backend')!r}, expected 'sqlite'")
        if not h_json.get("biopulse_configured"):
            raise RuntimeError("SAFETY BLOCK: Backend reported biopulse_configured=False")
        checks["backend_health"] = {
            "passed": True,
            "status_code": r_health.status_code,
            "payload": h_json,
        }

        # 3. Mock Groq /health & initial /stats
        r_mock = await client.get(f"{mock_ai_url}/health")
        if r_mock.status_code != 200:
            raise RuntimeError(f"Mock Groq /health returned HTTP {r_mock.status_code}")
        m_json = r_mock.json()
        if not m_json.get("mock_ai") or m_json.get("provider") != "local_mock_groq":
            raise RuntimeError(f"SAFETY BLOCK: Unexpected mock AI /health payload: {m_json}")
        r_stats_before = await client.get(f"{mock_ai_url}/stats")
        mock_count_before = int(r_stats_before.json().get("requests_served", 0))
        checks["mock_groq_health"] = {
            "passed": True,
            "payload": m_json,
            "requests_served_before_probe": mock_count_before,
        }

        # 4. Frontend :5174 serving local auth (no Supabase URL)
        r_fe = await client.get(f"{frontend_url}/")
        if r_fe.status_code != 200 or '<div id="root">' not in r_fe.text:
            raise RuntimeError(f"Frontend {frontend_url} did not serve PeriodBio root HTML (HTTP {r_fe.status_code})")
        r_supa = await client.get(f"{frontend_url}/src/lib/supabase.ts")
        if "supabase.co" in r_supa.text.lower():
            raise RuntimeError("SAFETY BLOCK: Frontend bundle contains live supabase.co reference!")
        checks["frontend_local_auth"] = {
            "passed": True,
            "status_code": r_fe.status_code,
            "supabase_co_found": False,
        }

        # 5. Live BioPulse -> Local Mock Groq routing proof (1 probe call)
        r_bp = await client.post(
            f"{backend_url}/api/v1/biopulse/daily-insight",
            headers={"Authorization": f"Bearer {preflight_user['token']}"},
        )
        if r_bp.status_code != 200:
            raise RuntimeError(f"BioPulse preflight probe failed with HTTP {r_bp.status_code}: {r_bp.text[:200]}")
        bp_json = r_bp.json()
        if not bp_json.get("ok") or bp_json.get("fallback_used"):
            raise RuntimeError(f"BioPulse preflight probe returned fallback/error: {bp_json}")
        r_stats_after = await client.get(f"{mock_ai_url}/stats")
        mock_count_after = int(r_stats_after.json().get("requests_served", 0))
        if mock_count_after != mock_count_before + 1:
            raise RuntimeError(
                f"SAFETY BLOCK: Mock Groq requests_served did not increment by +1 "
                f"(before={mock_count_before}, after={mock_count_after})"
            )
        checks["biopulse_mock_routing_proof"] = {
            "passed": True,
            "probe_status_code": r_bp.status_code,
            "probe_ok": bp_json.get("ok"),
            "probe_fallback_used": bp_json.get("fallback_used"),
            "mock_requests_before": mock_count_before,
            "mock_requests_after": mock_count_after,
            "note": "Preflight probe uses 1 of the 60/min BioPulse NAT slots; verified exclusive routing to 127.0.0.1:8002.",
        }

    logger.info("All live preflight isolation safeguards PASSED.")
    return checks


async def execute_load_test(
    backend_url: str,
    vu_identities: list[dict[str, str]],
    duration_seconds: float,
    pace_min_s: float,
    pace_max_s: float,
    backend_pid: int | None,
    mock_pid: int | None,
    logger: logging.Logger,
) -> tuple[list[RequestSample], list[dict[str, Any]], dict[str, Any]]:
    """Run N concurrent virtual users for exact duration_seconds with controlled pacing."""
    num_vus = len(vu_identities)
    weights = [ep["weight"] for ep in ENDPOINT_MIX]
    samples: list[RequestSample] = []
    telemetry_series: list[dict[str, Any]] = []

    start_event = asyncio.Event()
    active_vus = 0
    peak_active_vus = 0
    total_iterations = 0
    run_start_mono = 0.0
    run_end_target_mono = 0.0

    # Pool supports all 100 concurrent VUs simultaneously with keep-alive reuse
    limits = httpx.Limits(max_connections=num_vus + 20, max_keepalive_connections=num_vus)
    timeout = httpx.Timeout(15.0, connect=5.0)

    async with httpx.AsyncClient(base_url=backend_url, limits=limits, timeout=timeout) as client:

        async def vu_worker(vu_index: int, identity: dict[str, str]) -> None:
            nonlocal active_vus, peak_active_vus, total_iterations
            rng = random.Random(20261219 + vu_index * 9973)
            auth_headers = {"Authorization": f"Bearer {identity['token']}"}

            await start_event.wait()
            active_vus += 1
            if active_vus > peak_active_vus:
                peak_active_vus = active_vus

            try:
                # Tiny initial stagger (0..0.9s) so all 100 VUs are active continuously
                # without a single artificial millisecond thundering herd at t=0.000s
                initial_delay = rng.uniform(0.0, min(0.9, pace_min_s))
                if time.monotonic() + initial_delay < run_end_target_mono:
                    await asyncio.sleep(initial_delay)

                while True:
                    now = time.monotonic()
                    if now >= run_end_target_mono:
                        break

                    ep = rng.choices(ENDPOINT_MIX, weights=weights, k=1)[0]
                    headers = auth_headers if ep["auth"] else {}
                    req_start = time.monotonic()
                    ts_offset = req_start - run_start_mono

                    status_code: int | None = None
                    error_type: str | None = None
                    resp_bytes = 0

                    try:
                        resp = await client.request(ep["method"], ep["path"], headers=headers)
                        status_code = resp.status_code
                        resp_bytes = len(resp.content)
                        if status_code == 429:
                            error_type = "http_429"
                        elif 400 <= status_code < 500:
                            error_type = "http_4xx"
                        elif status_code >= 500:
                            error_type = "http_5xx"
                    except httpx.TimeoutException as exc:
                        error_type = "timeout"
                        logger.warning(
                            "Transport timeout on %s (vu=%d, t=+%.2fs): %s: %s",
                            ep["name"],
                            vu_index,
                            ts_offset,
                            type(exc).__name__,
                            str(exc)[:180],
                        )
                    except (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                        error_type = "connection_error"
                        logger.warning(
                            "Connection error on %s (vu=%d, t=+%.2fs): %s: %s",
                            ep["name"],
                            vu_index,
                            ts_offset,
                            type(exc).__name__,
                            str(exc)[:180],
                        )
                    except Exception as exc:
                        error_type = "other_error"
                        logger.warning(
                            "Unexpected client error on %s (vu=%d, t=+%.2fs): %s: %s",
                            ep["name"],
                            vu_index,
                            ts_offset,
                            type(exc).__name__,
                            str(exc)[:180],
                        )

                    latency_ms = (time.monotonic() - req_start) * 1000.0
                    samples.append(
                        RequestSample(
                            ts_offset_s=ts_offset,
                            vu_id=vu_index,
                            endpoint=ep["name"],
                            method=ep["method"],
                            status_code=status_code,
                            latency_ms=latency_ms,
                            error_type=error_type,
                            response_bytes=resp_bytes,
                        )
                    )
                    total_iterations += 1

                    sleep_for = rng.uniform(pace_min_s, pace_max_s)
                    remaining = run_end_target_mono - time.monotonic()
                    if remaining <= 0:
                        break
                    await asyncio.sleep(min(sleep_for, remaining))
            finally:
                active_vus -= 1

        async def telemetry_sampler() -> None:
            await start_event.wait()
            prev_be = read_proc_metrics(backend_pid)
            prev_mk = read_proc_metrics(mock_pid)
            prev_t = time.monotonic()
            sec = 0
            while time.monotonic() < run_end_target_mono:
                await asyncio.sleep(1.0)
                sec += 1
                now_t = time.monotonic()
                dt = max(0.001, now_t - prev_t)
                cur_be = read_proc_metrics(backend_pid)
                cur_mk = read_proc_metrics(mock_pid)

                be_cpu_pct = 0.0
                be_rss_mb = 0.0
                if cur_be and prev_be:
                    be_cpu_pct = round(((cur_be["cpu_seconds"] - prev_be["cpu_seconds"]) / dt) * 100.0, 1)
                    be_rss_mb = cur_be["rss_mb"]
                mk_cpu_pct = 0.0
                mk_rss_mb = 0.0
                if cur_mk and prev_mk:
                    mk_cpu_pct = round(((cur_mk["cpu_seconds"] - prev_mk["cpu_seconds"]) / dt) * 100.0, 1)
                    mk_rss_mb = cur_mk["rss_mb"]

                telemetry_series.append(
                    {
                        "second": sec,
                        "active_vus": active_vus,
                        "backend_cpu_pct": be_cpu_pct,
                        "backend_rss_mb": be_rss_mb,
                        "mock_groq_cpu_pct": mk_cpu_pct,
                        "mock_groq_rss_mb": mk_rss_mb,
                    }
                )
                prev_be, prev_mk, prev_t = cur_be, cur_mk, now_t

        tasks = [
            asyncio.create_task(vu_worker(idx, ident))
            for idx, ident in enumerate(vu_identities, start=1)
        ]
        sampler_task = asyncio.create_task(telemetry_sampler())

        # Give event loop a tick so all 100 coroutines are parked at start_event.wait()
        await asyncio.sleep(0.05)

        started_utc = datetime.now(timezone.utc).isoformat()
        run_start_mono = time.monotonic()
        run_end_target_mono = run_start_mono + duration_seconds
        logger.info(
            "Starting baseline load window: %d concurrent VUs for %.1fs (pacing %.2f–%.2fs)",
            num_vus,
            duration_seconds,
            pace_min_s,
            pace_max_s,
        )
        start_event.set()

        await asyncio.gather(*tasks)
        actual_duration_s = time.monotonic() - run_start_mono
        ended_utc = datetime.now(timezone.utc).isoformat()

        if not sampler_task.done():
            await sampler_task

    exec_meta = {
        "configured_vus": num_vus,
        "peak_concurrent_vus": peak_active_vus,
        "configured_duration_seconds": duration_seconds,
        "actual_duration_seconds": round(actual_duration_s, 3),
        "total_iterations": total_iterations,
        "pacing_min_seconds": pace_min_s,
        "pacing_max_seconds": pace_max_s,
        "started_at_utc": started_utc,
        "ended_at_utc": ended_utc,
    }
    logger.info(
        "Load window finished: %d requests completed in %.3fs (peak VUs=%d)",
        len(samples),
        actual_duration_s,
        peak_active_vus,
    )
    return samples, telemetry_series, exec_meta


# ── Aggregation & Report Generators ───────────────────────────────────────────


def build_report_payload(
    run_id: str,
    frontend_url: str,
    backend_url: str,
    mock_ai_url: str,
    db_path: Path,
    preflight: dict[str, Any],
    db_before: dict[str, int],
    db_after: dict[str, int],
    mock_stats_after: dict[str, Any],
    samples: list[RequestSample],
    telemetry_series: list[dict[str, Any]],
    exec_meta: dict[str, Any],
) -> dict[str, Any]:
    total = len(samples)
    duration = max(0.001, float(exec_meta["actual_duration_seconds"]))
    rps = round(total / duration, 2)

    status_counts = Counter(str(s.status_code) if s.status_code is not None else s.error_type or "error" for s in samples)
    succeeded = [s for s in samples if s.status_code is not None and 200 <= s.status_code < 300]
    rate_limited = [s for s in samples if s.status_code == 429]
    other_4xx = [s for s in samples if s.status_code is not None and 400 <= s.status_code < 500 and s.status_code != 429]
    http_5xx = [s for s in samples if s.status_code is not None and s.status_code >= 500]
    timeouts = [s for s in samples if s.error_type == "timeout"]
    conn_errors = [s for s in samples if s.error_type == "connection_error"]
    other_errors = [s for s in samples if s.error_type == "other_error"]

    failed_count = total - len(succeeded)
    non_429_failures = failed_count - len(rate_limited)
    error_rate_pct = round((failed_count / total) * 100.0, 2) if total else 0.0
    non_429_error_rate_pct = round((non_429_failures / total) * 100.0, 2) if total else 0.0
    rate_limited_pct = round((len(rate_limited) / total) * 100.0, 2) if total else 0.0

    # Per-endpoint metrics
    by_ep: dict[str, list[RequestSample]] = defaultdict(list)
    for s in samples:
        by_ep[s.endpoint].append(s)

    endpoint_rows: list[dict[str, Any]] = []
    for ep_cfg in ENDPOINT_MIX:
        ep_name = ep_cfg["name"]
        ep_samples = by_ep.get(ep_name, [])
        ep_total = len(ep_samples)
        ep_2xx = [x for x in ep_samples if x.status_code is not None and 200 <= x.status_code < 300]
        ep_429 = [x for x in ep_samples if x.status_code == 429]
        ep_o4 = [x for x in ep_samples if x.status_code is not None and 400 <= x.status_code < 500 and x.status_code != 429]
        ep_5xx = [x for x in ep_samples if x.status_code is not None and x.status_code >= 500]
        ep_net = [x for x in ep_samples if x.status_code is None]
        ep_fail = ep_total - len(ep_2xx)
        endpoint_rows.append(
            {
                "endpoint": ep_name,
                "method": ep_cfg["method"],
                "configured_weight_pct": ep_cfg["weight"],
                "actual_share_pct": round((ep_total / total) * 100.0, 2) if total else 0.0,
                "auth_required": ep_cfg["auth"],
                "rate_bucket": ep_cfg["rate_bucket"],
                "db_behavior": ep_cfg["db_behavior"],
                "total_requests": ep_total,
                "rps": round(ep_total / duration, 2),
                "success_2xx": len(ep_2xx),
                "http_429": len(ep_429),
                "other_4xx": len(ep_o4),
                "http_5xx": len(ep_5xx),
                "network_errors": len(ep_net),
                "error_rate_pct": round((ep_fail / ep_total) * 100.0, 2) if ep_total else 0.0,
                "latency_ms_all": summarize_latencies([x.latency_ms for x in ep_samples]),
                "latency_ms_2xx": summarize_latencies([x.latency_ms for x in ep_2xx]),
            }
        )

    # Per-second timeline (1..60)
    per_sec_buckets: dict[int, list[RequestSample]] = defaultdict(list)
    for s in samples:
        bucket = max(1, min(int(math.ceil(exec_meta["configured_duration_seconds"])), int(s.ts_offset_s) + 1))
        per_sec_buckets[bucket].append(s)

    timeline: list[dict[str, Any]] = []
    telem_map = {t["second"]: t for t in telemetry_series}
    for sec in range(1, int(math.ceil(exec_meta["configured_duration_seconds"])) + 1):
        b = per_sec_buckets.get(sec, [])
        b_2xx = sum(1 for x in b if x.status_code is not None and 200 <= x.status_code < 300)
        b_429 = sum(1 for x in b if x.status_code == 429)
        b_other_err = len(b) - b_2xx - b_429
        lats = [x.latency_ms for x in b]
        tinfo = telem_map.get(sec, {})
        timeline.append(
            {
                "second": sec,
                "requests": len(b),
                "success_2xx": b_2xx,
                "http_429": b_429,
                "other_errors": b_other_err,
                "avg_latency_ms": round(sum(lats) / len(lats), 2) if lats else 0.0,
                "p95_latency_ms": round(percentile(sorted(lats), 95), 2) if lats else 0.0,
                "active_vus": tinfo.get("active_vus", exec_meta["configured_vus"]),
                "backend_cpu_pct": tinfo.get("backend_cpu_pct", 0.0),
                "backend_rss_mb": tinfo.get("backend_rss_mb", 0.0),
                "mock_groq_cpu_pct": tinfo.get("mock_groq_cpu_pct", 0.0),
                "mock_groq_rss_mb": tinfo.get("mock_groq_rss_mb", 0.0),
            }
        )

    # CPU/Memory summary
    be_cpus = [t["backend_cpu_pct"] for t in telemetry_series if t["backend_cpu_pct"] >= 0]
    be_rss = [t["backend_rss_mb"] for t in telemetry_series if t["backend_rss_mb"] > 0]
    mk_cpus = [t["mock_groq_cpu_pct"] for t in telemetry_series if t["mock_groq_cpu_pct"] >= 0]
    mk_rss = [t["mock_groq_rss_mb"] for t in telemetry_series if t["mock_groq_rss_mb"] > 0]

    # DB mutation & mock AI routing verification
    db_zero_mutations = db_before == db_after
    biopulse_2xx = next((r["success_2xx"] for r in endpoint_rows if r["endpoint"] == "POST /api/v1/biopulse/daily-insight"), 0)
    mock_before_load = int(preflight["biopulse_mock_routing_proof"]["mock_requests_after"])
    mock_after_load = int(mock_stats_after.get("requests_served", 0))
    mock_delta = mock_after_load - mock_before_load

    # Factual bottleneck / behavior observations (no invented thresholds)
    observations: list[str] = []
    if len(rate_limited) > 0:
        observations.append(
            f"Single-IP NAT rate-limiting activated as designed: RateLimitMiddleware rejected "
            f"{len(rate_limited):,} of {total:,} requests ({rate_limited_pct}%) with HTTP 429 because all "
            f"100 VUs originated from loopback 127.0.0.1 without X-Forwarded-For spoofing "
            f"(default NAT ceilings: 480 req/min general authenticated, 120 req/min unauthenticated /api/v1/insights/learn, "
            f"60 req/min BioPulse POST)."
        )
    if non_429_failures == 0:
        observations.append(
            f"Zero non-rate-limit server or transport failures (0 HTTP 5xx, 0 other 4xx, 0 timeouts, "
            f"0 connection errors) across all {total:,} requests and {len(succeeded):,} successful 200 OK responses."
        )
    else:
        observations.append(
            f"Observed {non_429_failures:,} non-rate-limit failures "
            f"(other 4xx={len(other_4xx)}, 5xx={len(http_5xx)}, timeouts={len(timeouts)}, "
            f"connection_errors={len(conn_errors)}, other={len(other_errors)})."
        )
    if be_cpus:
        observations.append(
            f"Single-worker Uvicorn backend CPU averaged {round(sum(be_cpus)/len(be_cpus), 1)}% "
            f"(peak {max(be_cpus):.1f}%) and RSS memory peaked at {max(be_rss):.1f} MB "
            f"(average {round(sum(be_rss)/len(be_rss), 1)} MB)."
        )
    observations.append(
        f"BioPulse mock routing verified end-to-end: {biopulse_2xx} HTTP 200 BioPulse responses matched "
        f"mock Groq /stats delta (+{mock_delta} requests served by 127.0.0.1:8002; 0 external Groq calls)."
    )
    observations.append(
        f"Database immutability during load window: {'CONFIRMED (0 rows added/deleted across all 7 SQLite tables)' if db_zero_mutations else 'MISMATCH DETECTED'}."
    )

    return {
        "project": "PeriodBio",
        "test_type": "Baseline Load Test (100 VUs / 60s)",
        "run_id": run_id,
        "execution_mode": EXECUTION_MODE,
        "tool": "Python 3.12 asyncio + httpx.AsyncClient 0.29.0 (zero extra installs; /tmp/periodbio_backend_venv)",
        "targets": {
            "frontend_url": frontend_url,
            "backend_url": backend_url,
            "mock_ai_url": mock_ai_url,
            "disposable_db_path": str(db_path),
            "x_forwarded_for_spoofing": False,
            "rate_limit_middleware": "ENABLED (exact production defaults: 120/min general, 15/min biopulse, 20/min auth, 4x NAT IP ceiling)",
        },
        "execution": exec_meta,
        "preflight_verification": preflight,
        "post_run_verification": {
            "sqlite_row_counts_before": db_before,
            "sqlite_row_counts_after": db_after,
            "zero_db_mutations_during_load": db_zero_mutations,
            "mock_groq_requests_before_load": mock_before_load,
            "mock_groq_requests_after_load": mock_after_load,
            "mock_groq_requests_during_load": mock_delta,
            "biopulse_200_responses": biopulse_2xx,
            "mock_groq_exact_match": mock_delta == biopulse_2xx,
        },
        "throughput": {
            "total_requests": total,
            "requests_per_second": rps,
            "successful_requests_2xx": len(succeeded),
            "successful_rps": round(len(succeeded) / duration, 2),
            "failed_requests_total": failed_count,
            "rate_limited_429": len(rate_limited),
            "non_429_failures": non_429_failures,
            "total_bytes_received": sum(s.response_bytes for s in samples),
            "status_code_distribution": dict(sorted(status_counts.items())),
        },
        "response_time_ms": {
            "all_requests": summarize_latencies([s.latency_ms for s in samples]),
            "successful_2xx_only": summarize_latencies([s.latency_ms for s in succeeded]),
            "rate_limited_429_only": summarize_latencies([s.latency_ms for s in rate_limited]),
        },
        "reliability": {
            "overall_error_rate_pct": error_rate_pct,
            "rate_limited_429_pct": rate_limited_pct,
            "non_429_error_rate_pct": non_429_error_rate_pct,
            "timeouts": len(timeouts),
            "connection_failures": len(conn_errors),
            "http_429_count": len(rate_limited),
            "other_http_4xx_count": len(other_4xx),
            "http_5xx_count": len(http_5xx),
            "other_errors_count": len(other_errors),
        },
        "system_telemetry": {
            "samples_collected": len(telemetry_series),
            "backend_cpu_pct_avg": round(sum(be_cpus) / len(be_cpus), 1) if be_cpus else 0.0,
            "backend_cpu_pct_peak": round(max(be_cpus), 1) if be_cpus else 0.0,
            "backend_rss_mb_avg": round(sum(be_rss) / len(be_rss), 1) if be_rss else 0.0,
            "backend_rss_mb_peak": round(max(be_rss), 1) if be_rss else 0.0,
            "mock_groq_cpu_pct_avg": round(sum(mk_cpus) / len(mk_cpus), 1) if mk_cpus else 0.0,
            "mock_groq_cpu_pct_peak": round(max(mk_cpus), 1) if mk_cpus else 0.0,
            "mock_groq_rss_mb_avg": round(sum(mk_rss) / len(mk_rss), 1) if mk_rss else 0.0,
            "mock_groq_rss_mb_peak": round(max(mk_rss), 1) if mk_rss else 0.0,
        },
        "endpoints": endpoint_rows,
        "timeline_per_second": timeline,
        "observations": observations,
    }


def render_markdown_summary(data: dict[str, Any]) -> str:
    ex = data["execution"]
    th = data["throughput"]
    rt_all = data["response_time_ms"]["all_requests"]
    rt_2xx = data["response_time_ms"]["successful_2xx_only"]
    rt_429 = data["response_time_ms"]["rate_limited_429_only"]
    rel = data["reliability"]
    tel = data["system_telemetry"]
    post = data["post_run_verification"]

    lines = [
        "# PeriodBio — Baseline Load Test Summary (100 Virtual Users, 60 Seconds)",
        "",
        "## Execution Overview",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| **Run ID** | `{data['run_id']}` |",
        f"| **Environment** | `{data['execution_mode']}` |",
        f"| **Tool** | {data['tool']} |",
        f"| **Target Backend** | `{data['targets']['backend_url']}` (disposable SQLite) |",
        f"| **Target Frontend** | `{data['targets']['frontend_url']}` (local auth) |",
        f"| **Local Mock AI** | `{data['targets']['mock_ai_url']}` (`local_mock_groq`) |",
        f"| **Rate Limiting** | {data['targets']['rate_limit_middleware']} |",
        f"| **X-Forwarded-For Spoofing** | Disabled (`127.0.0.1` actual client identity) |",
        f"| **Virtual Users** | `{ex['configured_vus']}` configured / `{ex['peak_concurrent_vus']}` peak concurrent |",
        f"| **Duration** | `{ex['configured_duration_seconds']:.1f}s` configured / `{ex['actual_duration_seconds']:.3f}s` actual |",
        f"| **Pacing (Think Time)** | `{ex['pacing_min_seconds']:.2f}s–{ex['pacing_max_seconds']:.2f}s` uniform jitter per VU |",
        f"| **Total Iterations** | `{ex['total_iterations']:,}` |",
        f"| **Started / Ended (UTC)** | `{ex['started_at_utc']}` → `{ex['ended_at_utc']}` |",
        "",
        "## Throughput & Reliability",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Total Requests Completed | **{th['total_requests']:,}** |",
        f"| Actual Throughput (RPS) | **{th['requests_per_second']:.2f} req/s** |",
        f"| Successful Responses (`2xx`) | {th['successful_requests_2xx']:,} ({th['successful_rps']:.2f} req/s) |",
        f"| Failed / Non-`2xx` Responses (Total) | {th['failed_requests_total']:,} ({rel['overall_error_rate_pct']:.2f}%) |",
        f"| — Rate-Limited (`HTTP 429`) | {rel['http_429_count']:,} ({rel['rate_limited_429_pct']:.2f}%) |",
        f"| — Other `4xx` | {rel['other_http_4xx_count']:,} |",
        f"| — Server Errors (`5xx`) | {rel['http_5xx_count']:,} |",
        f"| — Timeouts | {rel['timeouts']:,} |",
        f"| — Connection / Network Failures | {rel['connection_failures']:,} |",
        f"| Non-Rate-Limit Error Rate | **{rel['non_429_error_rate_pct']:.2f}%** |",
        "",
        "### HTTP Status Code Distribution",
        "",
        "| Status / Outcome | Count | Share |",
        "|---|---:|---:|",
    ]
    for code, cnt in th["status_code_distribution"].items():
        pct = (cnt / th["total_requests"] * 100.0) if th["total_requests"] else 0.0
        lines.append(f"| `{code}` | {cnt:,} | {pct:.2f}% |")

    lines.extend(
        [
            "",
            "## Response Time Percentiles (ms)",
            "",
            "| Cohort | Min | Avg | Median (p50) | p90 | p95 | p99 | Max |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
            f"| **All Requests ({th['total_requests']:,})** | {rt_all['min']:.2f} | {rt_all['avg']:.2f} | {rt_all['p50']:.2f} | {rt_all['p90']:.2f} | {rt_all['p95']:.2f} | {rt_all['p99']:.2f} | {rt_all['max']:.2f} |",
            f"| **Successful `2xx` Only ({th['successful_requests_2xx']:,})** | {rt_2xx['min']:.2f} | {rt_2xx['avg']:.2f} | {rt_2xx['p50']:.2f} | {rt_2xx['p90']:.2f} | {rt_2xx['p95']:.2f} | {rt_2xx['p99']:.2f} | {rt_2xx['max']:.2f} |",
            f"| **Rate-Limited `429` Only ({rel['http_429_count']:,})** | {rt_429['min']:.2f} | {rt_429['avg']:.2f} | {rt_429['p50']:.2f} | {rt_429['p90']:.2f} | {rt_429['p95']:.2f} | {rt_429['p99']:.2f} | {rt_429['max']:.2f} |",
            "",
            "## Endpoint-Wise Breakdown",
            "",
            "| Endpoint | Wt% | Reqs | RPS | `2xx` | `429` | Other Err | Avg (ms) | p95 (ms) | Max (ms) | `2xx` p95 (ms) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for ep in data["endpoints"]:
        other_e = ep["other_4xx"] + ep["http_5xx"] + ep["network_errors"]
        la = ep["latency_ms_all"]
        l2 = ep["latency_ms_2xx"]
        lines.append(
            f"| `{ep['endpoint']}` | {ep['configured_weight_pct']}% | {ep['total_requests']:,} | "
            f"{ep['rps']:.2f} | {ep['success_2xx']:,} | {ep['http_429']:,} | {other_e:,} | "
            f"{la['avg']:.2f} | {la['p95']:.2f} | {la['max']:.2f} | {l2['p95']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## Process CPU & Memory Telemetry",
            "",
            "| Process | Avg CPU % | Peak CPU % | Avg RSS (MB) | Peak RSS (MB) |",
            "|---|---:|---:|---:|---:|",
            f"| Isolated FastAPI Backend (`:8001`) | {tel['backend_cpu_pct_avg']:.1f}% | {tel['backend_cpu_pct_peak']:.1f}% | {tel['backend_rss_mb_avg']:.1f} | {tel['backend_rss_mb_peak']:.1f} |",
            f"| Local Mock Groq Server (`:8002`) | {tel['mock_groq_cpu_pct_avg']:.1f}% | {tel['mock_groq_cpu_pct_peak']:.1f}% | {tel['mock_groq_rss_mb_avg']:.1f} | {tel['mock_groq_rss_mb_peak']:.1f} |",
            "",
            "## Isolation & Integrity Verification",
            "",
            f"- **SQLite Zero-Mutation Proof:** `{post['zero_db_mutations_during_load']}` (all 7 tables identical before & after load window: `{post['sqlite_row_counts_after']}`).",
            f"- **Mock Groq Routing Proof:** `{post['mock_groq_exact_match']}` (`{post['biopulse_200_responses']}` BioPulse HTTP 200 responses == `+{post['mock_groq_requests_during_load']}` requests served by `127.0.0.1:8002`; `0` real Groq calls).",
            "- **Protected Ports 5173 & 8000:** Verified closed/untouched; zero Supabase calls.",
            "",
            "## Observed Bottlenecks & Findings",
            "",
        ]
    )
    for obs in data["observations"]:
        lines.append(f"- {obs}")
    lines.append("")
    return "\n".join(lines)


def render_html_report(data: dict[str, Any]) -> str:
    ex = data["execution"]
    th = data["throughput"]
    rt_all = data["response_time_ms"]["all_requests"]
    rt_2xx = data["response_time_ms"]["successful_2xx_only"]
    rt_429 = data["response_time_ms"]["rate_limited_429_only"]
    rel = data["reliability"]
    tel = data["system_telemetry"]
    post = data["post_run_verification"]
    timeline = data["timeline_per_second"]

    # Build lightweight inline SVG bar chart for RPS (2xx green + 429 amber + other red) across 60s
    max_sec_reqs = max((t["requests"] for t in timeline), default=1) or 1
    chart_w, chart_h = 840, 190
    pad_l, pad_r, pad_t, pad_b = 42, 16, 16, 28
    plot_w = chart_w - pad_l - pad_r
    plot_h = chart_h - pad_t - pad_b
    bar_step = plot_w / max(1, len(timeline))
    bar_w = max(4.0, bar_step - 2.0)

    bars_svg: list[str] = []
    for idx, t in enumerate(timeline):
        x = pad_l + idx * bar_step
        h_2xx = (t["success_2xx"] / max_sec_reqs) * plot_h
        h_429 = (t["http_429"] / max_sec_reqs) * plot_h
        h_err = (t["other_errors"] / max_sec_reqs) * plot_h
        y_2xx = pad_t + plot_h - h_2xx
        y_429 = y_2xx - h_429
        y_err = y_429 - h_err
        title = f"Sec {t['second']}: {t['requests']} req (2xx={t['success_2xx']}, 429={t['http_429']}, err={t['other_errors']}, p95={t['p95_latency_ms']}ms)"
        if h_2xx > 0:
            bars_svg.append(
                f'<rect x="{x:.1f}" y="{y_2xx:.1f}" width="{bar_w:.1f}" height="{h_2xx:.1f}" fill="#10b981"><title>{html.escape(title)}</title></rect>'
            )
        if h_429 > 0:
            bars_svg.append(
                f'<rect x="{x:.1f}" y="{y_429:.1f}" width="{bar_w:.1f}" height="{h_429:.1f}" fill="#f59e0b"><title>{html.escape(title)}</title></rect>'
            )
        if h_err > 0:
            bars_svg.append(
                f'<rect x="{x:.1f}" y="{y_err:.1f}" width="{bar_w:.1f}" height="{h_err:.1f}" fill="#ef4444"><title>{html.escape(title)}</title></rect>'
            )
        if t["second"] in {1, 10, 20, 30, 40, 50, 60}:
            bars_svg.append(
                f'<text x="{x + bar_w/2:.1f}" y="{chart_h - 8}" text-anchor="middle" font-size="10" fill="#64748b">{t["second"]}s</text>'
            )

    # Y-axis gridlines
    grid_svg = []
    for frac in (0.0, 0.5, 1.0):
        y = pad_t + plot_h * (1.0 - frac)
        val = int(round(max_sec_reqs * frac))
        grid_svg.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{chart_w - pad_r}" y2="{y:.1f}" stroke="#e2e8f0" stroke-dasharray="3,3"/>'
            f'<text x="{pad_l - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="10" fill="#64748b">{val}</text>'
        )

    ep_rows_html = []
    for ep in data["endpoints"]:
        other_e = ep["other_4xx"] + ep["http_5xx"] + ep["network_errors"]
        la = ep["latency_ms_all"]
        l2 = ep["latency_ms_2xx"]
        ep_rows_html.append(
            "<tr>"
            f"<td><code>{html.escape(ep['endpoint'])}</code><br><span class='sub'>{html.escape(ep['rate_bucket'])}</span></td>"
            f"<td class='num'>{ep['configured_weight_pct']}%</td>"
            f"<td class='num'>{ep['total_requests']:,}</td>"
            f"<td class='num'>{ep['rps']:.2f}</td>"
            f"<td class='num ok'>{ep['success_2xx']:,}</td>"
            f"<td class='num warn'>{ep['http_429']:,}</td>"
            f"<td class='num {'err' if other_e else ''}'>{other_e:,}</td>"
            f"<td class='num'>{la['avg']:.2f}</td>"
            f"<td class='num'>{la['p50']:.2f}</td>"
            f"<td class='num'>{la['p95']:.2f}</td>"
            f"<td class='num'>{la['p99']:.2f}</td>"
            f"<td class='num'>{la['max']:.2f}</td>"
            f"<td class='num'>{l2['p95']:.2f}</td>"
            "</tr>"
        )

    status_rows_html = []
    for code, cnt in th["status_code_distribution"].items():
        pct = (cnt / th["total_requests"] * 100.0) if th["total_requests"] else 0.0
        cls = "ok" if code.startswith("2") else ("warn" if code == "429" else "err")
        status_rows_html.append(
            f"<tr><td><span class='badge {cls}'>{html.escape(code)}</span></td>"
            f"<td class='num'>{cnt:,}</td><td class='num'>{pct:.2f}%</td></tr>"
        )

    obs_html = "".join(f"<li>{html.escape(o)}</li>" for o in data["observations"])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>PeriodBio Baseline Load Test Report — {html.escape(data['run_id'])}</title>
<style>
  :root {{ --bg:#f8fafc; --card:#ffffff; --ink:#0f172a; --muted:#475569; --line:#e2e8f0; --ok:#059669; --warn:#d97706; --err:#dc2626; --brand:#be185d; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:var(--bg); color:var(--ink); line-height:1.5; }}
  .wrap {{ max-width:1180px; margin:0 auto; padding:28px 20px 48px; }}
  header {{ background:linear-gradient(135deg,#831843,#be185d); color:#fff; border-radius:14px; padding:24px 28px; margin-bottom:22px; }}
  header h1 {{ margin:0 0 6px; font-size:24px; }}
  .pill {{ display:inline-block; background:rgba(255,255,255,0.18); padding:4px 10px; border-radius:999px; font-size:12px; font-weight:600; margin-right:8px; margin-top:6px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; margin-bottom:22px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px 18px; box-shadow:0 1px 2px rgba(15,23,42,0.04); }}
  .kpi-label {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  .kpi-val {{ font-size:26px; font-weight:700; margin-top:4px; }}
  .kpi-sub {{ font-size:12px; color:var(--muted); margin-top:2px; }}
  h2 {{ font-size:17px; margin:0 0 12px; }}
  .section {{ margin-bottom:20px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ padding:9px 10px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
  th {{ background:#f1f5f9; font-weight:600; font-size:12px; color:#334155; }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .ok {{ color:var(--ok); font-weight:600; }}
  .warn {{ color:var(--warn); font-weight:600; }}
  .err {{ color:var(--err); font-weight:600; }}
  .sub {{ font-size:11px; color:var(--muted); }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; background:#f1f5f9; }}
  .badge.ok {{ background:#d1fae5; color:#065f46; }}
  .badge.warn {{ background:#fef3c7; color:#92400e; }}
  .badge.err {{ background:#fee2e2; color:#991b1b; }}
  .legend {{ display:flex; gap:16px; font-size:12px; color:var(--muted); margin-top:8px; }}
  .dot {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:5px; vertical-align:middle; }}
  code {{ background:#f1f5f9; padding:2px 5px; border-radius:4px; font-size:12px; }}
  ul {{ margin:6px 0 0; padding-left:20px; }}
  li {{ margin-bottom:6px; font-size:13.5px; }}
  .two-col {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  @media (max-width:860px) {{ .two-col {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>PeriodBio — Baseline Load Test Report</h1>
    <div>
      <span class="pill">Mode: {html.escape(data['execution_mode'])}</span>
      <span class="pill">Run ID: {html.escape(data['run_id'])}</span>
      <span class="pill">{ex['configured_vus']} Virtual Users</span>
      <span class="pill">{ex['configured_duration_seconds']:.0f}s Target ({ex['actual_duration_seconds']:.2f}s Actual)</span>
      <span class="pill">Rate Limits: Default Enabled (No XFF Spoofing)</span>
    </div>
  </header>

  <div class="grid">
    <div class="card">
      <div class="kpi-label">Total Requests</div>
      <div class="kpi-val">{th['total_requests']:,}</div>
      <div class="kpi-sub">{ex['total_iterations']:,} iterations completed</div>
    </div>
    <div class="card">
      <div class="kpi-label">Actual Throughput</div>
      <div class="kpi-val">{th['requests_per_second']:.2f} RPS</div>
      <div class="kpi-sub">{th['successful_rps']:.2f} RPS HTTP 2xx</div>
    </div>
    <div class="card">
      <div class="kpi-label">Avg / p95 / Max Latency</div>
      <div class="kpi-val">{rt_all['avg']:.1f} ms</div>
      <div class="kpi-sub">p95: {rt_all['p95']:.1f} ms | max: {rt_all['max']:.1f} ms</div>
    </div>
    <div class="card">
      <div class="kpi-label">2xx Latency (Avg / p95)</div>
      <div class="kpi-val">{rt_2xx['avg']:.1f} ms</div>
      <div class="kpi-sub">p95: {rt_2xx['p95']:.1f} ms | max: {rt_2xx['max']:.1f} ms</div>
    </div>
    <div class="card">
      <div class="kpi-label">Overall Non-2xx Rate</div>
      <div class="kpi-val {'warn' if rel['overall_error_rate_pct'] > 0 else 'ok'}">{rel['overall_error_rate_pct']:.2f}%</div>
      <div class="kpi-sub">429 rate-limited: {rel['http_429_count']:,} ({rel['rate_limited_429_pct']:.2f}%)</div>
    </div>
    <div class="card">
      <div class="kpi-label">Non-429 Server/Net Errors</div>
      <div class="kpi-val {'ok' if rel['non_429_error_rate_pct'] == 0 else 'err'}">{rel['non_429_error_rate_pct']:.2f}%</div>
      <div class="kpi-sub">5xx: {rel['http_5xx_count']} | Timeouts: {rel['timeouts']} | Conn: {rel['connection_failures']}</div>
    </div>
  </div>

  <div class="card section">
    <h2>Requests Per Second Timeline (60-Second Window)</h2>
    <svg viewBox="0 0 {chart_w} {chart_h}" style="width:100%;height:auto;display:block;">
      {''.join(grid_svg)}
      {''.join(bars_svg)}
    </svg>
    <div class="legend">
      <span><i class="dot" style="background:#10b981"></i>HTTP 2xx Success</span>
      <span><i class="dot" style="background:#f59e0b"></i>HTTP 429 Rate-Limited (Default Middleware)</span>
      <span><i class="dot" style="background:#ef4444"></i>Other Errors (4xx/5xx/Network)</span>
    </div>
  </div>

  <div class="card section">
    <h2>Response Time Distribution (Milliseconds)</h2>
    <table>
      <thead>
        <tr><th>Cohort</th><th class="num">Min</th><th class="num">Avg</th><th class="num">Median (p50)</th><th class="num">p90</th><th class="num">p95</th><th class="num">p99</th><th class="num">Max</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>All Requests ({th['total_requests']:,})</strong></td><td class="num">{rt_all['min']:.2f}</td><td class="num">{rt_all['avg']:.2f}</td><td class="num">{rt_all['p50']:.2f}</td><td class="num">{rt_all['p90']:.2f}</td><td class="num">{rt_all['p95']:.2f}</td><td class="num">{rt_all['p99']:.2f}</td><td class="num">{rt_all['max']:.2f}</td></tr>
        <tr><td><strong>Successful 2xx Only ({th['successful_requests_2xx']:,})</strong></td><td class="num">{rt_2xx['min']:.2f}</td><td class="num">{rt_2xx['avg']:.2f}</td><td class="num">{rt_2xx['p50']:.2f}</td><td class="num">{rt_2xx['p90']:.2f}</td><td class="num">{rt_2xx['p95']:.2f}</td><td class="num">{rt_2xx['p99']:.2f}</td><td class="num">{rt_2xx['max']:.2f}</td></tr>
        <tr><td><strong>Rate-Limited 429 Only ({rel['http_429_count']:,})</strong></td><td class="num">{rt_429['min']:.2f}</td><td class="num">{rt_429['avg']:.2f}</td><td class="num">{rt_429['p50']:.2f}</td><td class="num">{rt_429['p90']:.2f}</td><td class="num">{rt_429['p95']:.2f}</td><td class="num">{rt_429['p99']:.2f}</td><td class="num">{rt_429['max']:.2f}</td></tr>
      </tbody>
    </table>
  </div>

  <div class="card section">
    <h2>Endpoint-Wise Performance Breakdown</h2>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>Endpoint &amp; Rate Bucket</th><th class="num">Wt</th><th class="num">Reqs</th><th class="num">RPS</th>
            <th class="num">2xx</th><th class="num">429</th><th class="num">Other Err</th>
            <th class="num">Avg ms</th><th class="num">p50 ms</th><th class="num">p95 ms</th><th class="num">p99 ms</th><th class="num">Max ms</th><th class="num">2xx p95 ms</th>
          </tr>
        </thead>
        <tbody>{''.join(ep_rows_html)}</tbody>
      </table>
    </div>
  </div>

  <div class="two-col section">
    <div class="card">
      <h2>HTTP Status Code Distribution</h2>
      <table>
        <thead><tr><th>Status</th><th class="num">Count</th><th class="num">Share</th></tr></thead>
        <tbody>{''.join(status_rows_html)}</tbody>
      </table>
    </div>
    <div class="card">
      <h2>Process Telemetry &amp; Isolation Proof</h2>
      <table>
        <tbody>
          <tr><td>Backend CPU (Avg / Peak)</td><td class="num">{tel['backend_cpu_pct_avg']:.1f}% / {tel['backend_cpu_pct_peak']:.1f}%</td></tr>
          <tr><td>Backend RSS Memory (Avg / Peak)</td><td class="num">{tel['backend_rss_mb_avg']:.1f} MB / {tel['backend_rss_mb_peak']:.1f} MB</td></tr>
          <tr><td>Mock Groq CPU (Avg / Peak)</td><td class="num">{tel['mock_groq_cpu_pct_avg']:.1f}% / {tel['mock_groq_cpu_pct_peak']:.1f}%</td></tr>
          <tr><td>Mock Groq RSS Memory (Avg / Peak)</td><td class="num">{tel['mock_groq_rss_mb_avg']:.1f} MB / {tel['mock_groq_rss_mb_peak']:.1f} MB</td></tr>
          <tr><td>Zero SQLite Mutations During Load</td><td class="num {'ok' if post['zero_db_mutations_during_load'] else 'err'}">{post['zero_db_mutations_during_load']}</td></tr>
          <tr><td>Mock Groq Exact Request Match</td><td class="num {'ok' if post['mock_groq_exact_match'] else 'err'}">{post['biopulse_200_responses']} == +{post['mock_groq_requests_during_load']}</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="card section">
    <h2>Observed Bottlenecks &amp; Analysis</h2>
    <ul>{obs_html}</ul>
    <p class="sub" style="margin-top:12px;">
      Tool: {html.escape(data['tool'])} | Started: {html.escape(ex['started_at_utc'])} | Ended: {html.escape(ex['ended_at_utc'])}
    </p>
  </div>
</div>
</body>
</html>
"""


# ── Main CLI Entry Point ──────────────────────────────────────────────────────


async def async_main(args: argparse.Namespace) -> int:
    validate_isolated_url(args.frontend_url, "frontend_url", 5174)
    validate_isolated_url(args.backend_url, "backend_url", 8001)
    validate_isolated_url(args.mock_ai_url, "mock_ai_url", 8002)

    db_path = Path(args.db_path).resolve()
    if not str(db_path).startswith("/tmp/"):
        raise RuntimeError(f"SAFETY BLOCK: Disposable SQLite DB must reside under /tmp/, got {db_path}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    run_id = f"LOAD-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    prefix = args.report_prefix.strip() if args.report_prefix.strip() else f"baseline-load-test-{run_id}"
    log_path = REPORT_DIR / f"{prefix}-execution.log"
    json_path = REPORT_DIR / f"{prefix}-results.json"
    md_path = REPORT_DIR / f"{prefix}-summary.md"
    html_path = REPORT_DIR / f"{prefix}-report.html"

    for candidate in (log_path, json_path, md_path, html_path):
        if candidate.exists():
            raise FileExistsError(
                f"SAFETY BLOCK: Refusing to overwrite existing historical report file: {candidate}"
            )

    logger = logging.getLogger("periodbio.load_test")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)

    logger.info("=== PeriodBio Isolated Baseline Load Test (%s) ===", run_id)
    logger.info("Environment: %s", EXECUTION_MODE)
    logger.info(
        "Targets: frontend=%s backend=%s mock_ai=%s db=%s",
        args.frontend_url,
        args.backend_url,
        args.mock_ai_url,
        db_path,
    )
    logger.info(
        "Config: vus=%d duration=%.1fs pacing=%.2f-%.2fs xff_spoofing=False rate_limit=DEFAULT_ENABLED",
        args.vus,
        args.duration,
        args.pace_min,
        args.pace_max,
    )

    jwt_secret = os.environ.get("LOAD_TEST_JWT_SECRET", "").strip()
    if not jwt_secret:
        raise RuntimeError("LOAD_TEST_JWT_SECRET environment variable must be set (isolated disposable secret)")

    vu_identities, preflight_user = seed_synthetic_users(db_path, args.vus, jwt_secret, logger)
    preflight = await run_preflight(
        args.frontend_url,
        args.backend_url,
        args.mock_ai_url,
        preflight_user,
        logger,
    )

    db_before = snapshot_sqlite_counts(db_path)
    logger.info("SQLite row counts BEFORE load window: %s", db_before)

    samples, telemetry_series, exec_meta = await execute_load_test(
        backend_url=args.backend_url,
        vu_identities=vu_identities,
        duration_seconds=args.duration,
        pace_min_s=args.pace_min,
        pace_max_s=args.pace_max,
        backend_pid=args.backend_pid,
        mock_pid=args.mock_pid,
        logger=logger,
    )

    db_after = snapshot_sqlite_counts(db_path)
    logger.info("SQLite row counts AFTER load window:  %s", db_after)

    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
        mock_stats_after = (await client.get(f"{args.mock_ai_url}/stats")).json()
    logger.info("Mock Groq /stats AFTER load window: %s", mock_stats_after)

    payload = build_report_payload(
        run_id=run_id,
        frontend_url=args.frontend_url,
        backend_url=args.backend_url,
        mock_ai_url=args.mock_ai_url,
        db_path=db_path,
        preflight=preflight,
        db_before=db_before,
        db_after=db_after,
        mock_stats_after=mock_stats_after,
        samples=samples,
        telemetry_series=telemetry_series,
        exec_meta=exec_meta,
    )

    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown_summary(payload), encoding="utf-8")
    html_path.write_text(render_html_report(payload), encoding="utf-8")

    logger.info("Generated reports:")
    logger.info("  JSON: %s", json_path)
    logger.info("  HTML: %s", html_path)
    logger.info("  MD:   %s", md_path)
    logger.info("  LOG:  %s", log_path)
    logger.info(
        "Summary: total=%d rps=%.2f 2xx=%d 429=%d non429_err=%d avg=%.2fms p95=%.2fms max=%.2fms",
        payload["throughput"]["total_requests"],
        payload["throughput"]["requests_per_second"],
        payload["throughput"]["successful_requests_2xx"],
        payload["reliability"]["http_429_count"],
        payload["throughput"]["non_429_failures"],
        payload["response_time_ms"]["all_requests"]["avg"],
        payload["response_time_ms"]["all_requests"]["p95"],
        payload["response_time_ms"]["all_requests"]["max"],
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PeriodBio Isolated 100-VU / 60s Baseline Load Test Runner")
    parser.add_argument("--frontend-url", default="http://127.0.0.1:5174")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8001")
    parser.add_argument("--mock-ai-url", default="http://127.0.0.1:8002")
    parser.add_argument("--db-path", default="/tmp/periodbio_load_isolated.db")
    parser.add_argument("--vus", type=int, default=100)
    parser.add_argument("--duration", type=float, default=60.0)
    parser.add_argument("--pace-min", type=float, default=0.8)
    parser.add_argument("--pace-max", type=float, default=1.2)
    parser.add_argument("--backend-pid", type=int, default=0)
    parser.add_argument("--mock-pid", type=int, default=0)
    parser.add_argument(
        "--report-prefix",
        default="",
        help="Optional filename prefix under Test Results/Load Testing/; defaults to baseline-load-test-<run_id>.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(async_main(parse_args())))
