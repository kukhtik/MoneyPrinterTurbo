# Storybeam — Configuration

Storybeam reads `config.toml` from the project root. Start from the template:

```bash
cp config.example.toml config.toml
```

`config.toml` is git-ignored. Never commit real keys.

## Access and network

`[app]`

| Key | Default | Meaning |
|---|---|---|
| `api_key` | `""` | Local API/UI key. Empty → API returns `500 api_key is not configured`. |
| `listen_host` | `127.0.0.1` | Bind address. Use `0.0.0.0` only for LAN access. |
| `listen_port` | `8080` | API and UI port. |
| `hide_config` | `false` | Hide the settings panel in the UI. |
| `tls_verify` | `true` | Verify TLS for external APIs/downloads. Keep on. |

CORS is denied unless `CORS_ALLOWED_ORIGINS` is set in the environment:

```bash
CORS_ALLOWED_ORIGINS=http://127.0.0.1:5173 ./start_storybeam.sh
```

## Video pipeline

`[app]`

| Key | Default | Meaning |
|---|---|---|
| `video_source` | `pexels` | `pexels`, `pixabay`, `local`, `story` |
| `video_aspect` | `9:16` | `9:16` or `16:9` |
| `video_clip_duration` | `5` | Seconds per source clip |
| `video_count` | `1` | Variants per task |
| `video_concat_mode` | `random` | `random` or `sequential` |
| `video_transition_mode` | none | Transition preset |
| `subtitle_provider` | `edge` | `edge` or `whisper` |
| `voice_name` | `en-AU-NatashaNeural-Female` | Default voice id |
| `bgm_type` | `random` | `random`, `file`, `none` |
| `bgm_volume` | `0.2` | Background music volume |
| `edge_tts_timeout` | `30` | Edge TTS request timeout, seconds |

`[whisper]`

| Key | Meaning |
|---|---|
| `model_size` | faster-whisper model, e.g. `large-v3-turbo` |
| `device` | `cpu` or `cuda` |
| `compute_type` | `int8`, `float16`, … |
| `model_dir` | Local model directory |

Whisper models download from Hugging Face on first use. On CPU this is slower;
`edge` subtitles need no model and no GPU.

## Stock providers

`[app]`

```toml
pexels_api_keys = ["KEY1", "KEY2"]
pixabay_api_keys = ["KEY"]
```

Both are free tiers. Multiple Pexels keys rotate to avoid rate limits.
Keys are only used for `video_source = "pexels"` / `"pixabay"`.

`video_source = "local"` reads files from `storage/local_videos/`.

## LLM providers

`[app].llm_provider` selects the text backend:

| Value | Key(s) |
|---|---|
| `openai` | `openai_api_key`, optional `openai_base_url`, `openai_model_name` |
| `gemini` | `gemini_api_key`, `gemini_model_name` |
| `deepseek` | `deepseek_api_key` |
| `qwen` | `qwen_api_key` |
| `moonshot` | `moonshot_api_key` |
| `grok` | `grok_api_key` |
| `azure` | `azure_api_key`, `azure_base_url`, `azure_model_name` |
| `oneapi` | `oneapi_api_key`, `oneapi_base_url` |
| `aihubmix` | `aihubmix_api_key` |
| `ollama` | `ollama_base_url`, `ollama_model_name` — no key |
| `ollama_cloud` | `ollama_cloud_api_key` |
| `modelscope` | `modelscope_api_key` |
| `mimo` | `mimo_api_key` |
| `litellm` | LiteLLM gateway settings |
| `g4f` | optional extra, disabled by default |

The LLM is **not called** when the request already contains both
`video_script` and `video_terms`.

## Voice providers

- **Edge TTS** — default, free, no key. Voice ids look like
  `ru-RU-DmitryNeural-Male`, `en-US-AriaNeural-Female`.
- **Azure Speech** — `[azure] speech_key`, `speech_region`.
- **SiliconFlow** — `[siliconflow] api_key`.
- **Gemini TTS** — `gemini_api_key`, `gemini_tts_model`,
  `gemini_tts_style`. Paid Gemini API.
- **Pollinations** — `pollinations_api_key` optional, best-effort.

## Story pipeline

`[app]`

| Key | Meaning |
|---|---|
| `story_style_prompt` | Preset name or custom English prompt |
| `story_image_providers` | Fallback chain, e.g. `["minimax","pollinations","openai","kling"]` |
| `story_animate_providers` | `["kling","minimax"]`; falls back to Ken Burns |
| `story_animate_timeout` | Seconds per animation call |
| `story_i2v_provider` | `veo` to use Google Veo |
| `veo_model` | Veo model id |
| `story_i2v_scenes` | How many scenes to animate; `99` = all |
| `story_factcheck` | Run fact-check/review before generation |
| `assembler` | `ffmpeg` (default) or `moviepy` |
| `story_transition` | `dissolve` or `none` |
| `image_gen_max_images` | Safety cap per run |
| `image_gen_min_interval` | Throttle between image calls |
| `gemini_image_model` | Gemini image model id |
| `minimax_image_model`, `minimax_i2v_model` | MiniMax models |
| `kling_image_model`, `kling_video_model`, `kling_video_mode` | Kling models |
| `pollinations_image_model` | Pollinations image model |

`image_provider` / `animate_provider` in the request can override the chain.

## Publication

`[app]` — YouTube:

```toml
youtube_client_secret_file = "youtube_client_secret.json"
youtube_token_file = "storage/youtube_token.json"
youtube_privacy_status = "private"
youtube_category_id = "22"
youtube_tags = ""
```

`[app]` — Upload-Post (TikTok/Instagram):

```toml
upload_post_enabled = true
upload_post_api_key = "..."
upload_post_username = "..."
upload_post_platforms = ["tiktok", "instagram"]
upload_post_auto_upload = false
```

`[telegram]`:

```toml
enabled = true
bot_token = "123456:ABC..."
```

Only one bot poller may run per token.

## Proxy

`[proxy]`

```toml
http = "socks5h://127.0.0.1:1080"
https = "socks5h://127.0.0.1:1080"
```

Used for external API calls when set. Local UI traffic is unaffected.
Gemini may require a supported-region egress; without it, Gemini calls fail but
the free stock pipeline still works.

## UI

`[ui]`

| Key | Meaning |
|---|---|
| `hide_logs` | Hide the live log panel |
| `subtitle_position` | `top`, `bottom`, `center`, `custom` |
| `custom_position` | Position percentage for `custom` |

## Minimal free configuration

```toml
[app]
api_key = "long-random-string"
listen_host = "127.0.0.1"
listen_port = 8080
video_source = "pexels"
pexels_api_keys = ["YOUR_KEY"]
subtitle_provider = "edge"
voice_name = "ru-RU-DmitryNeural-Male"
```

This is enough for the zero-cost path described in
[`VERIFICATION.md`](VERIFICATION.md).
