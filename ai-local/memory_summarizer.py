"""Суммаризация сессий для долгосрочной памяти."""

from __future__ import annotations

import re

from memory_store import MemoryStore, SessionRecord
from ollama_client import OllamaError, chat_once
from settings import Settings

_PROFILE_RE = re.compile(
    r"ПРОФИЛЬ:\s*(.*?)(?=\nСЕССИЯ:|\Z)",
    re.DOTALL | re.IGNORECASE,
)
_SESSION_RE = re.compile(r"СЕССИЯ:\s*(.*)\Z", re.DOTALL | re.IGNORECASE)


def _parse_summary_response(text: str, fallback_profile: str, dialog: str) -> tuple[str, str]:
    profile_match = _PROFILE_RE.search(text)
    session_match = _SESSION_RE.search(text)

    profile = profile_match.group(1).strip() if profile_match else ""
    summary = session_match.group(1).strip() if session_match else ""

    if not profile and not summary:
        profile = fallback_profile
        summary = text.strip() or dialog[:300]

    return profile, summary


def summarize_session(
    settings: Settings,
    memory: MemoryStore,
    session: SessionRecord,
) -> tuple[str, str]:
    dialog = memory.format_session_dialog(session)
    if not dialog.strip():
        return memory.data.user_profile, ""

    prompt = (
        "Ты система долгосрочной памяти ассистента. Проанализируй диалог и обнови память.\n\n"
        f"Уже известно о пользователе:\n{memory.data.user_profile.strip() or 'ничего'}\n\n"
        f"Диалог:\n{dialog}\n\n"
        "Ответь строго в формате:\n"
        "ПРОФИЛЬ:\n"
        "(только факты о ПОЛЬЗОВАТЕЛЕ — человеке: его имя, интересы, предпочтения; "
        "не путай с именем ассистента; если пользователь назвал ассистента — "
        "запиши это отдельной строкой «Имя ассистента: …»)\n"
        "СЕССИЯ:\n"
        "(1-3 предложения: о чём говорили в этом разговоре)"
    )

    response = chat_once(
        settings.host,
        settings.model,
        [{"role": "user", "content": prompt}],
        think=False,
        keep_alive=settings.keep_alive,
    )
    return _parse_summary_response(response, memory.data.user_profile, dialog)


def finalize_session(
    settings: Settings,
    memory: MemoryStore,
    session: SessionRecord,
) -> None:
    if not session.messages:
        session.ended_at = session.ended_at or session.started_at
        session.messages.clear()
        memory.save()
        return

    try:
        profile, summary = summarize_session(settings, memory, session)
    except OllamaError:
        summary = memory.format_session_dialog(session)[:400]
        profile = memory.data.user_profile

    memory.apply_summary(session, profile, summary)
