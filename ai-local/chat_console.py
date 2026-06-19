#!/usr/bin/env python3
"""Консольный чат с Ollama и озвучкой ответов через Silero TTS."""

from __future__ import annotations

import importlib.util
import sys
import threading
from pathlib import Path

AI_LOCAL_DIR = Path(__file__).resolve().parent
TTS_DIR = AI_LOCAL_DIR.parent / "tts"

if str(AI_LOCAL_DIR) not in sys.path:
    sys.path.insert(0, str(AI_LOCAL_DIR))

from console_io import sanitize_input  # noqa: E402
from console_input import _WAITING, poll_input, start_input_thread  # noqa: E402
from memory_store import MemoryStore  # noqa: E402
from memory_summarizer import finalize_session  # noqa: E402
from ollama_client import (  # noqa: E402
    OllamaError,
    chat_stream,
    check_ollama,
    ensure_model,
    warmup_model,
)
from proactive import ProactiveManager  # noqa: E402
from screen_capture import ScreenCaptureError, capture_screen_base64  # noqa: E402
from settings import Settings  # noqa: E402
from text_clean import prepare_for_tts  # noqa: E402
from vision_triggers import vision_prompt, wants_vision  # noqa: E402

sys.path.insert(0, str(TTS_DIR))

from engine import SPEAKERS, preload_model, resolve_speaker, speak  # noqa: E402

_tts_spec = importlib.util.spec_from_file_location("tts_settings", TTS_DIR / "settings.py")
_tts_mod = importlib.util.module_from_spec(_tts_spec)
assert _tts_spec.loader is not None
sys.modules["tts_settings"] = _tts_mod
_tts_spec.loader.exec_module(_tts_mod)
TtsSettings = _tts_mod.Settings

_tts_lock = threading.Lock()


def print_help(settings: Settings, tts_settings: TtsSettings) -> None:
    voice = tts_settings.speaker
    voice_label = SPEAKERS.get(voice, voice)
    speak_state = "вкл" if settings.speak_responses else "выкл"
    memory_state = "вкл" if settings.memory_enabled else "выкл"
    vision_state = "вкл" if settings.vision_enabled else "выкл"
    proactive_state = "вкл" if settings.proactive_enabled else "выкл"
    print("AI Local — чат с Ollama + озвучка")
    print(
        f"Модель: {settings.model} | Голос: {voice} ({voice_label}) | "
        f"Озвучка: {speak_state} | Память: {memory_state} | Экран: {vision_state} | "
        f"Инициатива: {proactive_state}"
    )
    print("Текст + Enter = сообщение ассистенту")
    print("see / скрин | memory / memory file / memory reload | proactive on/off | help | exit")
    print("Фразы: «что ты видишь», «посмотри экран» | ассистент сама пишет, если вы молчите\n")


def build_system_prompt(settings: Settings, memory: MemoryStore) -> str:
    parts = [settings.system_prompt.strip()]
    if settings.memory_enabled:
        context = memory.context_for_prompt(settings.memory_max_sessions)
        if context:
            parts.append(context)
    return "\n\n".join(parts)


def build_messages(
    settings: Settings,
    memory: MemoryStore,
) -> list[dict[str, object]]:
    messages: list[dict[str, object]] = [
        {"role": "system", "content": build_system_prompt(settings, memory)},
    ]
    messages.extend(memory.current_history())
    return messages


def _attach_vision_message(
    messages: list[dict[str, object]],
    user_text: str,
    images: list[str],
) -> None:
    messages[-1] = {
        "role": "user",
        "content": vision_prompt(user_text),
        "images": images,
    }


def capture_screen(settings: Settings) -> list[str]:
    image_b64 = capture_screen_base64(max_width=settings.vision_max_width)
    return [image_b64]


def stream_assistant_turn(
    settings: Settings,
    memory: MemoryStore,
    internal_prompt: str,
    *,
    images: list[str] | None = None,
    memory_user_note: str = "[инициатива ассистента]",
) -> str:
    messages = build_messages(settings, memory)
    if images:
        messages.append({
            "role": "user",
            "content": internal_prompt,
            "images": images,
        })
    else:
        messages.append({"role": "user", "content": internal_prompt})

    print("Ассистент: ", end="", flush=True)
    try:
        parts = _stream_with_spinner(settings, messages)
    except OllamaError as exc:
        print(f"\n{exc}\n")
        return ""

    reply = "".join(parts).strip()
    print("\n")
    if reply:
        memory.add_message("user", memory_user_note)
        memory.add_message("assistant", reply)
    return reply


