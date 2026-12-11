"""BioPulse AI REST endpoints (daily insight, symptom advice, persistent chat)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.auth import AuthenticatedUser, get_current_user
from app.config import Settings, get_settings
from app.db.repository import DataRepository, get_repository
from app.domain.physiology_data import MEDICAL_DISCLAIMER
from app.models.schemas import (
    AIMessageSchema,
    BioPulseReplyResponse,
    ChatMessageRequest,
    ConversationDetailSchema,
    ConversationSummarySchema,
    SymptomAdviceRequest,
)
from app.routers._helpers import compute_user_cycle_status
from app.services.biopulse import (
    BioPulseService,
    build_chat_messages,
    build_daily_insight_messages,
    build_symptom_advice_messages,
)

router = APIRouter(prefix="/api/v1/biopulse", tags=["biopulse"])


def get_ai_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> BioPulseService:
    pool = getattr(request.app.state, "http_pool", None)
    http_client = pool.groq_client if pool is not None else None
    return BioPulseService(settings=settings, http_client=http_client)


@router.post("/daily-insight", response_model=BioPulseReplyResponse)
async def generate_daily_insight(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
    ai: BioPulseService = Depends(get_ai_service),
) -> BioPulseReplyResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    recent_symptoms = await repo.list_symptom_logs(user, limit=3)
    cycle_status = compute_user_cycle_status(profile, periods)
    diet = profile.get("preferences", {}).get("dietary_preference", "indian_balanced")

    messages = build_daily_insight_messages(
        status=cycle_status,
        dietary_preference=diet,
        recent_symptoms=recent_symptoms,
    )
    result = await ai.complete(messages, max_completion_tokens=1536)
    return BioPulseReplyResponse(
        ok=result.ok,
        reply=result.reply,
        model_used=result.model_used,
        finish_reason=result.finish_reason,
        fallback_used=result.fallback_used,
        error_code=result.error_code,
        disclaimer=MEDICAL_DISCLAIMER,
    )


@router.post("/symptom-advice", response_model=BioPulseReplyResponse)
async def generate_symptom_advice(
    payload: SymptomAdviceRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
    ai: BioPulseService = Depends(get_ai_service),
) -> BioPulseReplyResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    cycle_status = compute_user_cycle_status(profile, periods)
    diet = profile.get("preferences", {}).get("dietary_preference", "indian_balanced")

    messages = build_symptom_advice_messages(
        status=cycle_status,
        symptoms=payload.symptoms,
        mood=payload.mood,
        energy=payload.energy,
        dietary_preference=diet,
    )
    result = await ai.complete(messages, max_completion_tokens=2048)
    return BioPulseReplyResponse(
        ok=result.ok,
        reply=result.reply,
        model_used=result.model_used,
        finish_reason=result.finish_reason,
        fallback_used=result.fallback_used,
        error_code=result.error_code,
        disclaimer=MEDICAL_DISCLAIMER,
    )


@router.get("/conversations", response_model=list[ConversationSummarySchema])
async def list_conversations(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> list[ConversationSummarySchema]:
    rows = await repo.list_conversations(user)
    return [
        ConversationSummarySchema(
            id=str(r["id"]),
            title=r["title"],
            context_type=r["context_type"],
            updated_at=r.get("updated_at"),
        )
        for r in rows
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailSchema)
async def get_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> ConversationDetailSchema:
    conv = await repo.get_conversation(user, conversation_id)
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ConversationDetailSchema(
        id=str(conv["id"]),
        title=conv["title"],
        context_type=conv["context_type"],
        updated_at=conv.get("updated_at"),
        messages=[
            AIMessageSchema(
                id=str(m["id"]),
                role=m["role"],
                content=m["content"],
                model_used=m.get("model_used"),
                created_at=m.get("created_at"),
            )
            for m in conv.get("messages", [])
        ],
    )


@router.post("/chat", response_model=BioPulseReplyResponse)
async def send_chat_message(
    payload: ChatMessageRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
    ai: BioPulseService = Depends(get_ai_service),
) -> BioPulseReplyResponse:
    profile = await repo.get_or_create_profile(user)
    periods = await repo.list_period_logs(user)
    recent_symptoms = await repo.list_symptom_logs(user, limit=3)
    cycle_status = compute_user_cycle_status(profile, periods)
    diet = profile.get("preferences", {}).get("dietary_preference", "indian_balanced")

    history_messages: list[dict] = []
    conversation_id = payload.conversation_id
    if conversation_id:
        existing = await repo.get_conversation(user, conversation_id)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
            )
        history_messages = existing.get("messages", [])
    else:
        title = payload.message.strip()[:60] or "BioPulse Chat"
        created = await repo.create_conversation(user, title=title, context_type="chat")
        conversation_id = str(created["id"])

    cycle_snapshot = {
        "cycle_day": cycle_status.cycle_day,
        "phase_key": cycle_status.phase_key,
        "has_period_data": cycle_status.has_period_data,
    }
    await repo.add_message(
        user,
        conversation_id=conversation_id,
        role="user",
        content=payload.message.strip(),
        cycle_context=cycle_snapshot,
    )

    messages = build_chat_messages(
        status=cycle_status,
        user_message=payload.message,
        history_messages=history_messages,
        dietary_preference=diet,
        recent_symptoms=recent_symptoms,
    )
    result = await ai.complete(messages)

    if result.ok:
        await repo.add_message(
            user,
            conversation_id=conversation_id,
            role="assistant",
            content=result.reply,
            model_used=result.model_used,
            cycle_context=cycle_snapshot,
        )

    return BioPulseReplyResponse(
        ok=result.ok,
        reply=result.reply,
        model_used=result.model_used,
        finish_reason=result.finish_reason,
        fallback_used=result.fallback_used,
        error_code=result.error_code,
        conversation_id=conversation_id,
        disclaimer=MEDICAL_DISCLAIMER,
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: DataRepository = Depends(get_repository),
) -> None:
    deleted = await repo.delete_conversation(user, conversation_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
