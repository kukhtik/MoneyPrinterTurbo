# Storybeam

**Storybeam** — self-hosted студия коротких видео: тема или готовый сценарий на входе, готовый вертикальный ролик на выходе. Стоковые кадры, озвучка, субтитры, музыка и монтаж собираются автоматически; при желании подключаются LLM и генеративные видео-модели.

---

## Что уже работает

| Возможность | Бесплатно / локально | Нужен ключ или оплата |
|---|---|---|
| Стоковые видео Pexels / Pixabay | ✅ free tier | ключ Pexels/Pixabay |
| Озвучка Edge TTS | ✅ без ключа | — |
| Субтитры Edge | ✅ без ключа | — |
| Субтитры Whisper | ✅ локально (CPU/GPU) | GPU желателен |
| Монтаж, Ken Burns, переходы, фон | ✅ ffmpeg | — |
| Готовый сценарий и поисковые термины | ✅ вручную, LLM не нужен | — |
| Генерация сценария / терминов / тем | Ollama локально | OpenAI, Gemini, DeepSeek, Qwen, Grok, Azure и др. |
| AI-картинки для story-пайплайна | Pollinations (best-effort) | Gemini, MiniMax |
| AI-видео / анимация персонажа | Ken Burns | Luma, MiniMax, Kling, Viggle, Veo |
| Публикация в YouTube | — | Google OAuth |
| TikTok / Instagram | — | Upload-Post |
| Telegram-бот | — | токен BotFather |

