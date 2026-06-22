# MoneyPrinterTurbo · Storybeam 💸

> **Активный форк для автоматической генерации и публикации short-видео.**
> **Репозиторий:** https://github.com/kukhtik/MPT
> **Оригинал:** [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo)

---

## Что это

MoneyPrinterTurbo (MPT) — backend + интерфейсы для генерации short-видео по одной теме/фразе/сценарию.
Из темы автоматически собирается: сценарий (LLM) → видеоматериалы (сток или AI-картинки) → озвучка → субтитры → фоновая музыка → финальный рендер 9:16 (1080×1920) или 16:9. Плюс публикация на **YouTube / TikTok / Instagram**.

**Storybeam** — это новый React-фронтенд этого репозитория (`frontend/`), основной интерфейс для работы.

---

## Интерфейсы

| Интерфейс | Запуск | Адрес | Назначение |
|-----------|--------|-------|------------|
| **Storybeam (React/Vite)** | `cd frontend && npm run dev` | http://127.0.0.1:5173 | **Основной UI.** Ходит в REST API через прокси `/api`. |
| **REST API (FastAPI)** | `python main.py` | http://127.0.0.1:8080 · `/docs` | Бэкенд. Все ручки `/api/v1/*`. Требует `X-Api-Key`. |
| **Telegram-бот** | `python run_telegram_bot.py` | @-бот | Управление генерацией из Telegram. Клиент REST API. |
| **Streamlit WebUI (legacy)** | `sh webui.sh` | http://127.0.0.1:8501 | Старый интерфейс, работает с сервисами in-process. |

---

## 🔑 Ключи: какие нужны и где получить

Все ключи кладутся в **`config.toml`** (он в `.gitignore` — **в git не коммитить**). Скопируй `config.example.toml → config.toml` и заполни нужные.

### A. Обязательные для текущего («премиум») стека

| Ключ в `config.toml` | Для чего | Где получить | Примечание |
|----------------------|----------|--------------|------------|
| `gemini_api_key` | **Один ключ на всё, кроме голоса:** текст (`gemini-2.5-flash`), картинки **Nano Banana 2** (`gemini-3.1-flash-image`), анимация **Veo** i2v | **Google AI Studio** → https://aistudio.google.com/apikey | Для Veo и Nano Banana 2 нужен **платный** план (привязанная карта в Google Cloud / AI Studio). Из РФ/СНГ — только через гео-туннель (см. ниже). |
| `elevenlabs_api_key` | Озвучка (`eleven_multilingual_v2`, кинематографичный голос) | **ElevenLabs** → https://elevenlabs.io → *Profile → API Keys* | Из РФ/СНГ — через туннель (Cloudflare блокирует CIS-IP). |
| `api_key` (секция `[app]`) | **Локальный ключ доступа к Storybeam** (форма «Enter your API Key») | **Придумываешь сам** — это не внешний сервис | Любая строка, напр. `sb_xxxxxxxx`. Браузер запоминает её в localStorage. Фронт шлёт её в заголовке `X-Api-Key`, API сверяет с этим значением. |

### B. Telegram-бот (если нужен)

| Ключ | Где получить |
|------|--------------|
| `[telegram] bot_token` + `[telegram] enabled = true` | **@BotFather** → https://t.me/BotFather → `/newbot` → имя → username → токен вида `123456789:AAE...` |

### C. Гео-доступ (РФ/СНГ) — не ключ, а туннель

Google (Gemini/Veo) и ElevenLabs **блокируют IP из СНГ**. Нужен SSH-SOCKS-туннель через VM в поддерживаемом регионе (напр. GCE `us-central1`). Поднимается скриптом **`run.sh`** (`SOCKS_PORT=1080`), а в `config.toml` указывается прокси:
```toml
[proxy]
http  = "socks5h://127.0.0.1:1080"
https = "socks5h://127.0.0.1:1080"
```
VM создаётся в **Google Cloud Console** → Compute Engine: https://console.cloud.google.com/compute (free-tier e2-micro достаточно).

### D. Опционально — видеостоки (только при `video_source = "pexels"/"pixabay"`)

| Ключ | Где получить |
|------|--------------|
| `pexels_api_keys` | https://www.pexels.com/api/ (бесплатно) |
| `pixabay_api_keys` | https://pixabay.com/api/docs/ (бесплатно) |

### E. Опционально — альтернативные LLM (вместо Gemini)

