"""Клиент Ollama Chat API."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx

Message = dict[str, Any]


class OllamaError(RuntimeError):
    pass


def _base_url(host: str) -> str:
    return host.rstrip("/")


def check_ollama(host: str) -> None:
    try:
        response = httpx.get(f"{_base_url(host)}/api/tags", timeout=5.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise OllamaError(
            "Ollama не отвечает. Запустите: ollama serve (или Ollama.app)"
        ) from exc


def list_models(host: str) -> list[str]:
    response = httpx.get(f"{_base_url(host)}/api/tags", timeout=10.0)
    response.raise_for_status()
    payload = response.json()
    return [item["name"] for item in payload.get("models", [])]


def ensure_model(host: str, model: str) -> None:
    models = list_models(host)
    if not models:
        raise OllamaError(
            f"Модели не найдены. Скачайте: ollama pull {model}"
        )
    base = model.split(":")[0]
    if not any(m == model or m.startswith(f"{base}:") for m in models):
        raise OllamaError(
            f"Модель «{model}» не установлена. Выполните: ollama pull {model}"
        )


def chat_once(
    host: str,
    model: str,
    messages: list[Message],
    *,
    think: bool = False,
    keep_alive: str = "24h",
) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": think,
        "keep_alive": keep_alive,
    }
    try:
        response = httpx.post(
            f"{_base_url(host)}/api/chat",
            json=payload,
            timeout=300.0,
        )
        response.raise_for_status()
        message = response.json().get("message") or {}
        content = message.get("content") or ""
        return content.strip()
    except httpx.HTTPError as exc:
        raise OllamaError(f"Ollama: {exc}") from exc


def warmup_model(
    host: str,
    model: str,
    *,
    think: bool = False,
    keep_alive: str = "24h",
) -> None:
    chat_once(
        host,
        model,
        [{"role": "user", "content": "ок"}],
        think=think,
        keep_alive=keep_alive,
    )


def chat_stream(
    host: str,
    model: str,
    messages: list[Message],
    *,
    think: bool = False,
    keep_alive: str = "24h",
) -> Iterator[str]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
        "think": think,
        "keep_alive": keep_alive,
    }
    try:
        with httpx.stream(
            "POST",
            f"{_base_url(host)}/api/chat",
            json=payload,
            timeout=None,
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                message = chunk.get("message") or {}
                content = message.get("content")
                if content:
                    yield content
                if chunk.get("done"):
                    break
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text.strip()
        raise OllamaError(f"Ollama: {detail or exc}") from exc
    except httpx.HTTPError as exc:
        raise OllamaError(f"Ошибка связи с Ollama: {exc}") from exc
