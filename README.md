# AI Agent

Монорепозиторий локальных AI-инструментов. Каждый проект — в своей папке.

## Проекты

| Папка | Описание | Запуск |
|-------|----------|--------|
| `tts/` | Русская озвучка текста (Silero v5, офлайн) | `./tts/run.sh` |
| `ai-local/` | Локальный AI-агент | в разработке |

## Быстрый старт

```bash
cd ai-agent
./run.sh
```

Или напрямую TTS:

```bash
./tts/run.sh
```

## Структура

```
ai-agent/
├── run.sh           # главное меню
├── tts/             # Text-to-Speech
│   ├── tts_console.py
│   ├── settings.py
│   ├── normalize.py
│   └── run.sh
└── ai-local/        # локальный AI (скоро)
```

## TTS — команды

```
> Привет, у меня 42 яблока
> voices
> voice baya
> settings
> exit
```

Подробнее: `tts/tts_console.py`
