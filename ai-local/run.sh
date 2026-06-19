#!/bin/bash
cd "$(dirname "$0")"

VENV="$HOME/.venvs/ai-agent-local"
ROOT="$(cd .. && pwd)"

if [ ! -d "$VENV" ]; then
    echo "Создаю окружение в $VENV ..."
    python3.12 -m venv "$VENV"
    "$VENV/bin/pip" install -r requirements.txt
fi

if ! "$VENV/bin/python" -c "import httpx, silero" 2>/dev/null; then
    echo "Устанавливаю зависимости..."
    "$VENV/bin/pip" install -r requirements.txt
fi

export PYTHONPATH="$ROOT/tts${PYTHONPATH:+:$PYTHONPATH}"
"$VENV/bin/python" chat_console.py