| Ключ | Провайдер / где получить |
|------|--------------------------|
| `openai_api_key` (+ `openai_base_url`) | **OpenAI**: https://platform.openai.com/api-keys · или **OpenRouter** (`base_url = https://openrouter.ai/api/v1`): https://openrouter.ai/keys |
| `deepseek_api_key` | https://platform.deepseek.com/api_keys |
| `qwen_api_key` | DashScope / Aliyun: https://bailian.console.aliyun.com |
| `moonshot_api_key` | https://platform.moonshot.cn |
| `grok_api_key` | xAI: https://console.x.ai |
| `modelscope_api_key` | https://modelscope.cn |
| `aihubmix_api_key` | https://aihubmix.com |
| `[siliconflow] api_key` | https://siliconflow.cn |
| `ollama_cloud_api_key` | https://ollama.com (или локальный Ollama без ключа) |

### F. Опционально — альтернативные картинки/анимация (вместо Gemini/Veo)

| Ключ | Провайдер / где получить |
|------|--------------------------|
| `minimax_api_key` | **MiniMax** (image-01, Hailuo i2v, музыка): https://platform.minimaxi.com |
| `kling_access_key` + `kling_secret_key` | **Kling / Kolors** (картинки + видео): https://klingai.com → API |
| `luma_api_key` | **Luma Dream Machine**: https://lumalabs.ai/dream-machine/api |
| `viggle_api_key` | **Viggle**: https://viggle.ai |
| `hf_token` | **Hugging Face** (бесплатные SVD/LTX i2v через Spaces; модели whisper): https://huggingface.co/settings/tokens |
| `pollinations_api_key` | **Pollinations** — бесплатно, ключ не обязателен: https://pollinations.ai |

### G. Опционально — альтернативная озвучка

| Ключ | Провайдер |
|------|-----------|
| `[azure] speech_key` + `azure_api_key`/`azure_base_url` | **Azure Speech**: https://portal.azure.com → Speech resource |
| (по умолчанию) **Edge TTS** | Бесплатно, без ключа |

### H. Публикация

| Что | Где получить |
|-----|--------------|
| `youtube_client_secret_file` (JSON, OAuth Desktop) | **Google Cloud Console** → *APIs & Services → Credentials* → OAuth client ID (тип **Desktop**); включить **YouTube Data API v3**. https://console.cloud.google.com/apis/credentials |
| `upload_post_api_key` + `upload_post_username` | **Upload-Post** (TikTok/Instagram): https://upload-post.com |

---

## Требования

| Компонент | Минимум | Рекомендуется |
|-----------|---------|---------------|
| Python | 3.11 | 3.11–3.12 |
| Node.js | 18 | 20+ (для Storybeam-фронта) |
| RAM | 4 GB | 16+ GB |
| ffmpeg | системный | системный, путь через `ffmpeg_path` |

---

## Установка

```shell
git clone https://github.com/kukhtik/MPT.git
cd MPT

# Python-зависимости (рекомендуется uv)
uv python install 3.11
uv sync --frozen
# либо: python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

# Фронтенд Storybeam
cd frontend && npm install && cd ..

# Конфиг
cp config.example.toml config.toml   # затем заполни ключи (см. раздел 🔑 выше)
```

---

## Запуск (все три сервиса)

> Порт API задаётся ключами верхнего уровня `listen_host` / `listen_port` (по умолчанию `8080`). Если 8080 занят — поставь, напр., `8081`, и **синхронно** поправь цель прокси в `frontend/vite.config.ts`.

**1. API-сервер**
```shell
.venv/bin/python main.py          # http://127.0.0.1:8080  (Swagger: /docs)
```

**2. Storybeam (фронтенд)**
```shell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173    # http://127.0.0.1:5173
```
Открой http://127.0.0.1:5173 и введи в форме значение `[app].api_key`.

**3. Telegram-бот**
```shell
# в config.toml: [telegram] enabled = true, bot_token = "..."
.venv/bin/python run_telegram_bot.py
```
> ⚠️ У одного бот-токена может быть **только один** активный поллер. Не запускай вторую копию (другой терминал/сервер) — оба начнут ловить `Conflict: terminated by other getUpdates`.

**4. Гео-туннель (РФ/СНГ)** — до запуска API/бота:
```shell
sh run.sh        # поднимает SSH-SOCKS на 127.0.0.1:1080
```

---

## Авторизация API

Все ручки `/api/v1/*` защищены заголовком **`X-Api-Key`** (`Depends(verify_token)` на каждом роутере).
- Ожидаемое значение — `config.app.api_key`.
- Если `api_key` пустой → API отвечает `500 "api_key is not configured"`.
- Неверный/отсутствующий ключ → `401`.
- Storybeam подставляет ключ автоматически (хранит в localStorage); Telegram-клиент — из конфига.

---

## Story pipeline (AI-видео)

