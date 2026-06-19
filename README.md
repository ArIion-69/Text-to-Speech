# AI Agent

Монорепозиторий локальных AI-инструментов. Каждый проект — в своей папке.

## Проекты

| Папка | Описание | Запуск |
|-------|----------|--------|
| `tts/` | Русская озвучка текста (Silero v5, офлайн) | `./tts/run.sh` |
| `ai-local/` | Локальный чат (Qwen 3.5 через Ollama + озвучка) | `./ai-local/run.sh` |

## Быстрый старт

```bash
cd ai-agent
./run.sh
```

## AI Local — установка Ollama

Перед первым запуском чата нужен [Ollama](https://ollama.com) и модель:

```bash
brew install ollama
ollama serve          # или запустить Ollama.app
ollama pull qwen3.5:9b
```

Проверка:

```bash
curl http://localhost:11434/api/tags
```

Запуск чата:

```bash
./ai-local/run.sh
```

В консоли пишете сообщение — ассистент отвечает текстом и озвучивает ответ через Silero TTS.

## TTS — отдельный запуск

```bash
./tts/run.sh
```

## Структура

```
ai-agent/
├── run.sh              # главное меню
├── tts/                # Text-to-Speech
│   ├── engine.py
│   ├── tts_console.py
│   └── run.sh
└── ai-local/           # чат Ollama + TTS
    ├── chat_console.py
    ├── ollama_client.py
    └── run.sh
```

## TTS — команды

```
> Привет, у меня 42 яблока
> voices
> voice baya
> settings
> exit
```

## AI Local — команды

```
> Привет, меня зовут Данил
> exit
# в новой сессии:
> Как меня зовут?
> что ты видишь
> see
> memory
> forget
```

Подробнее: `ai-local/README.md`
