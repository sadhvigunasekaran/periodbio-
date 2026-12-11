"""Local development authentication router (active only when DB_BACKEND=sqlite).

Preserves Project B's salted PBKDF2-HMAC-SHA256 (310,000 iterations) password
hashing and constant-time comparison, issuing HS256 JWTs compatible with the
same `JWTVerifier` used across all protected endpoints.

When `DB_BACKEND=supabase`, these endpoints return 400 so Supabase Auth remains
the single source of identity in cloud/production deployments.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db.repository import DataRepository, SQLiteRepository, get_repository

PASSWORD_ITERATIONS = 310_000
LOCAL_TOKEN_EXPIRY_DAYS = 14

router = APIRouter(prefix="/api/v1/auth", tags=["auth-local"])


class LocalRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    last_period_date: date | None = None
    cycle_length: int = Field(default=28, ge=21, le=45)
    period_length: int = Field(default=5, ge=2, le=10)

    @field_validator("last_period_date")
    @classmethod
    def not_in_future(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Last period start date cannot be in the future.")
        return value


class LocalLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class LocalAuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_ITERATIONS,
    ).hex()


def _issue_local_jwt(user_id: str, email: str, settings: Settings) -> str:
    secret = settings.supabase_jwt_secret.strip()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SUPABASE_JWT_SECRET must be set in backend .env for local JWT signing.",
        )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=LOCAL_TOKEN_EXPIRY_DAYS)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def _require_sqlite_repo(settings: Settings, repo: DataRepository) -> SQLiteRepository:
    if settings.db_backend != "sqlite" or not isinstance(repo, SQLiteRepository):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Local auth endpoints are disabled when DB_BACKEND=supabase. Use Supabase Auth.",
        )
    return repo


@router.post("/register", response_model=LocalAuthResponse, status_code=status.HTTP_201_CREATED)
async def register_local(
    payload: LocalRegisterRequest,
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> LocalAuthResponse:
    sqlite_repo = _require_sqlite_repo(settings, repo)
    email = payload.email.strip().lower()
    full_name = payload.full_name.strip()
    user_id = str(uuid.uuid4())
    salt = secrets.token_hex(16)
    pwd_hash = _hash_password(payload.password, salt)
    now = datetime.now(timezone.utc).isoformat()

    try:
        with sqlite_repo._connect() as conn:
            conn.execute(
                """
                INSERT INTO local_users (id, email, full_name, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, email, full_name, pwd_hash, salt, now),
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    token = _issue_local_jwt(user_id, email, settings)
    auth_user = AuthenticatedUser(user_id=user_id, email=email, access_token=token)
    await sqlite_repo.update_profile(
        auth_user,
        {
            "full_name": full_name,
            "default_cycle_length": payload.cycle_length,
            "default_period_length": payload.period_length,
        },
    )
    if payload.last_period_date is not None:
        await sqlite_repo.upsert_period_log(
            auth_user,
            {"start_date": payload.last_period_date, "flow_intensity": "moderate"},
        )

    return LocalAuthResponse(
        access_token=token,
        user_id=user_id,
        email=email,
        full_name=full_name,
    )


@router.post("/login", response_model=LocalAuthResponse)
async def login_local(
    payload: LocalLoginRequest,
    settings: Settings = Depends(get_settings),
    repo: DataRepository = Depends(get_repository),
) -> LocalAuthResponse:
    sqlite_repo = _require_sqlite_repo(settings, repo)
    email = payload.email.strip().lower()

    with sqlite_repo._connect() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, COALESCE(NULLIF(p.full_name, ''), u.full_name) AS full_name,
                   u.password_hash, u.salt
            FROM local_users u
            LEFT JOIN profiles p ON p.id = u.id
            WHERE u.email = ?
            """,
            (email,),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    candidate = _hash_password(payload.password, row["salt"])
    if not hmac.compare_digest(row["password_hash"], candidate):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = _issue_local_jwt(row["id"], row["email"], settings)
    return LocalAuthResponse(
        access_token=token,
        user_id=row["id"],
        email=row["email"],
        full_name=row["full_name"],
    )


@router.get("/me")
async def get_local_me(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> dict[str, str]:
    profile = await repo.get_or_create_profile(user)
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": profile["full_name"],
    }
