from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("settings.json")
VALID_SAMPLE_RATES = {8000, 24000, 48000}

SETTING_LABELS = {
    "speaker": "Голос",
    "sample_rate": "Частота (Гц)",
    "put_accent": "Автоударения",
    "put_yo": "Буква ё",
    "put_stress_homo": "Ударения в омографах",
    "put_yo_homo": "Ё в омографах",
    "stress_single_vowel": "Ударение в односложных",
    "intensity": "Выразительность (1–5)",
    "normalize_numbers": "Читать цифры словами",
}

SETTING_HINTS = {
    "speaker": "xenia | aidar | baya | kseniya | eugene",
    "sample_rate": "8000 | 24000 | 48000",
    "put_accent": "on | off",
    "put_yo": "on | off",
    "put_stress_homo": "on | off",
    "put_yo_homo": "on | off",
    "stress_single_vowel": "on | off",
    "intensity": "1 … 5",
    "normalize_numbers": "on | off",
}

SETTING_ALIASES = {
    "голос": "speaker",
    "voice": "speaker",
    "частота": "sample_rate",
    "rate": "sample_rate",
    "ударения": "put_accent",
    "accent": "put_accent",
    "ё": "put_yo",
    "yo": "put_yo",
    "омографы": "put_stress_homo",
    "ё_омографы": "put_yo_homo",
    "односложные": "stress_single_vowel",
    "выразительность": "intensity",
    "цифры": "normalize_numbers",
    "numbers": "normalize_numbers",
}


@dataclass
class Settings:
    speaker: str = "xenia"
    sample_rate: int = 48000
    put_accent: bool = True
    put_yo: bool = True
    put_stress_homo: bool = True
    put_yo_homo: bool = True
    stress_single_vowel: bool = True
    intensity: int = 3
    normalize_numbers: bool = True

    def save(self) -> None:
        CONFIG_PATH.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls) -> Settings:
        if not CONFIG_PATH.exists():
            settings = cls()
            settings.save()
            return settings
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


def fmt_bool(value: bool) -> str:
    return "вкл" if value else "выкл"


def parse_bool(value: str) -> bool:
    normalized = value.lower().strip()
    if normalized in {"1", "on", "true", "yes", "да", "вкл"}:
        return True
    if normalized in {"0", "off", "false", "no", "нет", "выкл"}:
        return False
    raise ValueError(f"Ожидалось on/off, получено: {value}")


def resolve_setting_key(name: str) -> str:
    key = name.lower().strip()
    if key in SETTING_LABELS:
        return key
    if key in SETTING_ALIASES:
        return SETTING_ALIASES[key]
    raise ValueError(f"Неизвестная настройка «{name}». Введите settings.")


def apply_setting(settings: Settings, key: str, raw_value: str, resolve_speaker) -> None:
    value = raw_value.strip()

    if key == "speaker":
        settings.speaker = resolve_speaker(value)
        return

    if key == "sample_rate":
        rate = int(value)
        if rate not in VALID_SAMPLE_RATES:
            raise ValueError(f"Частота: {', '.join(map(str, sorted(VALID_SAMPLE_RATES)))}")
        settings.sample_rate = rate
        return

    if key == "intensity":
        intensity = int(value)
        if not 1 <= intensity <= 5:
            raise ValueError("Выразительность: от 1 до 5")
        settings.intensity = intensity
        return

    if key in {
        "put_accent",
        "put_yo",
        "put_stress_homo",
        "put_yo_homo",
        "stress_single_vowel",
        "normalize_numbers",
    }:
        setattr(settings, key, parse_bool(value))
        return

    raise ValueError(f"Неизвестная настройка: {key}")
