# Storybeam — Operations

## Ports

| Service | Default | Notes |
|---|---|---|
| API + built UI | `8080` | `main.py` / `start_storybeam.sh` |
| Vite dev server | `5173` | `npm run dev`, proxies `/api` and `/tasks` to 8080 |
| Streamlit legacy | `8501` | `webui.sh` |
| Telegram bot | — | outbound only |

## First run

```bash
python3.11 -m venv .venv
.venv/bin/pip install -e .

cp config.example.toml config.toml
# set [app].api_key, pexels_api_keys

cd frontend
npm ci
npm run build
cd ..

./start_storybeam.sh
```

Check:

```bash
curl -s http://127.0.0.1:8080/api/v1/system/status \
  -H "X-Api-Key: $STORYBEAM_API_KEY"
```

Open <http://127.0.0.1:8080> and enter the same key.

## Start / stop

```bash
./start_storybeam.sh                 # foreground, port 8080
.venv/bin/python main.py             # same without the launcher wrapper
```

```bash
curl -X POST http://127.0.0.1:8080/api/v1/shutdown \
  -H "X-Api-Key: $STORYBEAM_API_KEY"
```

`start_storybeam.sh` unsets `PYTHONPATH` before starting. This matters in WSL and
CI, where a foreign `PYTHONPATH` can point at another Python's `site-packages`
and break imports inside the project venv.

If the process is orphaned:

```bash
pkill -f "uvicorn app.asgi:app"
ss -tlnp | grep 8080
```

## Frontend build

```bash
cd frontend
npm ci
npm run build
```

Vite writes to `../resource/public`, which `app/asgi.py` serves at `/`.
A build into the old `public/` directory would not be served — verify
`frontend/vite.config.ts` still has `outDir: "../resource/public"`.

Development:

```bash
cd frontend
npm run dev
```

## Logs

- API: stdout/stderr of `start_storybeam.sh`; loguru format.
- Task logs: `GET /api/v1/tasks/{task_id}` → `data.logs` (ring buffer, last 200 lines).
- Vite: terminal running `npm run dev`.
- Telegram: stdout of `run_telegram_bot.py`.

## Tests

Offline suite:

```bash
env -u PYTHONPATH .venv/bin/python -m pytest test -q
```

Some legacy tests make real network calls without a timeout and can hang in a
restricted environment. Run targeted files first:

```bash
env -u PYTHONPATH .venv/bin/python -m pytest \
  test/services/test_video_range.py \
  test/services/test_asgi_task_auth.py \
  test/services/test_custom_audio_path.py -q
```

## Docker

```bash
docker compose up --build
```

The API listens on `8080`; the Streamlit UI on `8501`. For GPU Whisper use
`docker-compose.gpu.yml` and the NVIDIA container runtime. See
[`GPU_DOCKER_DEPLOYMENT.md`](GPU_DOCKER_DEPLOYMENT.md).

## Troubleshooting

### `api_key is not configured` (500)

Set `[app].api_key` in `config.toml` and restart.

### UI loads but every request is 401

The key in `localStorage` differs from `config.toml`. Clear site data or use the
“change key” action in the UI, then enter the current key.

### Video files 401 in the browser

`/tasks/*` and `/api/v1/stream|download` require `X-Api-Key`. Plain `<video src>`
tags cannot send headers; the React UI must fetch media with the header (blob
URL) or use an authenticated fetch wrapper. See `docs/VERIFICATION.md` for the
current status of this path.

### `No ffmpeg exe could be found`

Install ffmpeg and ensure it is on `PATH`, or set `[app].ffmpeg_path`.

### Build succeeds but the UI is the old page

Check that Vite wrote to `resource/public` and restart the API. Hard-refresh the
browser (cache).

### Gemini calls fail

Gemini needs a supported-region egress. Configure `[proxy]` or run without Gemini;
the stock pipeline with Edge TTS does not need it.

### Whisper model download fails

Download the model manually and point `[whisper].model_dir` at it, or use
`subtitle_provider = "edge"`.

### Port already in use

Change `[app].listen_port`, or stop the old process:

```bash
ss -tlnp | grep 8080
pkill -f "uvicorn app.asgi:app"
```

## Backup

Back up:

- `config.toml` (contains secrets)
- `storage/tasks/` (generated videos)
- `resource/songs/`, `resource/fonts/` (custom assets)

Do **not** commit any of these to git.
