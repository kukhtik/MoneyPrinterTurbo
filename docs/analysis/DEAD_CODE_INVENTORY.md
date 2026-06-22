# MoneyPrinterTurbo — Dead/Old-Code Inventory & REST API Surface

> **Generated:** 2026-06-22 · automated Phase 1 analysis.
> **Rule applied:** ALL third-party service integrations are KEPT, even if unused.
> A provider wired into a registry (`_ANIMATORS`, the LLM switch, voice providers) is
> NOT dead code. Only genuinely orphaned/duplicated/superseded code is flagged.
> Nothing has been deleted — this is an inventory for Phase 2.

---

## PART A — Dead/Old-Code Inventory

**Legend:** *Safe to remove* — verified orphaned (no imports/calls/registration). *Likely removable* — strong evidence, one ambiguity. *Needs review* — human judgment call.

### 1. Orphaned Modules (entire files) — SAFE TO REMOVE

- **`app/services/luma.py`** — No `import luma` / `from ...luma` anywhere. `LumaService` + `get_luma_service()` never consumed.
- **`app/services/kling.py`** — No import of `KlingService` anywhere. All active Kling logic is inline in `image_gen.py` (`kling_jwt_token`, `kling_headers`, `_kling_poll`, `_generate_kling`) and `story.py` (`_animate_kling`). **The Kling integration stays; this wrapper class is dead.**
- **`app/services/minimax.py`** — Same pattern. All active MiniMax logic inline across `image_gen.py`, `story.py`, `music_gen.py`, `llm.py`. **Integration stays; wrapper class is dead.**
- **`app/services/localize.py`** — No import anywhere. `make_multilang()`, `make_documentary()` never called.
- **`app/services/research.py`** — Only imported by `localize.py` (itself dead) → transitively dead.

### 2. Orphaned Controller — SAFE TO REMOVE
- **`app/controllers/ping.py`** — `router.py` includes only `video.router` and `llm.router`; `ping` router never registered → `/ping` permanently unreachable.

### 3. Orphaned Functions/Classes in Active Files — SAFE TO REMOVE
- **`app/models/exception.py` — `FileNotFoundException` (27-28)** — never raised/caught/imported (`HttpException` in the same file is heavily used; keep it).
- **`app/services/rate_limit.py` — `status()` (57-58)** — `rate_limit` callers use only `.guard()`; `.status` has zero callers.
- **`app/services/llm.py` — `generate_documentary_script()` (1199), `translate_narration()` (1220)** — only called from dead `localize.py` → transitively unreachable.

### 4. Dead Comments — SAFE TO REMOVE
- **`llm.py:188`** — commented `# api_key = config.app.get("openai_api_key")` (live code sets `api_key = "ollama"` below).
- **`llm.py:684-685`** — commented paragraph-slice logic.

### 5. LIKELY REMOVABLE
- **`app/services/viggle.py` — methods `generate_video()`, `check_status()`, `poll_and_download()`, `render_and_wait()`** — `material.py:14` imports `ViggleService` but uses only `.api_key`/`.base_url`; all HTTP calls are duplicated inline (`material.py:363,393,417`). `render_and_wait()` never called. Either reduce the class to a config holder, or refactor `material.py` to use the methods and drop the inline duplication.
- **`story.py` — `_animate_veo()` / `_animate_ltx()` unreachable via auto-discovery** — `_animate_providers()` (511-529) has `elif` branches for `kling/minimax/seedance/hf_svd` only; no `veo`/`ltx` branch. They're reachable only via explicit `preferred="veo"`/`"ltx"`. **This is a logic gap, not dead code — add the missing branches (with config-key checks); do NOT delete.**

### 6. Commented-Out Code — NEEDS REVIEW
- **`video.py:37`, `llm.py:16` — auth disabled** — `verify_token`/`get_api_key`/`api_key` config are all implemented but the dependency is commented out, leaving 15 endpoints unauthenticated. Keep the auth infra; decide: re-enable (Phase 2/3) or add an explicit "intentionally disabled for local dev" comment + flag.

### 7. Unused Imports (notable)
- **LIKELY:** `webui/Main.py` — `from uuid import UUID` (only `uuid4` used); `task.py` — redundant `from os import path`.
- **NEEDS REVIEW (large files, not fully verified):** `video.py` (`glob`, `itertools`, `io`, `gc`, `subprocess`, `redirect_stdout`); `utils/utils.py` (`locale`, `re`, `shutil`, `threading`); `webui/Main.py` (`webbrowser`).

### 8. Dependency File Divergence — NEEDS REVIEW
`requirements.txt` vs `pyproject.toml`: same 18 packages; two naming-format diffs (`edge_tts` vs `edge-tts`; `google.generativeai` vs `google-generativeai` — the dot form is non-standard). `pyproject.toml`+`uv.lock` is primary; `requirements.txt` is a pip-compat artifact. If kept, normalize names.

