# Phase 3 — WebUI Rewrite Plan (React + FastAPI)

> **Decisions (2026-06-22):** Stack = React 18 + TypeScript + Vite + Tailwind + shadcn/ui + TanStack Query. Scope = **full UX redesign** (not a 1:1 Streamlit port). Frontend lives in `frontend/`, built to `resource/public/` (already mounted by `app/asgi.py` at `/`). Auth via `X-Api-Key` in localStorage. Task progress via polling `GET /api/v1/tasks/{id}` plus a new server-side `log_lines` ring buffer. Work on branch `phase-3-webui`. Security backlog (H-7/8/9, MED/LOW) deferred until after Phase 3.

## Current WebUI feature inventory (Streamlit `webui/Main.py`, to be re-imagined)
- Language selector (zh-CN/HK/TW, de, en, fr, vi, th, tr; i18n JSON in `webui/i18n/`).
- Config/secrets panel: 18 LLM providers (api key / base url / model; ERNIE secret key; Cloudflare account id), Pexels/Pixabay keys, Azure speech key/region, SiliconFlow key, MiMo key, app flags.
- Video script: subject, script language, paragraph count, custom requirements, custom system prompt; generate script + keywords (LLM); editable script/keywords.
- Video settings: source (story/pexels/pixabay/local/…); story sub-panel (style, image generator, animate provider, BGM mode, music prompt); local upload; concat/transition/aspect/clip-duration/concurrency/encoder.
- Audio: TTS server, voice (filtered), voice preview, Azure/SiliconFlow/MiMo conditional keys, volume/rate, custom audio upload, BGM mode + volume.
- Subtitles: enable, font, position (+custom %), font color/size, stroke color/width, background toggle/color, rounded.
- Generate Video: validation, uploads, task start, live log + progress, inline result + download, social metadata.
- YouTube upload: per-video title/description/tags/privacy/schedule; regenerate SEO; upload.
- Batch generation: niche, count, schedule, interval, voice, upload toggle; live log + results.

## API gap analysis — NEW endpoints (M1)
Existing (keep): `POST /videos|/subtitle|/audio`, `GET/DELETE /tasks[/id]`, `GET/POST /musics`, `GET/POST /video_materials`, `GET /stream|/download`, `POST /scripts|/terms|/social-metadata`.

| New endpoint | Purpose |
|---|---|
| `GET /api/v1/config` | masked safe view of config |
| `PUT /api/v1/config` | partial update, write-allowlist, excludes auth api_key, `save_config()` |
| `GET /api/v1/fonts` | list resource/fonts `*.ttf|*.ttc` |
| `GET /api/v1/llm/providers` | provider ids + required fields |
| `GET /api/v1/voices?tts_server=` | voice list (local helpers, non-blocking) |
| `POST /api/v1/uploads` | generic multipart upload → server path |
| `POST /api/v1/voices/preview` | TTS preview (run blocking `voice.tts` in executor) → audio |
| `GET /api/v1/youtube/status` | configured/authorized flags |
| `POST /api/v1/youtube/upload` | upload (fails cleanly if not authorized) |
| `POST /api/v1/batch` + `GET /api/v1/batch/{id}` | background batch + progress |
| (task `log_lines`) | server-side ring buffer (cap 200) exposed via `GET /tasks/{id}` |

## Architecture
- `frontend/` Vite project; build `outDir: ../resource/public`, `base: '/'`; FastAPI serves it automatically (asgi.py mounts `resource/public/` at `/`).
- Dev: `python main.py` (:8080) + `npm run dev` (:5173) with Vite proxy `/api`,`/tasks` → :8080 (no CORS needed in dev).
- Auth: `X-Api-Key` from localStorage on every call; 401 → key-entry modal.
- Data: TanStack Query; task polling every ~2s until terminal state; `log_lines` shown live.
- Progress: polling (not SSE/WS) — simplest, proxy/Windows-friendly; upgrade later if needed.
- i18n: react-i18next, port the existing locale JSON.

## Milestones
- **M1 — API completeness.** New endpoints above + `log_lines`. *(M1a done: config/lookups/uploads + log buffer + batch-state scaffold, commit 28dbe5a. M1b: voices/preview + youtube + batch.)*
- **M2 — Scaffold + auth + config screen.** Vite/React/TS/Tailwind/shadcn, API client, i18n, settings screen.
- **M3 — Create-video flow + live progress.** Redesigned create UI, voice preview, uploads, progress + result.
- **M4 — Batch + YouTube.** Batch panel + polling; YouTube status/upload/schedule; task history.
- **M5 — i18n + production serve.** Wire all strings, build to `resource/public/`, smoke-test FastAPI-only.
- **M6 — Retire Streamlit.** Remove `webui/` + streamlit dep + scripts; update Docker/compose.

## Risks / open decisions
- **R1** task log streaming: solved via server-side `log_lines` ring buffer (no SSE).
- **R2** `voice.tts()` is blocking → preview endpoint must use `run_in_executor` (else event loop stalls).
- **R3** `custom_audio_file` needs a server path → upload-then-reference via `POST /uploads`; client-generated task_id.
- **R4** `PUT /config` write-allowlist must exclude auth `api_key` (lockout) — done in M1a.
- **R5** YouTube OAuth is interactive/one-time on the server; SPA cannot run it — detect `authorized=false` and instruct.
- **R6** batch is long-running/synchronous → background thread + batch-state polling.
- **R7** Streamlit can stay alive during transition (separate process); both writing `config.toml` may race.
- Routing/UX: full redesign → propose a UX concept for approval before building M2/M3 screens.
