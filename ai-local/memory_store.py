"""Долгосрочная память между сессиями чата."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

MEMORY_DIR = Path(__file__).with_name("memory")
STORE_PATH = MEMORY_DIR / "store.json"
MEMORY_MD_PATH = MEMORY_DIR / "memory.md"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ChatMessage:
    role: str
    content: str
    ts: str


@dataclass
class SessionRecord:
    id: str
    started_at: str
    ended_at: str | None = None
    summary: str = ""
    messages: list[ChatMessage] = field(default_factory=list)


@dataclass
class ArchivedDialog:
    session: SessionRecord
    messages: list[ChatMessage] = field(default_factory=list)


@dataclass
class MemoryData:
    user_profile: str = ""
    sessions: list[SessionRecord] = field(default_factory=list)
    archived_dialogs: list[ArchivedDialog] = field(default_factory=list)


class MemoryStore:
    def __init__(self, data: MemoryData | None = None) -> None:
        self.data = data or MemoryData()
        self.current_session: SessionRecord | None = None

    @classmethod
    def load(cls) -> MemoryStore:
        if not STORE_PATH.exists():
            return cls()
        raw = json.loads(STORE_PATH.read_text(encoding="utf-8"))
        sessions = [
            SessionRecord(
                id=item["id"],
                started_at=item["started_at"],
                ended_at=item.get("ended_at"),
                summary=item.get("summary", ""),
                messages=[
                    ChatMessage(**msg) for msg in item.get("messages", [])
                ],
            )
            for item in raw.get("sessions", [])
        ]
        archived_dialogs = []
        for item in raw.get("archived_dialogs", []):
            session = SessionRecord(
                id=item["id"],
                started_at=item["started_at"],
                ended_at=item.get("ended_at"),
                summary=item.get("summary", ""),
                messages=[],
            )
            messages = [ChatMessage(**msg) for msg in item.get("messages", [])]
            archived_dialogs.append(ArchivedDialog(session=session, messages=messages))

        return cls(
            MemoryData(
                user_profile=raw.get("user_profile", ""),
                sessions=sessions,
                archived_dialogs=archived_dialogs,
            )
        )

    def _export_markdown(self) -> None:
        from memory_markdown import write_markdown_file

        write_markdown_file(self.data, self.current_session, MEMORY_MD_PATH)

    def save(self) -> None:
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        archived_payload = [
            {
                "id": item.session.id,
                "started_at": item.session.started_at,
                "ended_at": item.session.ended_at,
                "summary": item.session.summary,
                "messages": [asdict(msg) for msg in item.messages],
            }
            for item in self.data.archived_dialogs
        ]
        payload = {
            "user_profile": self.data.user_profile,
            "sessions": [asdict(session) for session in self.data.sessions],
            "archived_dialogs": archived_payload,
        }
        STORE_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        self._export_markdown()

    def reload_from_markdown(self) -> bool:
        if not MEMORY_MD_PATH.exists():
            return False
        from memory_markdown import apply_edits, import_editable_sections

        text = MEMORY_MD_PATH.read_text(encoding="utf-8")
        edits = import_editable_sections(text)
        apply_edits(self.data, edits)
        self.save()
        return True

    def pending_session(self) -> SessionRecord | None:
        if not self.data.sessions:
            return None
        last = self.data.sessions[-1]
        if last.ended_at is None and last.messages:
            return last
        return None

    def start_session(self) -> SessionRecord:
        if self.current_session is not None:
            return self.current_session

        if self.data.sessions:
            last = self.data.sessions[-1]
            if last.ended_at is None and not last.messages:
                self.current_session = last
                return last

        session = SessionRecord(id=uuid4().hex[:8], started_at=_now_iso())
        self.data.sessions.append(session)
        self.current_session = session
        self.save()
        return session

    def add_message(self, role: str, content: str) -> None:
        if self.current_session is None:
            self.start_session()
        assert self.current_session is not None
        self.current_session.messages.append(
            ChatMessage(role=role, content=content, ts=_now_iso())
        )
        self.save()

    def current_history(self) -> list[dict[str, str]]:
        if self.current_session is None:
            return []
        return [
            {"role": msg.role, "content": msg.content}
            for msg in self.current_session.messages
        ]

    def clear_current_session(self) -> None:
        if self.current_session is None:
            return
        self.current_session.messages.clear()
        self.save()

    def clear_all(self) -> None:
        self.data = MemoryData()
        self.current_session = None
        self.save()

    def apply_summary(self, session: SessionRecord, profile: str, summary: str) -> None:
        if profile.strip():
            self.data.user_profile = profile.strip()
        session.summary = summary.strip()
        session.ended_at = _now_iso()
        if session.messages:
            self.data.archived_dialogs.append(
                ArchivedDialog(
                    session=SessionRecord(
                        id=session.id,
                        started_at=session.started_at,
                        ended_at=session.ended_at,
                        summary=session.summary,
                        messages=[],
                    ),
                    messages=list(session.messages),
                )
            )
        session.messages.clear()
        if self.current_session is session:
            self.current_session = None
        self.save()

    def context_for_prompt(self, max_sessions: int = 8) -> str:
        parts: list[str] = []
        if self.data.user_profile.strip():
            parts.append(
                "## Что ты знаешь о пользователе\n"
                f"{self.data.user_profile.strip()}"
            )

        summaries: list[str] = []
        for session in self.data.sessions:
            if session is self.current_session:
                continue
            if not session.summary.strip():
                continue
            date = session.started_at[:10]
            summaries.append(f"- {date}: {session.summary.strip()}")

        if summaries:
            parts.append(
                "## Прошлые разговоры\n" + "\n".join(summaries[-max_sessions:])
            )

        if parts:
            parts.append(
                "Используй эту память, когда пользователь спрашивает о прошлых сессиях "
                "или о себе. Раздел «о пользователе» — это про человека, не про тебя. "
                "Не выдумывай факты, которых нет в памяти."
            )
        return "\n\n".join(parts)

    def format_session_dialog(self, session: SessionRecord) -> str:
        lines: list[str] = []
        for msg in session.messages:
            if msg.role == "user":
                label = "Пользователь"
            elif msg.role == "assistant":
                label = "Ассистент"
            else:
                label = msg.role
            lines.append(f"{label}: {msg.content}")
        return "\n".join(lines)

    def show(self) -> str:
        lines = ["Память ассистента:\n"]
        lines.append(f"Файл: {MEMORY_MD_PATH}\n")
        if self.data.user_profile.strip():
            lines.append("О пользователе:")
            lines.append(self.data.user_profile.strip())
        else:
            lines.append("О пользователе: пока ничего не сохранено.")

        past = [
            session
            for session in self.data.sessions
            if session.summary.strip() and session is not self.current_session
        ]
        if past:
            lines.append("\nПрошлые сессии:")
            for session in past[-8:]:
                lines.append(f"  [{session.started_at[:10]}] {session.summary.strip()}")
        else:
            lines.append("\nПрошлые сессии: пока нет.")

        if self.data.archived_dialogs:
            total = sum(len(item.messages) for item in self.data.archived_dialogs)
            lines.append(f"\nАрхив диалогов: {len(self.data.archived_dialogs)} сессий, {total} сообщений")

        if self.current_session and self.current_session.messages:
            lines.append(
                f"\nТекущая сессия: {len(self.current_session.messages)} сообщений"
            )
        lines.append("\nРедактирование: откройте memory.md, затем `memory reload`\n")
        return "\n".join(lines) + "\n"

    @property
    def markdown_path(self) -> Path:
        return MEMORY_MD_PATH