### 9. Orphaned/Stale Config Keys
- **`moonshot_base_url`** — DEAD KEY. `llm.py:186` hardcodes `https://api.moonshot.cn/v1`; the key is never read. (`hide_config` IS used — `webui/Main.py:221,232,234`.)
- **Latent bug (not dead code):** `config.py:150 save_config()` only persists `[app]/[azure]/[siliconflow]/[ui]`; runtime changes to `[whisper]`/`[proxy]` are silently lost.

### 10. Run Scripts — NEEDS REVIEW
- **`run.bat`** — hardcoded `wsl.exe bash -lc "cd /home/kukhtik/MoneyPrinterTurbo && ./run.sh"`; breaks for any other user. (`webui.bat`/`webui.sh` are fine — relative paths.)
- **`run.sh`** — 116-line SSH SOCKS5 tunnel manager for routing Gemini through a GCE VM; well-matched only to the original dev env.

### 11. Root-Level Artifacts — NEEDS REVIEW (do not delete without checking)
- `SPEC.md` (116 KB), `AUDIT_REPORT.md` (7.4 KB), `MoneyPrinterTurbo_documentation.docx` — planning/reference docs; keep unless superseded.
- `docs/PR_MERGE_RECORD_2026-04-02.md` — historical PR log; archivable. Rest of `docs/` is operational.

### Summary — Safe to Remove
| Item | File | Type |
|---|---|---|
| Entire file | `app/services/luma.py` | Orphaned module |
| Entire file | `app/services/kling.py` | Orphaned wrapper (integration stays) |
| Entire file | `app/services/minimax.py` | Orphaned wrapper (integration stays) |
| Entire file | `app/services/localize.py` | Orphaned module |
| Entire file | `app/services/research.py` | Transitively orphaned |
| Entire file | `app/controllers/ping.py` | Unregistered router |
| `FileNotFoundException` | `exception.py:27-28` | Dead class |
| `status()` | `rate_limit.py:57-58` | Dead function |
| `generate_documentary_script()` | `llm.py:1199` | Transitively dead |
| `translate_narration()` | `llm.py:1220` | Transitively dead |
| Commented lines | `llm.py:188, 684-685` | Dead comments |
| `moonshot_base_url` | `config.example.toml` | Dead config key |
| `from uuid import UUID` | `webui/Main.py` | Unused import |

---

## PART B — Current REST API Surface

All endpoints under `/api/v1` (prefix from `controllers/v1/base.py`), served by `app/asgi.py` via `main.py` (default `0.0.0.0:8080`). **Auth currently disabled** (`video.py:37`, `llm.py:16`).

### Video — `app/controllers/v1/video.py`
| Method | Path | Handler | Line |
|---|---|---|---|
| POST | `/api/v1/videos` | `create_video` | 115 |
| POST | `/api/v1/subtitle` | `create_subtitle` | 122 |
| POST | `/api/v1/audio` | `create_audio` | 129 |
| GET | `/api/v1/tasks` | `get_all_tasks` | 166 |
| GET | `/api/v1/tasks/{task_id}` | `get_task` | 180 |
| DELETE | `/api/v1/tasks/{task_id}` | `delete_video` | 212 |
| GET | `/api/v1/musics` | `get_bgm_list` | 235 |
| POST | `/api/v1/musics` | `upload_bgm_file` | 258 |
| GET | `/api/v1/video_materials` | `get_video_materials_list` | 282 |
| POST | `/api/v1/video_materials` | `upload_video_material_file` | 310 |
| GET | `/api/v1/stream/{file_path:path}` | `stream_video` | 337 |
| GET | `/api/v1/download/{file_path:path}` | `download_video` | 380 |

### LLM — `app/controllers/v1/llm.py`
| Method | Path | Handler | Line |
|---|---|---|---|
| POST | `/api/v1/scripts` | `generate_video_script` | 20 |
| POST | `/api/v1/terms` | `generate_video_terms` | 37 |
| POST | `/api/v1/social-metadata` | `generate_video_social_metadata` | 52 |

### Static Mounts — `app/asgi.py`
| Mount | Source |
|---|---|
| `/tasks` | `storage/tasks/` |
| `/` | `public/` |

### WebUI ⇄ API Gap (relevant to Phase 3 React rewrite)
`webui/Main.py` (Streamlit) bypasses the API and calls services in-process. Gaps with **no API endpoint** today:
- `voice.tts(...)` — voice preview
- `youtube_upload.upload_video(...)` — YouTube upload
- `batch.generate_and_schedule(...)` — batch scheduling

These three must be exposed as REST endpoints before/while building the React SPA.
