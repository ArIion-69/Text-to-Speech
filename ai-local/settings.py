from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("settings.json")

DEFAULT_SYSTEM_PROMPT = (
    "Ты полезный AI-ассистент. Отвечай кратко, по делу и на русском языке. "
    "У тебя нет своего имени, пока пользователь сам не назовёт тебя. "
    "В памяти о пользователе — факты о человеке, с которым ты говоришь, а не о тебе. "
    "Если к сообщению приложен скриншот — ты видишь экран и описываешь его."
)


@dataclass
class Settings:
    host: str = "http://localhost:11434"
    model: str = "qwen3.5:9b"
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    speak_responses: bool = True
    think: bool = False
    keep_alive: str = "24h"
    memory_enabled: bool = True
    memory_max_sessions: int = 8
    vision_enabled: bool = True
    vision_auto: bool = True
    vision_max_width: int = 1280
    proactive_enabled: bool = True
    proactive_idle_seconds: int = 120
    proactive_interval_min: int = 180
    proactive_interval_max: int = 420
    proactive_vision_chance: float = 0.35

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
