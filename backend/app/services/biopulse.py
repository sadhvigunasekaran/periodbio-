"""BioPulse AI service powered by Groq (`openai/gpt-oss-120b`).

Security & scientific integrity guarantees:
- GROQ_API_KEY is read ONLY on the backend via Settings; never exposed to clients.
- All prompts are constructed server-side from verified user cycle/symptom context
  (eliminating Project A's raw open-prompt proxy vulnerability).
- Preserves Project B's working model (`openai/gpt-oss-120b`), temperature (0.6),
  scientifically cautious guardrails, and graceful fallback behaviour on missing
  keys, timeouts, HTTP errors, or malformed upstream payloads.
- Adds genuine multi-turn conversation memory (sending recent history messages
  to Groq) and recent symptom-context enrichment.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.config import Settings
from app.domain.cycle_engine import CycleStatus
from app.domain.physiology_data import MEDICAL_DISCLAIMER

MAX_HISTORY_TURNS = 10


@dataclass(frozen=True)
class BioPulseResult:
    ok: bool
    reply: str
    model_used: str
    finish_reason: str | None = None
    fallback_used: bool = False
    error_code: str | None = None


def _base_system_prompt(
    status: CycleStatus,
    dietary_preference: str = "indian_balanced",
    recent_symptoms: list[dict[str, Any]] | None = None,
) -> str:
    phase = status.phase
    if status.has_period_data:
        cycle_summary = (
            f"Estimated cycle day {status.cycle_day} of a {status.effective_cycle_length}-day cycle "
            f"({phase.name} phase; regularity status: {status.history.regularity_status}). "
            f"Associated textbook hormones: {', '.join(phase.hormones)}."
        )
    else:
        cycle_summary = (
            "The user has not logged a period start date yet, so cycle day and phase are unknown."
        )

    symptom_summary = ""
    if recent_symptoms:
        latest = recent_symptoms[0]
        sym_list = ", ".join(latest.get("symptoms") or []) or "none listed"
        symptom_summary = (
            f" Most recent journal entry ({latest.get('log_date')}): symptoms=[{sym_list}], "
            f"mood={latest.get('mood')}/10, energy={latest.get('energy')}/10."
        )

    return (
        "You are BioPulse, a warm, scientifically careful women's cycle-health and nutrition "
        f"information assistant with expertise in Indian and balanced diets (user dietary preference: {dietary_preference}). "
        f"User context: {cycle_summary}{symptom_summary} "
        "Safety & epistemic rules: "
        "1) Treat cycle days and phases as estimates, never medical certainty or contraception advice. "
        "2) Never diagnose conditions, claim certainty about personal hormone levels, or claim food 'detoxes' hormones. "
        "3) Acknowledge individual variation across cycles. "
        "4) For severe, sudden, new, or persistent symptoms, advise consulting a qualified healthcare professional."
    )


def build_daily_insight_messages(
    status: CycleStatus,
    dietary_preference: str = "indian_balanced",
    recent_symptoms: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": _base_system_prompt(status, dietary_preference, recent_symptoms)},
        {
            "role": "user",
            "content": (
                "Write a warm, science-informed 3-sentence daily insight for today: "
                "1) briefly explain the general physiology associated with my estimated phase, "
                "2) suggest two practical Indian-friendly food choices (bold food names with **) and why they fit this phase, "
                "3) offer one practical, supportive wellbeing tip. Keep it concise without bullet lists."
            ),
        },
    ]


def build_symptom_advice_messages(
    status: CycleStatus,
    symptoms: list[str],
    mood: int,
    energy: int,
    dietary_preference: str = "indian_balanced",
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": _base_system_prompt(status, dietary_preference)},
        {
            "role": "user",
            "content": (
                f"Today I logged these symptoms: {', '.join(symptoms)}. "
                f"My mood is {mood}/10 and my energy is {energy}/10. "
                "Give concise, empathetic general wellness information: possible cycle-related context "
                "(without assuming hormones are definitely the cause), 2 practical food or self-care "
                "suggestions (bold food names with **), and one gentle action for today. Remind me to seek "
                "medical care if symptoms are severe, unusual, or persistent."
            ),
        },
    ]


def build_chat_messages(
    status: CycleStatus,
    user_message: str,
    history_messages: list[dict[str, Any]] | None = None,
    dietary_preference: str = "indian_balanced",
    recent_symptoms: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": _base_system_prompt(status, dietary_preference, recent_symptoms)}
    ]
    if history_messages:
        for item in history_messages[-MAX_HISTORY_TURNS:]:
            role = item.get("role")
            content = str(item.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message.strip()})
    return messages


class BioPulseService:
    """Async Groq client with clean error mapping and zero credential leakage."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http_client = http_client

    async def _post_completion(
        self,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self._http_client is not None:
            response = await self._http_client.post(
                self._settings.groq_url,
                headers=headers,
                json=payload,
                timeout=self._settings.groq_timeout_seconds,
            )
        else:
            async with httpx.AsyncClient(timeout=self._settings.groq_timeout_seconds) as client:
                response = await client.post(
                    self._settings.groq_url,
                    headers=headers,
                    json=payload,
                )
        response.raise_for_status()
        return response.json()

    async def complete(
        self,
        messages: list[dict[str, str]],
        max_completion_tokens: int | None = None,
        temperature: float = 0.6,
    ) -> BioPulseResult:
        model = self._settings.groq_model
        api_key = self._settings.groq_api_key.strip()
        if not api_key or "your_groq_api_key" in api_key.lower() or "paste" in api_key.lower():
            return BioPulseResult(
                ok=False,
                reply=(
                    "BioPulse AI is not connected yet. Configure GROQ_API_KEY in the backend .env "
                    "file to enable AI responses. All cycle tracking, calendar, nutrition, and symptom "
                    "journaling features continue working normally."
                ),
                model_used=model,
                finish_reason=None,
                fallback_used=True,
                error_code="API_KEY_NOT_CONFIGURED",
            )

        token_limit = max_completion_tokens or self._settings.groq_max_completion_tokens
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        def build_payload(req_messages: list[dict[str, str]], limit: int) -> dict[str, Any]:
            body: dict[str, Any] = {
                "model": model,
                "messages": req_messages,
                "max_completion_tokens": limit,
                "temperature": temperature,
            }
            # Reasoning models (e.g. openai/gpt-oss-120b) share completion budget
            # between internal reasoning and visible content; low reasoning effort
            # prevents internal chain-of-thought from starving visible output.
            if "gpt-oss" in model.lower() or "r1" in model.lower() or "qwen" in model.lower():
                body["reasoning_effort"] = self._settings.groq_reasoning_effort
            return body

        try:
            data = await self._post_completion(headers, build_payload(messages, token_limit))
            choice = data["choices"][0]
            finish_reason = choice.get("finish_reason")
            text = str(choice["message"].get("content") or "").strip()

            # If a reasoning model hit finish_reason="length" before finishing visible
            # content, recover automatically rather than returning a truncated sentence.
            if finish_reason == "length":
                retry_limit = min(8192, max(token_limit * 2, 2048))
                if not text:
                    retry_data = await self._post_completion(
                        headers, build_payload(messages, retry_limit)
                    )
                    retry_choice = retry_data["choices"][0]
                    finish_reason = retry_choice.get("finish_reason")
                    text = str(retry_choice["message"].get("content") or "").strip()
                else:
                    continuation_messages = [
                        *messages,
                        {"role": "assistant", "content": text},
                        {
                            "role": "user",
                            "content": (
                                "Continue directly from the exact point where your previous message "
                                "was cut off and finish the response cleanly. Do not repeat earlier text."
                            ),
                        },
                    ]
                    cont_data = await self._post_completion(
                        headers, build_payload(continuation_messages, retry_limit)
                    )
                    cont_choice = cont_data["choices"][0]
                    finish_reason = cont_choice.get("finish_reason")
                    cont_text = str(cont_choice["message"].get("content") or "").strip()
                    if cont_text:
                        no_space = text.endswith(("-", "\u2014", " ", "\n")) or cont_text.startswith(
                            ("-", ".", ",", ";", ":", "!", "?", ")", "\n")
                        )
                        joiner = "" if no_space else " "
                        text = f"{text}{joiner}{cont_text}".strip()

            if not text:
                raise ValueError("Empty completion content from Groq.")
            return BioPulseResult(
                ok=True,
                reply=text,
                model_used=model,
                finish_reason=finish_reason,
            )
        except httpx.TimeoutException:
            return BioPulseResult(
                ok=False,
                reply="BioPulse took too long to respond. Please try again in a moment.",
                model_used=model,
                fallback_used=True,
                error_code="UPSTREAM_TIMEOUT",
            )
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 429:
                msg = "BioPulse is temporarily rate-limited. Please wait a few seconds and retry."
                err_code = "UPSTREAM_RATE_LIMITED"
            elif code in {401, 403}:
                msg = "BioPulse authentication with the AI provider failed. Check the backend GROQ_API_KEY."
                err_code = "UPSTREAM_AUTH_ERROR"
            else:
                msg = "BioPulse encountered an upstream service error. Please try again shortly."
                err_code = f"UPSTREAM_HTTP_{code}"
            return BioPulseResult(
                ok=False,
                reply=msg,
                model_used=model,
                fallback_used=True,
                error_code=err_code,
            )
        except (httpx.RequestError, KeyError, IndexError, TypeError, ValueError):
            return BioPulseResult(
                ok=False,
                reply="BioPulse could not connect right now. Please check connectivity and try again.",
                model_used=model,
                fallback_used=True,
                error_code="UPSTREAM_CONNECTION_ERROR",
            )


def get_biopulse_service(settings: Settings) -> BioPulseService:
    return BioPulseService(settings=settings)


__all__ = [
    "BioPulseResult",
    "BioPulseService",
    "MEDICAL_DISCLAIMER",
    "build_chat_messages",
    "build_daily_insight_messages",
    "build_symptom_advice_messages",
    "get_biopulse_service",
]
