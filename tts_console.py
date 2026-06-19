#!/usr/bin/env python3
"""Консольный русский TTS на Silero v5."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile

import soundfile as sf
from silero import silero_tts

from normalize import prepare_text
from settings import (
    CONFIG_PATH,
    SETTING_HINTS,
    SETTING_LABELS,
    Settings,
    apply_setting,
    fmt_bool,
    resolve_setting_key,
)

MODEL_ID = "v5_5_ru"

SPEAKERS = {
    "xenia": "Ксения (женский)",
    "kseniya": "Ксюша (женский)",
    "baya": "Бая (женский)",
    "aidar": "Айдар (мужской)",
    "eugene": "Евгений (мужской)",
}

FEMALE_SPEAKERS = ("xenia", "kseniya", "baya")
MALE_SPEAKERS = ("aidar", "eugene")
VOICE_ORDER = FEMALE_SPEAKERS + MALE_SPEAKERS

VOICE_ALIASES = {
    "ксения": "xenia",
    "ксюша": "kseniya",
    "бая": "baya",
    "айдар": "aidar",
    "евгений": "eugene",
}

DEMO_PHRASE = "Привет! Меня зовут {name}. Это тестовая фраза."

_model = None


def get_model():
    global _model
    if _model is None:
        print("Загрузка Silero...")
        _model, _ = silero_tts(language="ru", speaker=MODEL_ID)
    return _model


def resolve_speaker(name: str) -> str:
    key = name.lower().strip()
    if key in VOICE_ALIASES:
        return VOICE_ALIASES[key]
    if key in SPEAKERS:
        return key
    raise ValueError(f"Неизвестный голос «{name}». Введите voices.")


def play_audio(path: str) -> None:
    if platform.system() == "Darwin" and shutil.which("afplay"):
        subprocess.run(["afplay", path], check=True)
    elif shutil.which("ffplay"):
        subprocess.run(["ffplay", "-nodisp", "-autoexit", path], check=True)
    elif shutil.which("mpv"):
        subprocess.run(["mpv", "--no-video", path], check=True)
    else:
        raise RuntimeError("Нужен afplay, ffplay или mpv")


def speak(text: str, settings: Settings, speaker: str | None = None) -> None:
    model = get_model()
    voice = speaker or settings.speaker
    spoken = prepare_text(text, settings)
    audio = model.apply_tts(
        text=spoken,
        speaker=voice,
        sample_rate=settings.sample_rate,
        put_accent=settings.put_accent,
        put_yo=settings.put_yo,
        put_stress_homo=settings.put_stress_homo,
        put_yo_homo=settings.put_yo_homo,
        stress_single_vowel=settings.stress_single_vowel,
        intensity=settings.intensity,
    )
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        path = tmp.name
    try:
        sf.write(path, audio, settings.sample_rate)
        play_audio(path)
    finally:
        os.unlink(path)


def next_speaker(current: str) -> str:
    try:
        index = VOICE_ORDER.index(current)
    except ValueError:
        return VOICE_ORDER[0]
    return VOICE_ORDER[(index + 1) % len(VOICE_ORDER)]


def demo_phrase(speaker: str) -> str:
    name = SPEAKERS[speaker].split(" (", 1)[0]
    return DEMO_PHRASE.format(name=name)


def resolve_demo_filter(name: str) -> tuple[str, ...]:
    key = name.lower().strip()
    if key in {"женские", "женский", "ж"}:
        return FEMALE_SPEAKERS
    if key in {"мужские", "мужской", "м"}:
        return MALE_SPEAKERS
    if key in {"", "все"}:
        return VOICE_ORDER
    raise ValueError("demo | demo женские | demo мужские")


def print_help(settings: Settings) -> None:
    print("Silero TTS — русский, офлайн")
    print("Текст + Enter = озвучка")
    print("voices | voice <имя> | voice next | try <голос>")
    print("demo [женские|мужские] | settings | set | preview | reset | exit")
    print(f"Голос: {settings.speaker} ({SPEAKERS[settings.speaker]})\n")


def list_voices(current: str) -> None:
    print("\nЖенские:")
    for name in FEMALE_SPEAKERS:
        mark = " *" if name == current else ""
        print(f"  {name:<10} {SPEAKERS[name]}{mark}")
    print("\nМужские:")
    for name in MALE_SPEAKERS:
        mark = " *" if name == current else ""
        print(f"  {name:<10} {SPEAKERS[name]}{mark}\n")


def show_settings(settings: Settings) -> None:
    print("\nНастройки:")
    for key, label in SETTING_LABELS.items():
        value = getattr(settings, key)
        if isinstance(value, bool):
            display = fmt_bool(value)
        elif key == "speaker":
            display = f"{value} ({SPEAKERS[value]})"
        else:
            display = str(value)
        print(f"  {label:<24} {display}")
    print(f"\nФайл: {CONFIG_PATH}\n")


def main() -> None:
    settings = Settings.load()
    print_help(settings)

    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nПока!")
            break

        if not text:
            continue

        lower = text.lower()
        if lower in {"exit", "quit", "выход", "q"}:
            print("Пока!")
            break

        if lower in {"help", "?", "помощь"}:
            print_help(settings)
            continue

        if lower == "settings":
            show_settings(settings)
            continue

        if lower == "reset":
            settings = Settings()
            settings.save()
            print("Сброшено.\n")
            continue

        if lower == "voices":
            list_voices(settings.speaker)
            continue

        if lower.startswith("preview "):
            raw = text[8:].strip()
            if raw:
                print(f"→ {prepare_text(raw, settings)}\n")
            continue

        if lower == "voice next":
            settings.speaker = next_speaker(settings.speaker)
            settings.save()
            print(f"Голос: {settings.speaker}\n")
            continue

        if lower.startswith("voice "):
            try:
                settings.speaker = resolve_speaker(text[6:].strip())
                settings.save()
                print(f"Голос: {settings.speaker}\n")
            except ValueError as exc:
                print(f"{exc}\n")
            continue

        if lower.startswith("try "):
            payload = text[4:].strip()
            if not payload:
                continue
            parts = payload.split(maxsplit=1)
            try:
                speaker = resolve_speaker(parts[0])
                phrase = parts[1] if len(parts) > 1 else demo_phrase(speaker)
                speak(phrase, settings, speaker=speaker)
            except (ValueError, Exception) as exc:
                print(f"{exc}\n")
            continue

        if lower == "demo" or lower.startswith("demo "):
            try:
                suffix = text[5:].strip() if lower.startswith("demo ") else ""
                for speaker in resolve_demo_filter(suffix):
                    print(f"▶ {speaker}")
                    speak(demo_phrase(speaker), settings, speaker=speaker)
            except (ValueError, KeyboardInterrupt):
                print()
            continue

        if lower.startswith("set "):
            parts = text.split(maxsplit=2)
            if len(parts) < 3:
                print("set <ключ> <значение>\n")
                continue
            try:
                key = resolve_setting_key(parts[1])
                apply_setting(settings, key, parts[2], resolve_speaker)
                settings.save()
                value = getattr(settings, key)
                if isinstance(value, bool):
                    value = fmt_bool(value)
                print(f"{SETTING_LABELS[key]}: {value}\n")
            except ValueError as exc:
                print(f"{exc}")
                try:
                    print(f"Допустимо: {SETTING_HINTS[resolve_setting_key(parts[1])]}")
                except ValueError:
                    pass
                print()
            continue

        try:
            speak(text, settings)
        except Exception as exc:
            print(f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
