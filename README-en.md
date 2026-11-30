# Storybeam

**Storybeam** is a self-hosted short-video studio. Give it a topic or a ready script, and it assembles a finished vertical video: stock footage, voice-over, subtitles, music and ffmpeg composition. LLMs and generative video models are optional.

---

## What works today

| Feature | Free / local | Key or paid plan required |
|---|---|---|
| Pexels / Pixabay stock footage | ✅ free tier | Pexels/Pixabay API key |
| Edge TTS voice-over | ✅ no key | — |
| Edge subtitles | ✅ no key | — |
| Whisper subtitles | ✅ local CPU/GPU | GPU recommended |
| Composition, Ken Burns, transitions | ✅ ffmpeg | — |
| Ready script + search terms | ✅ manual, no LLM | — |
| Script / terms / topic generation | Ollama locally | OpenAI, Gemini, DeepSeek, Qwen, Grok, Azure, etc. |
| AI images for the story pipeline | Pollinations (best-effort) | Gemini, MiniMax |
| AI video / character animation | Ken Burns | Luma, MiniMax, Kling, Viggle, Veo |
| YouTube upload | — | Google OAuth |
| TikTok / Instagram | — | Upload-Post |
| Telegram bot | — | BotFather token |

> **Zero-cost path:** pass `video_script` and `video_terms` explicitly. Storybeam then skips every LLM call and every paid API — only Pexels/Pixabay, Edge TTS and ffmpeg are used. This exact path is exercised in [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

---

## Quick start

### Requirements

- Python **3.11–3.12**
- `ffmpeg` on `PATH`
- Node.js **20+** and npm (frontend build only)

```bash
git clone https://github.com/kukhtik/MoneyPrinterTurbo.git
cd MoneyPrinterTurbo

python3.11 -m venv .venv
.venv/bin/pip install -e .
# or: uv sync
```

### Configure

```bash
cp config.example.toml config.toml
```

Minimal free setup:

```toml
[app]
api_key = "change-me-to-a-long-random-string"
video_source = "pexels"
pexels_api_keys = ["YOUR_PEXELS_KEY"]
subtitle_provider = "edge"
```

Get a free Pexels key at <https://www.pexels.com/api/>. See [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) for every section.

### Build the web UI

```bash
cd frontend
npm ci
npm run build      # outputs to ../resource/public
cd ..
```

### Run

```bash
./start_storybeam.sh
# UI + API: http://127.0.0.1:8080
# Swagger:  http://127.0.0.1:8080/docs
```

The UI asks for the `api_key` from `config.toml` on first launch.

### Development mode

```bash
cd frontend
npm run dev
# http://127.0.0.1:5173, /api proxied to 127.0.0.1:8080
```

---

## Architecture

```
React + Vite (frontend/)
        │ X-Api-Key
        ▼
FastAPI (app/asgi.py) ── in-process queue ──► task pipeline
                                                script → terms → materials
                                                → TTS → subtitles → ffmpeg
                                                → storage/tasks/<id>/final-*.mp4
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### Pipelines

- **Stock** (`video_source = "pexels" | "pixabay" | "local"`): search and download clips, cut, voice-over, subtitles, music, compose.
- **Story** (`video_source = "story"`): script → storyboard → AI images → animation (Luma/MiniMax/Kling/Ken Burns) → voice-over → compose. Paid models are optional; Ken Burns runs locally.
- **Custom audio** (`custom_audio_file`): use a ready track instead of TTS; subtitles are disabled.

---

## UI

- **Create** — topic, genre, script, video parameters, voice, subtitles, live log.
- **Library** — tasks, statuses, playback and downloads.
- **Prompts** — system/user prompts and preview.
- **Settings** — providers, keys, voices, configuration.

The legacy Streamlit UI (`webui/`) is still available via `webui.sh` / `run.sh`; React is the primary interface.

---

## API

Every `/api/v1/*` route requires the `X-Api-Key` header. Generated files under `/tasks/*` are protected too.

```bash
curl -s http://127.0.0.1:8080/api/v1/config \
  -H "X-Api-Key: $STORYBEAM_API_KEY"
```

### Zero-cost generation

```bash
curl -s -X POST http://127.0.0.1:8080/api/v1/videos \
  -H "X-Api-Key: $STORYBEAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "video_subject": "Mountain morning",
    "video_script": "Fog lifts slowly from the valley. The first sunlight touches the peaks. The air rings with silence.",
    "video_terms": ["mountain sunrise", "misty forest", "aerial mountains"],
    "video_source": "pexels",
    "video_aspect": "9:16",
    "video_clip_duration": 3,
    "video_count": 1,
    "voice_name": "en-US-AriaNeural-Female",
    "subtitle_enabled": true
  }'
```

Poll `GET /api/v1/tasks/{task_id}`; fetch the result with `GET /api/v1/stream/{path}` or `/api/v1/download/{path}`.

Full reference: [`docs/API.md`](docs/API.md) or `/docs`.

---

## Providers

- **Stock:** Pexels, Pixabay, local files.
- **TTS:** Edge (free), Azure, SiliconFlow, Gemini TTS, Pollinations.
- **LLM:** OpenAI, Gemini, DeepSeek, Qwen, Moonshot, Grok, Azure, OneAPI, AIHubMix, Ollama, Ollama Cloud, ModelScope, MiMo, optional g4f.
- **AI video:** Luma, MiniMax, Kling, Viggle, Google Veo, local Ken Burns fallback.

---

## Publishing

- **YouTube:** OAuth client secret + `POST /api/v1/youtube/upload`, status at `GET /api/v1/youtube/status`.
- **TikTok / Instagram:** Upload-Post (`upload_post_enabled`, `upload_post_api_key`, `upload_post_username`, `upload_post_platforms`).
- **Telegram:** `[telegram] enabled = true`, `bot_token`, then `python run_telegram_bot.py`.

---

## Limitations

- A GPU is optional for the stock pipeline; Whisper and Seed-VC are faster on GPU.
- Paid providers (Gemini, Luma, MiniMax, Kling, Viggle, Veo) are not exercised without keys and balance. Their code paths exist, but real generation depends on your account and region.
- YouTube and Upload-Post need external accounts and were not tested in this environment.
- The task queue is in-process: after an API restart, unfinished tasks must be started again. Finished task metadata is persisted to `storage/state/tasks.json`, so the Library survives a restart.

---

## Verification

See [`docs/VERIFICATION.md`](docs/VERIFICATION.md) for the live audit: API, UI, auth, and a zero-cost end-to-end render.

```bash
env -u PYTHONPATH .venv/bin/python -m pytest test -q
```

---

## Documentation

| Document | Contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | components, pipeline, storage, security |
| [`docs/API.md`](docs/API.md) | endpoints, auth, examples |
| [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md) | `config.toml` reference |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | run, logs, build, troubleshooting |
| [`docs/VERIFICATION.md`](docs/VERIFICATION.md) | what was tested and how |
| [`docs/GPU_DOCKER_DEPLOYMENT.md`](docs/GPU_DOCKER_DEPLOYMENT.md) | GPU/Docker |
| [`docs/PHASE3_WEBUI_PLAN.md`](docs/PHASE3_WEBUI_PLAN.md) | UI history and decisions |

---

## License

MIT. See [`LICENSE`](LICENSE).
