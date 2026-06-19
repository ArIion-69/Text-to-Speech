"""Захват экрана для vision-запросов."""

from __future__ import annotations

import base64
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path


class ScreenCaptureError(RuntimeError):
    pass


def capture_screen_base64(*, max_width: int = 1280) -> str:
    if platform.system() != "Darwin":
        raise ScreenCaptureError("Захват экрана пока поддерживается только на macOS.")

    if not shutil.which("screencapture"):
        raise ScreenCaptureError("Не найден screencapture (macOS).")

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        path = Path(tmp.name)

    try:
        subprocess.run(
            ["screencapture", "-x", "-t", "png", str(path)],
            check=True,
            capture_output=True,
        )
        if not path.exists() or path.stat().st_size == 0:
            raise ScreenCaptureError(
                "Не удалось сделать скриншот. Разрешите запись экрана для Terminal "
                "в Системные настройки → Конфиденциальность → Запись экрана."
            )

        if shutil.which("sips"):
            subprocess.run(
                ["sips", "-Z", str(max_width), str(path)],
                check=True,
                capture_output=True,
            )

        return base64.b64encode(path.read_bytes()).decode("ascii")
    except subprocess.CalledProcessError as exc:
        raise ScreenCaptureError(f"Ошибка screencapture: {exc}") from exc
    finally:
        path.unlink(missing_ok=True)
