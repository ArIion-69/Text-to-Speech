"""Фоновый ввод — блокирующий input() в отдельном потоке."""

from __future__ import annotations

import queue
import threading

_input_queue: queue.Queue[str | None] = queue.Queue()
_thread_starteded = False


def start_input_thread() -> None:
    global _thread_starteded
    if _thread_starteded:
        return
    worker = threading.Thread(target=_input_worker, daemon=True, name="chat-input")
    worker.start()
    _thread_starteded = True


def _input_worker() -> None:
    try:
        while True:
            _input_queue.put(input("> "))
    except EOFError:
        _input_queue.put(None)


def poll_input(timeout: float = 1.0) -> str | None | _Sentinel:
    try:
        return _input_queue.get(timeout=timeout)
    except queue.Empty:
        return _WAITING


class _Sentinel:
    pass


_WAITING = _Sentinel()
