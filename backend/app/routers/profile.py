"""User profile and preferences endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import AuthenticatedUser, get_current_user
from app.db.repository import DataRepository, get_repository
from app.models.schemas import PreferencesUpdate, ProfileResponse, ProfileUpdate

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])


@router.get("", response_model=ProfileResponse)
async def get_profile(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> ProfileResponse:
    data = await repo.get_or_create_profile(user)
    return ProfileResponse(**data)


@router.put("", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> ProfileResponse:
    data = await repo.update_profile(user, payload.model_dump(exclude_unset=True))
    return ProfileResponse(**data)


@router.put("/preferences", response_model=ProfileResponse)
async def update_preferences(
    payload: PreferencesUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> ProfileResponse:
    data = await repo.update_preferences(user, payload.model_dump(exclude_none=True))
    return ProfileResponse(**data)
