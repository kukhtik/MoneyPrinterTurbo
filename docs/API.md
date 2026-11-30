# Storybeam — HTTP API

Base URL: `http://127.0.0.1:8080`
Interactive schema: `/docs` (Swagger), `/openapi.json`.

## Authentication

Every `/api/v1/*` route and every generated file under `/tasks/*` requires:

```
X-Api-Key: <value of [app].api_key from config.toml>
```

- Missing or wrong key → `401`.
- `api_key` empty in config → `500` with `api_key is not configured`.
- The browser UI stores the key in `localStorage` and sends the header.
- The Telegram client reads the same key from config.
- `OPTIONS` requests bypass the `/tasks` middleware for CORS preflight.

CORS is denied by default. To allow a browser origin, set
`CORS_ALLOWED_ORIGINS=https://example.com` before starting the API.

## Task lifecycle

`POST /api/v1/videos` returns a `task_id` immediately. Poll
`GET /api/v1/tasks/{task_id}`; `state` is one of:

| Value | Meaning |
|---|---|
| `4` | processing |
| `1` | complete |
| `-1` | failed |

`progress` is 0–100. `data.videos` contains public paths such as
`/tasks/<task_id>/final-1.mp4`. Fetch them with the stream/download routes below;
both accept the leading `/tasks/` form. Task metadata is snapshotted to
`storage/state/tasks.json`, so the Library survives an API restart. In-flight
tasks do not resume.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/config` | Current configuration (secrets filtered) |
| PUT | `/api/v1/config` | Update allowed configuration fields |
| GET | `/api/v1/system/status` | CPU/RAM/disk/GPU summary |
| GET | `/api/v1/voices` | Available TTS voices |
| POST | `/api/v1/voices/preview` | Synthesize a short voice sample |
| GET | `/api/v1/fonts` | Subtitle fonts |
| GET | `/api/v1/musics` | Background music files |
| POST | `/api/v1/musics` | Upload music |
| GET | `/api/v1/video_materials` | Local source clips |
| POST | `/api/v1/video_materials` | Upload a source clip |
| POST | `/api/v1/uploads` | Generic upload |
| GET | `/api/v1/llm/providers` | Supported LLM providers |
| GET | `/api/v1/ollama/models` | Models exposed by Ollama |
| GET | `/api/v1/genres` | Genre/template list |
| POST | `/api/v1/genres` | Create a genre |
| PUT | `/api/v1/genres/{id}` | Update a genre |
| DELETE | `/api/v1/genres/{id}` | Delete a genre |
| GET | `/api/v1/prompts` | Prompt overrides |
| PUT | `/api/v1/prompts` | Save prompt overrides |
| POST | `/api/v1/prompts/preview` | Render a prompt preview |
| POST | `/api/v1/scripts` | Generate a script only |
| POST | `/api/v1/terms` | Generate search terms only |
| POST | `/api/v1/topics` | Generate topic ideas |
| POST | `/api/v1/advisor` | Creative advisor |
| POST | `/api/v1/social-metadata` | Title/description/hashtags per platform |
| POST | `/api/v1/videos` | Create a video task |
| POST | `/api/v1/batch` | Create several tasks |
| GET | `/api/v1/batch/{batch_id}` | Batch status |
| GET | `/api/v1/tasks` | Paginated task list |
| GET | `/api/v1/tasks/{task_id}` | Task status, progress, logs, result |
| DELETE | `/api/v1/tasks/{task_id}` | Delete task artifacts |
| POST | `/api/v1/tasks/{task_id}/translate` | Start translation/localization |
| GET | `/api/v1/translate/{job_id}` | Translation job status |
| POST | `/api/v1/subtitle` | Generate subtitles/audio only |
| POST | `/api/v1/audio` | Generate audio only |
| GET | `/api/v1/stream/{path}` | Stream a generated file (Range supported) |
| GET | `/api/v1/download/{path}` | Download a generated file |
| GET | `/api/v1/youtube/status` | YouTube OAuth/config status |
| POST | `/api/v1/youtube/upload` | Upload a finished video to YouTube |
| POST | `/api/v1/shutdown` | Stop the API process |

## Create a video

```bash
curl -s -X POST http://127.0.0.1:8080/api/v1/videos \
  -H "X-Api-Key: $STORYBEAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "video_subject": "Mountain morning",
    "video_script": "Fog lifts slowly from the valley. The first sunlight touches the peaks.",
    "video_terms": ["mountain sunrise", "misty forest"],
    "video_source": "pexels",
    "video_aspect": "9:16",
    "video_clip_duration": 3,
    "video_count": 1,
    "voice_name": "en-US-AriaNeural-Female",
    "subtitle_enabled": true
  }'
```

Important `VideoParams` fields:

| Field | Default | Notes |
|---|---|---|
| `video_subject` | required | Topic/title |
| `video_script` | `""` | Non-empty → no LLM script call |
| `video_terms` | `null` | Non-empty → no LLM terms call; string or list |
| `video_source` | `pexels` | `pexels`, `pixabay`, `local`, `story` |
| `video_aspect` | `9:16` | `9:16` or `16:9` |
| `video_clip_duration` | `5` | Seconds per clip |
| `video_count` | `1` | Number of variants |
| `voice_name` | `en-AU-NatashaNeural-Female` | Edge/Azure voice id |
| `subtitle_enabled` | `true` | Burn subtitles |
| `subtitle_provider` | config | `edge` or `whisper` (config-level) |
| `bgm_type` | `random` | `random`, `file`, `none` |
| `custom_audio_file` | `null` | Confined path; disables TTS/subtitles |
| `genre_id` | `null` | Applies genre prompt overrides |

Story-only fields: `style_prompt`, `image_provider`, `animate_provider`,
`music_mode`, `music_prompt`, `fiction`.

## Poll and fetch

```bash
curl -s http://127.0.0.1:8080/api/v1/tasks/<task_id> \
  -H "X-Api-Key: $STORYBEAM_API_KEY"

curl -s -D - -o /tmp/out.mp4 \
  http://127.0.0.1:8080/api/v1/stream/tasks/<task_id>/final-1.mp4 \
  -H "X-Api-Key: $STORYBEAM_API_KEY" \
  -H "Range: bytes=0-1023"
```

`200` for a full file, `206` with `Content-Range` for a valid partial request,
`416` for an invalid or unsatisfiable `Range`.

## Errors

```json
{"status": 400, "message": "field required", "data": [...]}
```

| Code | Meaning |
|---|---|
| `400` | Validation error |
| `401` | Missing/wrong API key |
| `404` | Task/file not found |
| `416` | Invalid Range |
| `500` | Server error, including unconfigured API key |
