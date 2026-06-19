"""Экспорт и импорт памяти в редактируемый Markdown."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from memory_store import ChatMessage, MemoryData, SessionRecord

_HEADER = """# Память ассистента

Файл обновляется автоматически при каждом сообщении и при выходе из чата.

**Редактирование:** можно править разделы «О пользователе» и «Прошлые сессии».
После правок в чате выполните: `memory reload`

**Команды:** `memory` · `memory file` · `memory reload` · `forget`

---

"""

_PROFILE_START = "## О пользователе\n\n"
_SESSIONS_START = "## Прошлые сессии\n\n"
_ARCHIVE_START = "## Архив диалогов\n\n"
_CURRENT_START = "## Текущая сессия\n\n"

_SESSION_HEADING_RE = re.compile(
    r"^###\s+(.+?)\s+·\s+id:([a-z0-9]+)\s*$",
    re.MULTILINE,
)


def _role_label(role: str) -> str:
    if role == "user":
        return "Пользователь"
    if role == "assistant":
        return "Ассистент"
    return role


def _format_ts(ts: str) -> str:
    return ts.replace("T", " ")[:19]


def _format_messages(messages: list[ChatMessage]) -> str:
    if not messages:
        return "_пока пусто_\n"
    lines: list[str] = []
    for msg in messages:
        lines.append(f"**{_role_label(msg.role)}** · {_format_ts(msg.ts)}")
        lines.append(msg.content)
        lines.append("")
    return "\n".join(lines)


def export_markdown(data: MemoryData, current_session: SessionRecord | None) -> str:
    parts = [_HEADER, _PROFILE_START]
    parts.append(data.user_profile.strip() or "_пока ничего не записано_\n")
    parts.append("\n---\n\n")
    parts.append(_SESSIONS_START)

    ended_sessions = [
        session
        for session in data.sessions
        if session.summary.strip() and session is not current_session
    ]
    if ended_sessions:
        for session in ended_sessions:
            date = session.started_at[:10]
            parts.append(f"### {date} · id:{session.id}\n\n")
            parts.append(session.summary.strip())
            parts.append("\n\n")
    else:
        parts.append("_пока нет завершённых сессий_\n\n")

    parts.append("---\n\n")
    parts.append(_ARCHIVE_START)

    archived: list[tuple[SessionRecord, list[ChatMessage]]] = [
        (item.session, item.messages) for item in data.archived_dialogs
    ]

    if archived:
        for session, messages in archived:
            date = session.started_at[:10]
            parts.append(f"### Сессия {session.id} · {date}\n\n")
            if session.summary.strip():
                parts.append(f"_Итог:_ {session.summary.strip()}\n\n")
            parts.append(_format_messages(messages))
            parts.append("---\n\n")
    else:
        parts.append("_архив пуст_\n\n")

    parts.append(_CURRENT_START)
    if current_session is None or not current_session.messages:
        parts.append("_нет активной переписки_\n")
    else:
        date = current_session.started_at[:10]
        parts.append(f"### {date} · id:{current_session.id}\n\n")
        parts.append(_format_messages(current_session.messages))

    return "".join(parts)


@dataclass
class MarkdownEdits:
    user_profile: str | None = None
    session_summaries: dict[str, str] | None = None


def _section(text: str, title: str) -> str:
    marker = f"## {title}"
    start = text.find(marker)
    if start < 0:
        return ""
    start = text.find("\n", start)
    if start < 0:
        return ""
    start += 1

    end = text.find("\n---\n", start)
    if end < 0:
        end = len(text)
    return text[start:end].strip()


def import_editable_sections(text: str) -> MarkdownEdits:
    profile_raw = _section(text, "О пользователе")
    if profile_raw in {"_пока ничего не записано_", ""}:
        profile = ""
    else:
        profile = profile_raw

    sessions_raw = _section(text, "Прошлые сессии")
    summaries: dict[str, str] = {}
    if sessions_raw and sessions_raw != "_пока нет завершённых сессий_":
        parts = re.split(r"(?=^###\s+)", sessions_raw, flags=re.MULTILINE)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            heading_match = _SESSION_HEADING_RE.match(part.split("\n", 1)[0])
            if not heading_match:
                continue
            session_id = heading_match.group(2)
            body = part.split("\n", 1)[1].strip() if "\n" in part else ""
            if body:
                summaries[session_id] = body

    return MarkdownEdits(user_profile=profile, session_summaries=summaries)


def apply_edits(data: MemoryData, edits: MarkdownEdits) -> None:
    if edits.user_profile is not None:
        data.user_profile = edits.user_profile.strip()

    if not edits.session_summaries:
        return

    for session in data.sessions:
        if session.id in edits.session_summaries:
            session.summary = edits.session_summaries[session.id].strip()

    for item in data.archived_dialogs:
        if item.session.id in edits.session_summaries:
            item.session.summary = edits.session_summaries[item.session.id].strip()


def write_markdown_file(
    data: MemoryData,
    current_session: SessionRecord | None,
    path: Path,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(export_markdown(data, current_session), encoding="utf-8")