def stream_reply(
    settings: Settings,
    memory: MemoryStore,
    user_text: str,
    *,
    images: list[str] | None = None,
) -> str:
    stored_text = f"{user_text} [скриншот экрана]" if images else user_text
    memory.add_message("user", stored_text)
    messages = build_messages(settings, memory)
    if images:
        _attach_vision_message(messages, user_text, images)

    print("\nАссистент: ", end="", flush=True)
    try:
        parts = _stream_with_spinner(settings, messages)
    except OllamaError as exc:
        if memory.current_session and memory.current_session.messages:
            memory.current_session.messages.pop()
            memory.save()
        print(f"\n{exc}\n")
        return ""

    reply = "".join(parts).strip()
    print("\n")
    if reply:
        memory.add_message("assistant", reply)
    elif memory.current_session and memory.current_session.messages:
        memory.current_session.messages.pop()
        memory.save()
    return reply


def handle_user_message(
    settings: Settings,
    memory: MemoryStore,
    user_text: str,
) -> str:
    use_vision = settings.vision_enabled and wants_vision(
        user_text,
        auto=settings.vision_auto,
    )
    images = None
    if use_vision:
        print("Делаю скриншот экрана…")
        try:
            images = capture_screen(settings)
        except ScreenCaptureError as exc:
            print(f"{exc}\n")
            return ""

    return stream_reply(settings, memory, user_text, images=images)


def handle_proactive(
    settings: Settings,
    memory: MemoryStore,
    tts_settings: TtsSettings,
    event: tuple[str, str | None],
) -> None:
    kind, prompt = event
    if not prompt:
        return

    images = None
    if kind == "vision":
        print("\n── ассистент смотрит на экран ──")
        print("Делаю скриншот…")
        try:
            images = capture_screen(settings)
        except ScreenCaptureError as exc:
            print(f"{exc}\n")
            return
        reply = stream_assistant_turn(
            settings,
            memory,
            prompt,
            images=images,
            memory_user_note="[ассистент посмотрела экран]",
        )
    else:
        print("\n── ассистент сама написала ──")
        reply = stream_assistant_turn(settings, memory, prompt)

    if reply and settings.speak_responses:
        spoken = prepare_for_tts(reply)
        if spoken:
            speak_async(spoken, tts_settings, settings)


def maybe_speak_reply(
    settings: Settings,
    tts_settings: TtsSettings,
    reply: str,
) -> None:
    if settings.speak_responses:
        spoken = prepare_for_tts(reply)
        if spoken:
            speak_async(spoken, tts_settings, settings)


def _stream_with_spinner(
    settings: Settings,
    messages: list[dict[str, object]],
) -> list[str]:
    parts: list[str] = []
    done = threading.Event()
    got_token = threading.Event()

    def spinner() -> None:
        frames = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
        index = 0
        while not done.wait(0.12):
            if got_token.is_set():
                break
            print(f"\r   думаю… {frames[index % len(frames)]} ", end="", flush=True)
            index += 1

    worker = threading.Thread(target=spinner, daemon=True)
    worker.start()

    try:
        for token in chat_stream(
            settings.host,
            settings.model,
            messages,
            think=settings.think,
            keep_alive=settings.keep_alive,
        ):
            if not got_token.is_set():
                got_token.set()
                print("\r" + " " * 20 + "\r", end="", flush=True)
            print(token, end="", flush=True)
            parts.append(token)
    finally:
        done.set()
        worker.join(timeout=0.2)
        if not got_token.is_set():
            print("\r" + " " * 20 + "\r", end="", flush=True)

    return parts


def speak_async(
    text: str,
    tts_settings: TtsSettings,
    settings: Settings | None = None,
) -> None:
    def _run() -> None:
        with _tts_lock:
            try:
                speak(text, tts_settings)
            except Exception as exc:
                print(f"Ошибка TTS: {exc}\n")
                return
        if settings is not None:
            try:
                warmup_model(
                    settings.host,
                    settings.model,
                    think=settings.think,
                    keep_alive=settings.keep_alive,
                )
            except OllamaError:
                pass

    threading.Thread(target=_run, daemon=True).start()


def prepare_runtime(settings: Settings) -> None:
    print("Подготовка: загрузка Silero TTS…")
    preload_model()
    print("Подготовка: прогрев модели Ollama…")
    warmup_model(
        settings.host,
        settings.model,
        think=settings.think,
        keep_alive=settings.keep_alive,
    )
    print("Готово.\n")


