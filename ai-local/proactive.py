"""Проактивные сообщения ассистента."""

from __future__ import annotations

import queue
import random
import time

from settings import Settings

CHAT_PROMPTS = (
    "Пользователь давно молчит. Ты сама инициируешь разговор. "
    "Напиши короткое тёплое сообщение: спроси как дела, чем занят, нужна ли помощь. "
    "Одно-два предложения, по-русски.",
    "Пользователь некоторое время молчит. Сама начни дружелюбный диалог — "
    "прояви интерес, спроси что у него нового. Кратко, по-русски.",
    "Тишина в чате. Напиши пользователю первой: мягко напомни о себе и "
    "предложи помощь. Одно-два предложения, по-русски.",
)

VISION_PROMPT = (
    "Ты сама инициировала контакт с пользователем и посмотрела на его экран. "
    "Дружелюбно прокомментируй, чем он сейчас занят, и спроси, нужна ли помощь. "
    "Коротко, 2–3 предложения, по-русски."
)

ProactiveEvent = tuple[str, str | None]


class ProactiveManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._last_activity = time.monotonic()
        self._next_fire = self._schedule_next()
        self._queue: queue.Queue[ProactiveEvent] = queue.Queue()
        self._busy = False

    def _schedule_next(self) -> float:
        return time.monotonic() + random.uniform(
            self.settings.proactive_interval_min,
            self.settings.proactive_interval_max,
        )

    def mark_activity(self) -> None:
        self._last_activity = time.monotonic()
        self._next_fire = self._schedule_next()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy

    def is_busy(self) -> bool:
        return self._busy

    def tick(self) -> None:
        if not self.settings.proactive_enabled:
            return
        if self._busy:
            return

        now = time.monotonic()
        if now - self._last_activity < self.settings.proactive_idle_seconds:
            return
        if now < self._next_fire:
            return

        want_vision = (
            self.settings.vision_enabled
            and random.random() < self.settings.proactive_vision_chance
        )
        if want_vision:
            self._queue.put(("vision", VISION_PROMPT))
        else:
            self._queue.put(("chat", random.choice(CHAT_PROMPTS)))

        self._next_fire = self._schedule_next()
        self._last_activity = now

    def poll(self) -> ProactiveEvent | None:
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            return None
