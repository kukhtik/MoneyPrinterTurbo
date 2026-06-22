# MoneyPrinterTurbo 💸

> **Активный форк / кастомная ветка для автоматической генерации и публикации short-видео.**  
> **Репозиторий:** https://github.com/kukhtik/MPT  
> **Оригинал:** [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo)

---

## Что это

MoneyPrinterTurbo (MPT) — это backend + WebUI для генерации short-видео по одному слову / фразе / сценарию.

Из темы автоматически собирается:
- сценарий (LLM),
- поиск / генерация видеоматериалов (Pexels, Pixabay, локальные файлы, AI-изображения),
- озвучка (Edge TTS / Azure / OpenAI / MiniMax / SiliconFlow / MIMO и др.),
- субтитры,
- фоновая музыка,
- финальный рендер в 9:16 (1080×1920) или 16:9 (1920×1080).

Дополнительно: cross-post на **YouTube**, **TikTok** и **Instagram**.

---

## Основные возможности

| Блок | Что умеет |
|------|-----------|
| **Генерация видео** | Тема → сценарий → материалы → озвучка → субтитры → монтаж. Batch-генерация. |
| **Источники видео** | Pexels, Pixabay, локальные файлы, AI-истории (`story` pipeline: AI-изображения + анимация). |
| **LLM-провайдеры** | OpenAI, Azure, Gemini, Anthropic Claude, DeepSeek, Qwen, MiniMax, Moonshot, Ollama, AIHubMix, Pollinations, ModelScope, ERNIE, gpt4free, one-api. |
| **Озвучка** | Edge TTS (бесплатно), Azure TTS V2, OpenAI, Gemini, SiliconFlow, MiniMax, MIMO, `no-voice`. |
| **Субтитры** | `edge` (быстро, по таймкодам TTS) или `whisper` (точнее, локальная транскрипция). |
| **Фоновая музыка** | Собственные треки из `resource/songs`, регулировка громкости. |
| **Публикация** | YouTube Data API v3 (OAuth), TikTok / Instagram через [Upload-Post](https://upload-post.com). |
| **Интерфейсы** | Streamlit WebUI (`webui/Main.py`) и REST API (`app/controllers/v1/`). |
| **Story pipeline** | Генерация "историй-напоминаний": хук → история → мораль; AI-картинки в едином стиле + image-to-video (Kling / MiniMax / fallback Ken Burns). |

---

## Архитектура

```
┌─────────────┐      ┌──────────────┐      ┌────────────────────────────┐
│   WebUI     │      │  FastAPI     │      │      Service Layer         │
│  Streamlit  │◄────►│   REST API   │◄────►│  llm · voice · subtitle ·  │
│             │      │ /api/v1/...  │      │  video · material · music ·│
└─────────────┘      └──────────────┘      │  story · image_gen ·       │
                                           │  youtube_upload ·          │
                                           │  upload_post · batch       │
                                           └────────────────────────────┘
```

Ключевые модули:
- `app/services/video.py` — монтаж и рендер.
- `app/services/material.py` — поиск и скачивание видеоматериалов.
- `app/services/llm.py` — взаимодействие с LLM, генерация сценариев и терминов.
- `app/services/voice.py` — TTS и озвучка.
- `app/services/story.py` + `image_gen.py` — story pipeline.
- `app/services/subtitle.py` — субтитры.
- `app/controllers/v1/video.py` + `llm.py` — REST endpoints.
- `webui/Main.py` — Streamlit-интерфейс (работает in-process, не через API).

---

## Требования

| Компонент | Минимум | Рекомендуется |
|-----------|---------|---------------|
| Python | 3.11 | 3.11–3.12 |
| CPU | 4 ядра | 6–8 ядер |
| RAM | 4 GB | 16+ GB |
| GPU | не обязателен | 4–8 GB VRAM для faster-whisper / быстрого рендера |
| ffmpeg | автозагрузка или системный | системный, путь через `ffmpeg_path` |

---

## Установка

Рекомендуется использовать [uv](https://docs.astral.sh/uv/).

```shell
git clone https://github.com/kukhtik/MPT.git
cd MPT
uv python install 3.11
uv sync --frozen
```

Альтернатива через `venv` + `pip`:

```shell
python3.11 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Конфигурация

1. Скопируй `config.example.toml` → `config.toml`.
2. Заполни ключи:
   - `pexels_api_keys` или `pixabay_api_keys` (для поиска видео),
   - `llm_provider` и соответствующий API-ключ (OpenAI, Gemini, DeepSeek и т.д.),
   - (опционально) Azure TTS, MiniMax, Kling, Upload-Post, YouTube OAuth.
3. Никакие токены не коммитьте — `config.toml` уже в `.gitignore`.

---

## Запуск

### WebUI

```shell
# Windows
.\webui.bat

# macOS / Linux
uv run streamlit run ./webui/Main.py --browser.gatherUsageStats=False
# или
sh webui.sh
```

Откроется http://127.0.0.1:8501

### API-сервер

```shell
uv run python main.py
```

API будет на http://127.0.0.1:8080/docs (Swagger) или http://127.0.0.1:8080/redoc

### Docker

```shell
docker-compose up
# или
docker compose up
```

---

## REST API

| Метод | Путь | Описание |
|-------|------|----------|
| POST | `/api/v1/videos` | Создать видео |
| POST | `/api/v1/subtitle` | Сгенерировать субтитры |
| POST | `/api/v1/audio` | Сгенерировать аудио |
| GET | `/api/v1/tasks` | Список задач |
| GET | `/api/v1/tasks/{task_id}` | Статус задачи |
| DELETE | `/api/v1/tasks/{task_id}` | Удалить задачу |
| GET/POST | `/api/v1/musics` | Список / загрузка BGM |
| GET/POST | `/api/v1/video_materials` | Список / загрузка материалов |
| GET | `/api/v1/stream/{file_path}` | Стриминг видео |
| GET | `/api/v1/download/{file_path}` | Скачать файл |
| POST | `/api/v1/scripts` | Сгенерировать сценарий |
| POST | `/api/v1/terms` | Сгенерировать поисковые термины |
| POST | `/api/v1/social-metadata` | Сгенерировать заголовки / описание |

> **Примечание:** авторизация endpoint'ов на текущий момент отключена (`video.py:37`, `llm.py:16`). Инфраструктура авторизации есть, но не используется.

---

## Режимы генерации видео

`video_source` в `config.toml`:

| Значение | Описание |
|----------|----------|
| `pexels` | Поиск бесплатных видео на Pexels (по умолчанию). |
| `pixabay` | Поиск бесплатных видео на Pixabay. |
| `local` | Использовать локальные видеоматериалы. |
| `story` | AI-генерация изображений в едином стиле + анимация (Kling / MiniMax / fallback Ken Burns). |

---

## Story pipeline

Специальный режим для "историй-напоминаний":

1. LLM пишет сценарий: хук → конкретная история с деталями → мораль.
2. LLM делает раскадровку.
3. `image_gen.py` генерирует картинки в едином стиле (Pollinations, MiniMax, OpenAI, Kling).
4. `story.py` оживляет картинки (image-to-video) или использует Ken Burns.
5. Стандартный монтаж: субтитры + фоновая музыка.

Пресеты стиля: `cinematic_parable`, `oil_painting`, `realistic_film`, `flat_illustration`, `soviet`.

---

## Публикация видео

### YouTube

Настройки в `config.toml`:

```toml
[app]
youtube_client_secret_file = "youtube_client_secret.json"  # OAuth Desktop client_secret
youtube_token_file = "storage/youtube_token.json"
youtube_privacy_status = "private"  # private | unlisted | public
youtube_category_id = "22"
youtube_tags = "shorts,viral,ai"
```

Первичная авторизация:

```shell
PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth
```

### TikTok / Instagram

Через Upload-Post API:

```toml
[app]
upload_post_enabled = true
upload_post_api_key = "your_api_key"
upload_post_username = "your_username"
upload_post_platforms = ["tiktok", "instagram"]
```

---

## Аудит и документация

В репозитории есть собственная документация по текущему состоянию:

- `SPEC.md` — полная спецификация VideoFactory (pipeline + orchestrator + factory).
- `AUDIT_REPORT.md` — аудит SPEC.md: критические и важные замечания.
- `docs/analysis/DEAD_CODE_INVENTORY.md` — инвентаризация неиспользуемого кода и актуальная карта REST API.
- `docs/analysis/SECURITY_AUDIT.md` — аудит безопасности.
- `docs/analysis/ECONOMICS_SHORTS_VS_LONG.md` — анализ экономики short vs long.

---

## Известные проблемы и TODO

- **Мёртвый код:** несколько целых модулей не используются (`luma.py`, `kling.py` как обёртка, `minimax.py` как обёртка, `localize.py`, `research.py`, `controllers/ping.py`). Детали в `docs/analysis/DEAD_CODE_INVENTORY.md`.
- **WebUI не использует API:** Streamlit вызывает сервисы in-process. Для React SPA нужно будет добавить endpoint'ы для preview-озвучки, YouTube upload и batch scheduling.
- **Авторизация отключена:** `/api/v1/*` endpoint'ы сейчас открыты. Auth-инфраструктура сохранена, но dependency закомментирована.
- **Конфиг `save_config()` сохраняет не все секции** — runtime-изменения `[whisper]` / `[proxy]` могут теряться.

---

## Лицензия

[MIT](LICENSE)

---

## Благодарности

- Оригинальный проект: [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo)
- MoviePy 2.x, FastAPI, Streamlit, uv, faster-whisper.