def bootstrap_memory(settings: Settings, memory: MemoryStore) -> None:
    if not settings.memory_enabled:
        return

    pending = memory.pending_session()
    if pending is not None:
        print("Найдена незавершённая сессия — сохраняю в память…")
        finalize_session(settings, memory, pending)

    if memory.data.user_profile or any(s.summary for s in memory.data.sessions):
        print("Загружена память из прошлых сессий.\n")


def shutdown_memory(settings: Settings, memory: MemoryStore) -> None:
    if not settings.memory_enabled:
        return
    if memory.current_session is None:
        return
    if not memory.current_session.messages:
        if memory.data.sessions and memory.data.sessions[-1] is memory.current_session:
            memory.data.sessions.pop()
        memory.current_session = None
        memory.save()
        return
    print("Сохраняю память сессии…")
    finalize_session(settings, memory, memory.current_session)


def main() -> None:
    settings = Settings.load()
    tts_settings = TtsSettings.load()
    memory = MemoryStore.load()

    try:
        check_ollama(settings.host)
        ensure_model(settings.host, settings.model)
        prepare_runtime(settings)
        bootstrap_memory(settings, memory)
    except OllamaError as exc:
        print(f"{exc}\n")
        sys.exit(1)

    print_help(settings, tts_settings)
    start_input_thread()
    proactive = ProactiveManager(settings) if settings.proactive_enabled else None

    try:
        while True:
            if proactive is not None and not proactive.is_busy():
                proactive.tick()
                event = proactive.poll()
                if event is not None:
                    proactive.set_busy(True)
                    try:
                        handle_proactive(settings, memory, tts_settings, event)
                    finally:
                        proactive.set_busy(False)
                    continue

            raw = poll_input(timeout=1.0)
            if raw is _WAITING:
                continue

            if raw is None:
                print("\nПока!")
                break

            text = sanitize_input(raw)
            if not text:
                continue

            if proactive is not None:
                proactive.mark_activity()
            lower = text.lower()
            if lower in {"exit", "quit", "выход", "q"}:
                print("Пока!")
                break

            if lower in {"help", "?", "помощь"}:
                print_help(settings, tts_settings)
                continue

            if lower in {"memory", "память"}:
                print(memory.show())
                continue

            if lower in {"memory file", "memory path", "память файл"}:
                print(f"{memory.markdown_path}\n")
                continue

            if lower in {"memory reload", "memory refresh", "память обновить"}:
                if memory.reload_from_markdown():
                    print("Память перечитана из memory.md\n")
                else:
                    print("Файл memory.md не найден.\n")
                continue

            if lower in {"forget", "забыть"}:
                memory.clear_all()
                print("Память полностью очищена.\n")
                continue

            if lower in {"clear", "сброс", "reset"}:
                memory.clear_current_session()
                print("История текущей сессии очищена.\n")
                continue

            if lower == "mute":
                settings.speak_responses = False
                settings.save()
                print("Озвучка выключена.\n")
                continue

            if lower == "unmute":
                settings.speak_responses = True
                settings.save()
                print("Озвучка включена.\n")
                continue

            if lower == "proactive on":
                settings.proactive_enabled = True
                settings.save()
                if proactive is None:
                    proactive = ProactiveManager(settings)
                else:
                    proactive.settings = settings
                print("Инициатива ассистента включена.\n")
                continue

            if lower == "proactive off":
                settings.proactive_enabled = False
                settings.save()
                if proactive is not None:
                    proactive.settings = settings
                print("Инициатива ассистента выключена.\n")
                continue

            if lower.startswith("voice "):
                try:
                    tts_settings.speaker = resolve_speaker(text[6:].strip())
                    tts_settings.save()
                    print(f"Голос: {tts_settings.speaker}\n")
                except ValueError as exc:
                    print(f"{exc}\n")
                continue

            if lower in {"see", "скрин", "экран", "screen"}:
                text = "что ты видишь"

            proactive_busy = proactive is not None
            if proactive_busy:
                proactive.set_busy(True)
            try:
                reply = handle_user_message(settings, memory, text)
            finally:
                if proactive_busy:
                    proactive.set_busy(False)

            if not reply:
                continue

            maybe_speak_reply(settings, tts_settings, reply)
    finally:
        shutdown_memory(settings, memory)


if __name__ == "__main__":
    main()
