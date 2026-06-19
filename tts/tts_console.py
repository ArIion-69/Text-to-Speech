#!/usr/bin/env python3
"""Консольный русский TTS на Silero v5."""

from __future__ import annotations

from engine import (
    FEMALE_SPEAKERS,
    MALE_SPEAKERS,
    SPEAKERS,
    demo_phrase,
    next_speaker,
    resolve_demo_filter,
    resolve_speaker,
    speak,
)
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
