"""Очистка текста LLM перед озвучкой."""

from __future__ import annotations

import re

_THINK_OPEN = "<" + "think" + ">"
_THINK_CLOSE = "<" + "/" + "think" + ">"
THINKING_RE = re.compile(
    _THINK_OPEN + r".*?" + _THINK_CLOSE,
    re.DOTALL | re.IGNORECASE,
)
FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
HEADING_RE = re.compile(r"^#{1,6}\s+", re.MULTILINE)
BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
ITALIC_RE = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)")
MULTISPACE_RE = re.compile(r"\s+")


def prepare_for_tts(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""

    cleaned = THINKING_RE.sub("", cleaned)
    cleaned = FENCED_CODE_RE.sub("", cleaned)
    cleaned = INLINE_CODE_RE.sub(r"\1", cleaned)
    cleaned = MARKDOWN_LINK_RE.sub(r"\1", cleaned)
    cleaned = HEADING_RE.sub("", cleaned)
    cleaned = BOLD_RE.sub(r"\1", cleaned)
    cleaned = ITALIC_RE.sub(r"\1", cleaned)
    cleaned = MULTISPACE_RE.sub(" ", cleaned).strip()
    return cleaned