Режим `video_source = "story"` — «истории-напоминания»: **хук → конкретная история с деталями → мораль**.

1. `research.py` — факты из Wikipedia (грузит источник, чтобы LLM не выдумывал).
2. `llm.generate_documentary_script` — сценарий по источнику (один угол, без «воды»).
3. `llm.generate_storyboard` — раскадровка.
4. `llm.review_storyboard` — **факт-чек + арт-дирекшн**: убирает анахронизмы/выдумки, держит единый стиль, прячет слабые места ИИ.
5. `image_gen.py` — картинки в едином стиле.
6. `story.py` — оживление (image-to-video) либо Ken Burns (ffmpeg zoompan).
7. Монтаж `assemble_ffmpeg`: нормализация + переходы (xfade dissolve) + субтитры + аудио.
8. (опц.) `localize.make_multilang` — переозвучка под другие языки с переиспользованием визуала.

**Пресеты стиля:** `cinematic_parable`, `oil_painting`, `realistic_film`, `flat_illustration`, `soviet`.

### Премиум-стек (Gemini + Veo + ElevenLabs) — ключи в `config.toml`
```toml
gemini_image_model  = "gemini-3.1-flash-image"        # Nano Banana 2 (grounding, единый стиль)
story_i2v_provider  = "veo"
veo_model           = "veo-3.1-lite-generate-preview" # Veo Lite i2v (дёшево; GA: veo-3.0-fast-generate-001)
story_i2v_scenes    = 99                              # сколько первых сцен оживлять (99 = все; 2 = только хук)
story_factcheck     = true                            # review_storyboard перед генерацией
assembler           = "ffmpeg"                        # сборка без OOM
story_transition    = "dissolve"
subtitle_provider   = "whisper"                       # faster-whisper (точнее по таймингу)
story_style_prompt  = "flat_illustration"
```
> Дефолты в коде — стабильные GA-модели (`gemini-2.5-flash-image`, `veo-3.0-fast`). Премиум-модели (NB2, Veo Lite) включаются ключами выше. См. также комментарии в `config.example.toml`.

---

## Режимы `video_source`

| Значение | Описание |
|----------|----------|
| `pexels` | Поиск бесплатных видео на Pexels. |
| `pixabay` | Поиск бесплатных видео на Pixabay. |
| `local` | Локальные видеоматериалы. |
| `story` | AI-картинки в едином стиле + анимация (Gemini/Veo либо Kling/MiniMax/Ken Burns). |

---

## Публикация

**YouTube** (`config.toml`):
```toml
[app]
youtube_client_secret_file = "youtube_client_secret.json"
youtube_token_file = "storage/youtube_token.json"
youtube_privacy_status = "private"   # private | unlisted | public
```
Первичная авторизация:
```shell
PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth
```

**TikTok / Instagram** (через Upload-Post):
```toml
[app]
upload_post_enabled = true
upload_post_api_key = "..."
upload_post_username = "..."
upload_post_platforms = ["tiktok", "instagram"]
```

---

## REST API (основные ручки)

`POST /api/v1/videos` · `/api/v1/batch` · `/api/v1/scripts` · `/api/v1/terms` · `/api/v1/subtitle` · `/api/v1/audio` ·
`GET|POST /api/v1/genres` (+ `PUT|DELETE /{id}`) · `GET|PUT /api/v1/prompts` · `POST /api/v1/advisor` · `POST /api/v1/topics` ·
`GET|POST /api/v1/musics` · `GET|POST /api/v1/video_materials` · `GET /api/v1/voices` · `POST /api/v1/voices/preview` ·
`GET /api/v1/tasks` (+ `/{id}`, `DELETE`, `POST /{id}/translate`) · `POST /api/v1/social-metadata` ·
`GET /api/v1/youtube/status` · `POST /api/v1/youtube/upload` · `GET /api/v1/stream|download/{path}` ·
`GET /api/v1/config` · `PUT /api/v1/config`. Полный список — в `/docs`.

---

## Доп. документация

- `SPEC.md` — спецификация VideoFactory (pipeline + orchestrator + factory).
- `AUDIT_REPORT.md` — аудит SPEC.md.
- `docs/analysis/DEAD_CODE_INVENTORY.md` — карта REST API и неиспользуемого кода.
- `docs/analysis/SECURITY_AUDIT.md` — аудит безопасности.
- `docs/analysis/ECONOMICS_SHORTS_VS_LONG.md` — экономика short vs long.

---

## Лицензия

[MIT](LICENSE)

## Благодарности

- Оригинал: [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo)
- FastAPI, React/Vite, Streamlit, ffmpeg, faster-whisper, python-telegram-bot, uv.
