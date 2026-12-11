"""Pytest fixtures providing isolated test databases and signed test JWTs.

Never connects to live Supabase or touches local dev/legacy SQLite databases.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
import pytest_asyncio

from app.auth import JWTVerifier, get_jwt_verifier
from app.config import Settings, get_settings
from app.db.repository import SQLiteRepository, get_repository
from app.main import create_app

TEST_JWT_SECRET = "periodbio-isolated-unit-test-secret-key-32bytes"


def make_test_token(
    user_id: str,
    email: str = "user@example.com",
    role: str = "authenticated",
    expired: bool = False,
    secret: str = TEST_JWT_SECRET,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(hours=1)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        db_backend="sqlite",
        local_dev_db_path=tmp_path / "should_not_be_used_dev.db",
        test_db_path=tmp_path / "isolated_test.db",
        supabase_url="",
        supabase_publishable_key="",
        supabase_jwt_secret=TEST_JWT_SECRET,
        groq_api_key="",
        groq_model="openai/gpt-oss-120b",
    )


@pytest.fixture()
def test_repo(test_settings: Settings) -> SQLiteRepository:
    return SQLiteRepository(test_settings.active_sqlite_path)


@pytest_asyncio.fixture()
async def api_client(test_settings: Settings, test_repo: SQLiteRepository):
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_jwt_verifier] = lambda: JWTVerifier(test_settings)
    app.dependency_overrides[get_repository] = lambda: test_repo

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def auth_headers(user_id: str, email: str = "a@example.com") -> dict[str, str]:
    return {"Authorization": f"Bearer {make_test_token(user_id=user_id, email=email)}"}
