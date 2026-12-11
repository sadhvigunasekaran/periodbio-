"""Unit tests for SupabasePostgRESTRepository and JWKS verifier behavior."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import httpx
import pytest

from app.auth import AuthenticatedUser
from app.db.repository import SupabasePostgRESTRepository


@pytest.mark.asyncio
async def test_supabase_postgrest_repo_forwards_user_jwt_and_clears_null_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        captured.append(
            {
                "method": request.method,
                "url": str(request.url),
                "apikey": request.headers.get("apikey"),
                "authorization": request.headers.get("authorization"),
                "body": body,
            }
        )
        path = request.url.path
        if path.endswith("/profiles"):
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "u-123",
                        "full_name": "Test User",
                        "default_cycle_length": 28,
                        "default_period_length": 5,
                        "age_years": None,
                        "height_cm": None,
                        "weight_kg": None,
                    }
                ],
            )
        if path.endswith("/user_preferences"):
            return httpx.Response(
                200,
                json=[
                    {
                        "user_id": "u-123",
                        "dietary_preference": "indian_balanced",
                        "unit_system": "metric",
                        "show_scientific_disclaimers": True,
                        "cycle_reminders_enabled": False,
                    }
                ],
            )
        if path.endswith("/period_logs"):
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "p-1",
                        "user_id": "u-123",
                        "start_date": "2026-12-01",
                        "end_date": None,
                        "flow_intensity": "light",
                        "notes": None,
                    }
                ],
            )
        if path.endswith("/ai_messages"):
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "m-1",
                        "conversation_id": "c-1",
                        "user_id": "u-123",
                        "role": "user",
                        "content": "Hello",
                    }
                ],
            )
        return httpx.Response(200, json=[])

    real_async_client = httpx.AsyncClient

    def mock_client_factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", mock_client_factory)

    repo = SupabasePostgRESTRepository(
        supabase_url="https://example.supabase.co",
        publishable_key="sb_publishable_test_key",
    )
    user = AuthenticatedUser(user_id="u-123", email="u@example.invalid", access_token="user-jwt-token")

    # 1. Profile biometric clear sends explicit null values with user Bearer JWT (RLS-enforced)
    prof = await repo.update_profile(
        user, {"full_name": "Test User", "age_years": None, "height_cm": None, "weight_kg": None}
    )
    assert prof["age_years"] is None
    patch_prof = captured[0]
    assert patch_prof["method"] == "PATCH"
    assert patch_prof["apikey"] == "sb_publishable_test_key"
    assert patch_prof["authorization"] == "Bearer user-jwt-token"
    assert patch_prof["body"]["age_years"] is None

    # 2. Period update sends explicit null for cleared end_date & notes
    updated_p = await repo.update_period_log(
        user, "p-1", {"end_date": None, "flow_intensity": "light", "notes": None}
    )
    assert updated_p is not None
    assert updated_p["end_date"] is None
    period_patch = [c for c in captured if "/period_logs" in c["url"]][0]
    assert period_patch["body"] == {"end_date": None, "flow_intensity": "light", "notes": None}

    # 3. add_message inserts into ai_messages AND touches ai_conversations.updated_at
    await repo.add_message(user, "c-1", "user", "Hello")
    urls = [c["url"] for c in captured[-2:]]
    assert urls[0].endswith("/ai_messages")
    assert "/ai_conversations" in urls[1]
    assert captured[-1]["method"] == "PATCH"


def test_supabase_postgrest_repo_requires_credentials() -> None:
    with pytest.raises(RuntimeError):
        SupabasePostgRESTRepository(supabase_url="", publishable_key="")
