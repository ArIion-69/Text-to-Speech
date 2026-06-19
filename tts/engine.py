"""Движок Silero TTS — озвучка текста."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile

import soundfile as sf
from silero import silero_tts

from normalize import prepare_text
from settings import Settings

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


def get_model(*, quiet: bool = False):
    global _model
    if _model is None:
        if not quiet:
            print("Загрузка Silero...")
        _model, _ = silero_tts(language="ru", speaker=MODEL_ID)
    return _model


def preload_model(*, quiet: bool = False) -> None:
    get_model(quiet=quiet)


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
