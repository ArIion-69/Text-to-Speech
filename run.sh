#!/bin/bash
cd "$(dirname "$0")"

echo "================================"
echo "  AI Agent"
echo "================================"
echo
echo "  1) TTS — озвучка текста (Silero)"
echo "  2) AI Local — скоро"
echo "  q) Выход"
echo

read -r -p "Выбор: " choice

case "$choice" in
    1|tts|TTS)
        exec ./tts/run.sh
        ;;
    2|local|ai-local)
        echo "AI Local ещё в разработке. Смотри ai-local/README.md"
        ;;
    q|Q|exit|выход)
        exit 0
        ;;
    *)
        echo "Неизвестный выбор: $choice"
        exit 1
        ;;
esac
