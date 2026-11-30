# Storybeam — Architecture

## Components

| Layer | Path | Role |
|---|---|---|
| Web UI | `frontend/` | React 18 + TypeScript + Vite. Built into `resource/public/`, served by FastAPI at `/`. |
| API | `app/asgi.py`, `app/controllers/v1/` | FastAPI application, `/api/v1/*` JSON routes, `/tasks/*` media files, `/docs`. |
| Task manager | `app/controllers/manager/`, `app/services/task.py` | Creates a task, runs the pipeline in a background thread, stores status/progress/logs. |
| Pipeline | `app/services/` | Script, terms, materials, TTS, subtitles, music, composition. |
| State | `app/services/state.py` | File-backed task metadata in `storage/state/tasks.json`; Redis when `enable_redis = true`. |
| Storage | `storage/` | Task artifacts, temporary downloads, local source videos. |
| Legacy UI | `webui/` | Streamlit interface, kept for compatibility. |
| Telegram | `app/telegram/`, `run_telegram_bot.py` | Bot client for the REST API. |

## Request flow

```
Browser
  │  POST /api/v1/videos  (X-Api-Key)
  ▼
FastAPI controller
  │  validates VideoParams, creates task_id
  │  starts a background thread
  ▼
Task pipeline (app/services/task.py)
  1. script       generate_script()        LLM, or params.video_script verbatim
  2. terms        generate_terms()         LLM, or params.video_terms verbatim
  3. materials    material.download()      Pexels/Pixabay/local/story
  4. audio        voice.tts()              Edge/Azure/SiliconFlow/Gemini/Pollinations
  5. subtitles    subtitle.create()        Edge timestamps or faster-whisper
  6. music        resource/songs or generated
  7. compose      video.combine()          ffmpeg, transitions, overlays
  ▼
storage/tasks/<task_id>/
  script.txt · terms.txt · audio.mp3 · combined-*.mp4 · final-*.mp4 · subtitle.srt
```

Progress and log lines are written to the state store; the UI polls
`GET /api/v1/tasks/{task_id}`.

## Zero-cost path

`generate_script()` returns `params.video_script` unchanged when it is non-empty,
and `generate_terms()` does the same for `params.video_terms`. Therefore a request
with both fields never touches an LLM. With `video_source = "pexels"`,
`subtitle_provider = "edge"` and an Edge voice, the whole render uses only free
services: Pexels, Edge TTS and ffmpeg.

## Storage layout

```
storage/
├── tasks/<task_id>/          # per-task artifacts
│   ├── script.txt
│   ├── terms.txt
│   ├── audio.mp3
│   ├── subtitle.srt
│   ├── combined-1.mp4        # intermediate
│   └── final-1.mp4           # deliverable
├── temp/                     # downloaded stock clips, cleaned per task
└── local_videos/             # user-provided source clips (video_source=local)
```

`app/asgi.py` mounts `storage/tasks` at `/tasks` with `StaticFiles(html=False)`.
A middleware requires the API key for every `/tasks/...` request, because
StaticFiles is mounted outside the authenticated APIRouter.

## Security boundaries

- **API auth:** every `/api/v1/*` router uses `Depends(verify_token)`; the key is
  compared with `secrets.compare_digest`.
- **Generated files:** `/tasks/*` is protected by HTTP middleware using the same
  key. `OPTIONS` is allowed through for CORS preflight.
- **Path confinement:** `custom_audio_file` is resolved with `realpath` and must
  stay inside the task directory or `storage/temp`; otherwise TTS fallback is used.
- **SSRF:** image downloads call `assert_safe_download_url()` before fetching.
- **Range requests:** the stream endpoint parses `Range` itself and returns `416`
  for malformed or unsatisfiable ranges.
- **Secrets:** `config.toml`, `storage/`, `.env` are git-ignored. The example config
  contains empty placeholders only.

## Known architectural limits

- The task queue is an in-process thread per task. There is no durable job queue;
  a restart loses in-flight work.
- Completed task metadata is snapshotted to `storage/state/tasks.json`, so the
  Library survives a restart. In-flight work does not resume. Use Redis for
  horizontal scaling.
- Long ffmpeg jobs are CPU-bound; a GPU does not accelerate composition.
- Paid AI providers are optional integrations and are not covered by offline tests.
