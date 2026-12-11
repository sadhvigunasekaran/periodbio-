"""Supabase-compatible JWT authentication & user-identity extraction.

Security rules enforced:
- Authorization relies ONLY on verified JWT `sub` claim (user UUID).
- `user_metadata` is NEVER used for authorization decisions.
- Supports both Supabase JWKS (asymmetric ES256/RS256) and HS256 secret
  verification (used for legacy Supabase projects and isolated unit tests).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import threading
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient

from app.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str
    access_token: str


class JWTVerifier:
    """Verifies Supabase Access Tokens via JWKS or configured HS256 secret."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._jwks_lock = threading.Lock()
        self._jwks_client: PyJWKClient | None = None
        if settings.supabase_url:
            jwks_url = settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
            self._jwks_client = PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)

    def verify(self, token: str) -> AuthenticatedUser:
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing bearer access token.",
            )

        try:
            header = jwt.get_unverified_header(token)
            alg = str(header.get("alg", ""))
        except InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed authentication token.",
            ) from exc

        payload: dict[str, Any]
        try:
            if alg == "HS256":
                if not self._settings.supabase_jwt_secret:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="HS256 JWT verification is not configured.",
                    )
                payload = jwt.decode(
                    token,
                    self._settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    options={"verify_aud": False},
                )
            elif alg in {"ES256", "RS256"} and self._jwks_client is not None:
                with self._jwks_lock:
                    signing_key = self._jwks_client.get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    options={"verify_aud": False},
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Unsupported or unconfigured token signing algorithm.",
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
            ) from exc

        user_id = payload.get("sub")
        if not isinstance(user_id, str) or not user_id.strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token missing subject identifier.",
            )

        # Reject anon/non-authenticated role claims if present
        role = payload.get("role")
        if role is not None and role not in {"authenticated", "service_role"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Authenticated user session required.",
            )

        email = str(payload.get("email") or "")
        return AuthenticatedUser(user_id=user_id.strip(), email=email, access_token=token)


@lru_cache(maxsize=8)
def _cached_verifier(supabase_url: str, supabase_jwt_secret: str) -> JWTVerifier:
    cfg = Settings(
        supabase_url=supabase_url,
        supabase_jwt_secret=supabase_jwt_secret,
    )
    return JWTVerifier(cfg)


def get_jwt_verifier(settings: Settings = Depends(get_settings)) -> JWTVerifier:
    return _cached_verifier(settings.supabase_url, settings.supabase_jwt_secret)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    verifier: JWTVerifier = Depends(get_jwt_verifier),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header with Bearer token required.",
        )
    return verifier.verify(credentials.credentials)