> **Важно:** без единого платного ключа можно собрать полноценный ролик, если передать готовые `video_script` и `video_terms`. В этом режиме не вызываются LLM и платные API — только Pexels/Pixabay, Edge TTS и ffmpeg. Именно этот путь проверяется в [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

---

## Быстрый старт

### 1. Зависимости

- Python **3.11–3.12**
- `ffmpeg` в `PATH`
- Node.js **20+** и npm — только для сборки веб-интерфейса

```bash
git clone https://github.com/kukhtik/MoneyPrinterTurbo.git
cd MoneyPrinterTurbo

python3.11 -m venv .venv
.venv/bin/pip install -e .
# или, если установлен uv:
# uv sync
```

### 2. Конфигурация

```bash
cp config.example.toml config.toml
```

Минимум для бесплатного запуска:

```toml
[app]
# Ключ доступа к API и веб-интерфейсу. Придумайте длинную случайную строку.
api_key = "change-me-to-a-long-random-string"

video_source = "pexels"
pexels_api_keys = ["ВАШ_PEXELS_КЛЮЧ"]
subtitle_provider = "edge"
```

Ключ Pexels бесплатный: <https://www.pexels.com/api/>.

Полный список секций и провайдеров — в [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

### 3. Веб-интерфейс

```bash
cd frontend
npm ci
npm run build      # собирает в ../resource/public
cd ..
```

FastAPI раздаёт собранный интерфейс с корня `/`.

### 4. Запуск

```bash
./start_storybeam.sh
# API + UI: http://127.0.0.1:8080
# Swagger:  http://127.0.0.1:8080/docs
```

При первом открытии UI попросит `api_key` из `config.toml`.

Остановка:

```bash
curl -X POST http://127.0.0.1:8080/api/v1/shutdown \
  -H "X-Api-Key: ВАШ_КЛЮЧ"
```

### Режим разработки

```bash
cd frontend
npm run dev
# http://127.0.0.1:5173, /api проксируется на 127.0.0.1:8080
```

---

## Как это устроено

```
┌─────────────────────────────┐
│ React + Vite (frontend/)    │
│ Создать · Библиотека ·      │
│ Промпты · Настройки         │
└──────────────┬──────────────┘
               │ X-Api-Key
┌──────────────▼──────────────┐
│ FastAPI (app/asgi.py)       │
│ /api/v1/*  · /tasks/*       │
└──────────────┬──────────────┘
               │ in-process queue
┌──────────────▼──────────────┐
│ Task pipeline               │
│ script → terms → materials  │
│ → TTS → subtitles → ffmpeg  │
│ → final-*.mp4               │
└──────────────┬──────────────┘
               │
┌──────────────▼──────────────┐
│ storage/tasks/<task_id>/    │
│ script.txt · audio.mp3 ·    │
│ combined-*.mp4 · final-*.mp4│
└─────────────────────────────┘
```

Подробнее: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### Пайплайны

- **Stock** (`video_source = "pexels" | "pixabay" | "local"`) — поиск и скачивание клипов, нарезка, озвучка, субтитры, музыка, монтаж.
- **Story** (`video_source = "story"`) — сценарий → раскадровка → AI-картинки → анимация (Luma/MiniMax/Kling/Ken Burns) → озвучка → монтаж. Платные модели опциональны; Ken Burns работает локально.
- **Custom audio** (`custom_audio_file`) — готовая дорожка вместо TTS; субтитры отключаются.

---

## Интерфейс

- **Создать** — тема, жанр, сценарий, параметры видео, голос, субтитры, живой лог.
- **Библиотека** — задачи, статусы, просмотр и скачивание готовых файлов.
- **Промпты** — системные и пользовательские промпты, предпросмотр.
- **Настройки** — провайдеры, ключи, голоса, конфигурация.

Старый Streamlit-интерфейс (`webui/`) сохранён как legacy и запускается через `webui.sh` / `run.sh`; основной интерфейс — React.

---

## API

Все `/api/v1/*` защищены заголовком `X-Api-Key` (значение `api_key` из конфига). Сгенерированные файлы `/tasks/*` также требуют ключ.

```bash
curl -s http://127.0.0.1:8080/api/v1/config \
  -H "X-Api-Key: $STORYBEAM_API_KEY"
```

### Генерация без LLM и без платных вызовов

```bash
curl -s -X POST http://127.0.0.1:8080/api/v1/videos \
  -H "X-Api-Key: $STORYBEAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "video_subject": "Утро в горах",
    "video_script": "Туман медленно поднимается над долиной. Первые лучи солнца касаются вершин. Воздух звенит от тишины.",
    "video_terms": ["mountain sunrise", "misty forest", "aerial mountains"],
    "video_source": "pexels",
    "video_aspect": "9:16",
    "video_clip_duration": 3,
    "video_count": 1,
    "voice_name": "ru-RU-DmitryNeural",
    "subtitle_enabled": true
  }'
```

Ответ содержит `task_id`; статус — `GET /api/v1/tasks/{task_id}`, файл — `GET /api/v1/stream/{path}` или `GET /api/v1/download/{path}`.

Полный справочник: [`docs/API.md`](docs/API.md) или Swagger `/docs`.

---

## Провайдеры

### Стоковое видео
- **Pexels** — бесплатный ключ, 500 запросов/мес.
- **Pixabay** — бесплатный ключ.
- **Local** — свои файлы в `storage/local_videos/`.

### Озвучка
- **Edge TTS** — бесплатно, десятки голосов, включая `ru-RU-DmitryNeural-Male`.
- **Azure Speech** — ключ Azure.
- **SiliconFlow** — ключ SiliconFlow.
- **Gemini TTS** — платный Gemini API, модель настраивается `gemini_tts_model`.
- **Pollinations** — бесплатный, best-effort.

### LLM
`openai`, `gemini`, `deepseek`, `qwen`, `moonshot`, `grok`, `azure`, `oneapi`, `aihubmix`, `ollama`, `ollama_cloud`, `modelscope`, `mimo`, `g4f` (опционально).

Для полностью локального сценария используйте `llm_provider = "ollama"`.

### AI-видео
Luma, MiniMax, Kling, Viggle, Google Veo, Ken Burns (локальный fallback).

---

## Публикация

### YouTube
Загрузите OAuth-credentials, включите YouTube в конфиге и используйте `POST /api/v1/youtube/upload`. Статус — `GET /api/v1/youtube/status`.

### TikTok / Instagram
Кросспостинг через **Upload-Post**: `upload_post_enabled`, `upload_post_api_key`, `upload_post_username`, `upload_post_platforms`. Требуется аккаунт Upload-Post; автоматическая загрузка включается `upload_post_auto_upload`.

### Telegram
`[telegram] enabled = true`, `bot_token = "..."`, затем `python run_telegram_bot.py`.

---

## Ограничения

- **GPU не обязателен** для stock-пайплайна. Локальный Whisper и Seed-VC быстрее на GPU; на CPU работают медленнее.
- **Платные провайдеры** (Gemini, Luma, MiniMax, Kling, Viggle, Veo) не проверяются без ключей и баланса. Интерфейс и код для них есть, но фактическая генерация зависит от вашего аккаунта и региона.
- **YouTube / Upload-Post** требуют внешних аккаунтов; в тестовом окружении не проверялись.
- **Прокси** для Gemini задаётся в `[proxy]`; при недоступном прокси Gemini-вызовы не пройдут, остальной пайплайн работает.
- **Очередь задач** в процессе: после рестарта API незавершённые задачи нужно запускать заново. Метаданные завершённых задач сохраняются в `storage/state/tasks.json`, поэтому Library переживает перезапуск.

---

## Проверка

Актуальный отчёт о проверке контура, интерфейса и бесплатной генерации:

- [`docs/VERIFICATION.md`](docs/VERIFICATION.md)

Быстрый прогон тестов:

```bash
env -u PYTHONPATH .venv/bin/python -m pytest test -q
```

---

## Документация

| Документ | О чём |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | компоненты, пайплайн, storage, безопасность |
| [`docs/API.md`](docs/API.md) | эндпоинты, авторизация, примеры |
| [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) | все секции `config.toml` |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | запуск, логи, сборка, troubleshooting |
| [`docs/VERIFICATION.md`](docs/VERIFICATION.md) | что проверено и чем |
| [`docs/GPU_DOCKER_DEPLOYMENT.md`](docs/GPU_DOCKER_DEPLOYMENT.md) | GPU/Docker |
| [`docs/PHASE3_WEBUI_PLAN.md`](docs/PHASE3_WEBUI_PLAN.md) | история и решения по UI |

---

## Лицензия

MIT. См. [`LICENSE`](LICENSE).
