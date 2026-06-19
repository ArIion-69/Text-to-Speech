#!/bin/bash
cd "$(dirname "$0")"

echo "================================"
echo "  AI Agent"
echo "================================"
echo
echo "  1) TTS — озвучка текста (Silero)"
echo "  2) AI Local — чат Qwen 3.5 + озвучка"
echo "  q) Выход"
echo

read -r -p "Выбор: " choice

case "$choice" in
    1|tts|TTS)
        exec ./tts/run.sh
        ;;
    2|local|ai-local)
        exec ./ai-local/run.sh
        ;;
    q|Q|exit|выход)
        exit 0
        ;;
    *)
        echo "Неизвестный выбор: $choice"
        exit 1
        ;;
esac
