"""Определение запросов на просмотр экрана."""

from __future__ import annotations

import re

VISION_COMMANDS = {"see", "скрин", "экран", "screen", "screenshot"}

VISION_PHRASES = (
    "что ты видишь",
    "что видишь",
    "ты видишь",
    "посмотри на экран",
    "посмотри экран",
    "посмотри на мой экран",
    "что на экране",
    "что у меня на экране",
    "что сейчас на экране",
    "опиши экран",
    "опиши что на экране",
    "сделай скрин",
    "сделай скриншот",
    "посмотри что я делаю",
    "что я делаю",
    "прокомментируй экран",
    "прокомментируй что видишь",
    "what do you see",
    "look at my screen",
    "what's on my screen",
    "whats on my screen",
    "take a screenshot",
)

AUTO_VISION_PHRASES = (
    "прокомментируй",
    "что думаешь",
    "как тебе",
    "что скажешь",
    "посмотри",
    "глянь",
    "оцени",
)


def _normalize(text: str) -> str:
    cleaned = text.lower().strip()
    cleaned = re.sub(r">+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip(" ?!.,")


def wants_vision(text: str, *, auto: bool = False) -> bool:
    normalized = _normalize(text)
    if not normalized:
        return False

    if normalized in VISION_COMMANDS:
        return True

    if normalized.startswith("see ") or normalized.startswith("скрин "):
        return True

    for phrase in VISION_PHRASES:
        if phrase in normalized:
            return True

    if auto:
        for phrase in AUTO_VISION_PHRASES:
            if phrase in normalized:
                return True

    return False


def vision_prompt(text: str) -> str:
    normalized = _normalize(text)
    if normalized in VISION_COMMANDS or normalized.startswith(("see ", "скрин ")):
        return (
            "Посмотри на скриншот моего экрана и кратко опиши, что я сейчас делаю. "
            "Отвечай по-русски."
        )
    if normalized:
        return (
            f"{text.strip()}\n\n"
            "К сообщению приложен актуальный скриншот экрана пользователя. "
            "Ты МОЖЕШЬ видеть его — опиши, что на экране, и ответь на вопрос. "
            "Не говори, что не видишь экран."
        )
    return (
        "Посмотри на скриншот моего экрана и кратко прокомментируй, что я сейчас делаю. "
        "Отвечай по-русски."
    )
