# MoneyPrinterTurbo — Code-Level Security Audit

> **Generated:** 2026-06-22 · automated Phase 1 analysis (code-level, static).
> Scope: `app/`, `main.py`, dependency manifests. The pre-existing `AUDIT_REPORT.md`
> audits the SPEC design doc; THIS report audits the real code.

---

## Executive Summary

| Severity | Count |
|----------|-------|
| CRITICAL | 2 |
| HIGH | 9 |
| MEDIUM | 10 |
| LOW | 6 |
| **Total** | **27** |

### Top 3 Risks

1. **Secret in URL (CRITICAL — story.py:440, llm.py:452):** The Google Gemini API key is appended as a query parameter (`?key={api_key}`) to every video download URL, and the Baidu Ernie access token is appended as `?access_token={token}` to every inference URL. Both keys flow into proxy logs, access logs, and `Referer` headers in plaintext. Combined with TLS verification being user-disableable, this is a full credential exfiltration path.

2. **Unauthenticated API with 0.0.0.0 binding (CRITICAL):** Authentication is explicitly commented out in both API routers (`video.py:37-38`, `llm.py:16-17`), and the server defaults to binding `0.0.0.0:8080`. Any host on the network can generate videos (consuming LLM quota), upload arbitrary files, delete tasks, and access all outputs — with no credential required.

3. **All API secrets serialized into error messages (HIGH — material.py:43-44):** `get_api_key()` dumps the entire `config.app` dict — containing every API key, Redis password, and provider secret — into the `ValueError` message when any key is missing. This propagates into logs, exception trackers (Sentry), and potentially API error responses.

---

## Findings by Severity

### CRITICAL

#### C-1 — Gemini API Key Appended to Download URL
**File:** `app/services/story.py:439-440`
```python
sep = "&" if "?" in uri else "?"
return _download_to(f"{uri}{sep}key={api_key}", output_path)
```
**Impact:** The Gemini API key is embedded as a URL query parameter. Every outbound HTTPS request to download a Veo-generated video carries `?key=<secret>` in the URL, which is logged by any HTTP proxy/load balancer, the CDN/server access logs on Google's side, application logs if the URL is printed on error, and `Referer` headers on any redirect.
**Fix:** Pass the key as a request header instead: add `headers={"x-goog-api-key": api_key}` to the `_download_to()` call.

#### C-2 — No Authentication on Any API Endpoint; Default Bind to 0.0.0.0
**Files:** `app/controllers/v1/video.py:36-38`, `app/controllers/v1/llm.py:16-17`, `app/config/config.py:175` / `main.py:12`
```python
# video.py:36-38
# 认证依赖项
# router = new_router(dependencies=[Depends(base.verify_token)])
router = new_router()
```
```python
# config.py:175
listen_host = _cfg.get("listen_host", "0.0.0.0")
```
**Impact:** `verify_token` is intentionally commented out in both routers. Every endpoint — video generation, BGM/material upload, task deletion via `shutil.rmtree`, task output download — is fully open to unauthenticated callers. The server defaults to binding all network interfaces.
**Fix:** Uncomment the `dependencies=[Depends(base.verify_token)]` router in both. Change default `listen_host` to `"127.0.0.1"`. Require a non-empty `api_key` (see M-7).

### HIGH

#### H-1 — Full Config Object (All Secrets) Serialized into Error Message
**File:** `app/services/material.py:42-44`
```python
raise ValueError(
    f"\n\n##### {cfg_key} is not set #####\n\nPlease set it in the config.toml file: {config.config_file}\n\n"
    f"{utils.to_json(config.app)}"
)
```
**Impact:** `utils.to_json(config.app)` serializes the entire app config — `pexels_api_keys`, `pixabay_api_keys`, `viggle_api_key`, `gemini_api_key`, `redis_password`, all LLM credentials — into the exception. Captured by loguru, Sentry/Datadog, possibly API responses. Any misconfigured key dumps all others.
**Fix:** Name only the missing key: `raise ValueError(f"Config key '{cfg_key}' is not set. Edit: {config.config_file}")`.

#### H-2 — SSRF: Unvalidated URLs from External API Responses Used in Downloads
**Files:** `story.py:143` (Kling), `:226` (MiniMax), `:366` (Seedance), `:440` (Veo); `material.py:103` (Pexels), `:159` (Pixabay), `:404-421` (Viggle); `luma.py:134`; `image_gen.py:56`
```python
video_url = poll_data.get("cdn_url")
video_response = requests.get(video_url, timeout=300)
```
**Impact:** URLs from API JSON responses are fetched without scheme/host validation. A compromised upstream, MITM (esp. with `tls_verify=false`), or DNS rebinding can return `http://169.254.169.254/...` (cloud metadata), loopback, or `file://`. For Seedance, the `Authorization` header is forwarded to whatever host `status_url` resolves to.
**Fix:** Validate download URLs against an allow-list of known-good HTTPS domains; block RFC-1918, link-local (169.254.x.x), loopback.

#### H-3 — Ernie (Baidu) Credentials Sent as URL Query Parameters
**File:** `app/services/llm.py:443-452`
```python
response = requests.post("https://aip.baidubce.com/oauth/2.0/token",
    params={"grant_type": "client_credentials", "client_id": api_key, "client_secret": secret_key})
access_token = response.json().get("access_token")
url = f"{base_url}?access_token={access_token}"
```
**Impact:** `client_id`/`client_secret` and the resulting `access_token` all sit in URL query strings → plaintext in proxy/server logs.
**Fix:** Use `data=` for the token endpoint; pass `access_token` as `Authorization: Bearer` header.

#### H-4 — Path Traversal via Unsanitized `task_id` in `shutil.rmtree`
**File:** `app/controllers/v1/video.py:217-227`
```python
current_task_dir = os.path.join(tasks_dir, task_id)
if os.path.exists(current_task_dir):
    shutil.rmtree(current_task_dir)
```
**Impact:** `task_id` is a raw URL path param. `os.path.join(tasks_dir, "../../x")` resolves outside the task dir; `shutil.rmtree` deletes it. `task_id` is attacker-settable via the `X-Task-Id` header (`base.py:10`). With C-2 (no auth) this is a network-accessible recursive delete.
**Fix:** `re.fullmatch(r'[a-zA-Z0-9_-]{8,64}', task_id)` or use the existing `file_security.resolve_path_within_directory()` before `rmtree`.

#### H-5 — CORS Wildcard with `allow_credentials=True`
**File:** `app/asgi.py:56-64`
```python
origins = cors_allowed_origins_str.split(",") if cors_allowed_origins_str else ["*"]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
```
**Impact:** Default `allow_origins=["*"]` + `allow_credentials=True` documents an unsafe intent; any origin-specific allowlisting paired with credentials + `methods=["*"]` enables full CSRF.
**Fix:** Default to `origins = []` (deny) when unset; require explicit opt-in. Drop `allow_credentials=True` since auth is header-based, not cookie-based.

#### H-6 — Static File Mount with `follow_symlink=True` on Task Directory
**File:** `app/asgi.py:67-69`
```python
app.mount("/tasks", StaticFiles(directory=task_dir, html=True, follow_symlink=True), name="")
```
**Impact:** Symlinks inside `storage/tasks/` are traversed → arbitrary file serving over HTTP. `html=True` enables directory listing, leaking all task IDs/filenames to anonymous visitors.
**Fix:** Remove `follow_symlink=True`; set `html=False` unless browsing is intentional.

#### H-7 — FFmpeg `subtitle_path` in Filter-Complex String with Insufficient Escaping
**File:** `app/services/story.py:708-711`
```python
sp = subtitle_path.replace(":", "\\:")
fc.append(f"[{vlast}]subtitles='{sp}'[vout]")
```
**Impact:** Only `:` is escaped; single quotes, backslashes, and filter delimiters (`;`, `,`, `[`, `]`) are not. A path with `'` breaks the quoting boundary → FFmpeg filter-graph injection.
**Fix:** `sp = subtitle_path.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")`.

#### H-8 — Redis Connection URL Contains Plaintext Password
**File:** `app/controllers/v1/video.py:41-50`
```python
redis_url = f"redis://:{_redis_password}@{_redis_host}:{_redis_port}/{_redis_db}"
```
**Impact:** Unset password → `redis://:None@...` (malformed, may be logged on error). Set password → embedded in a loggable DSN. Default `redis_password=""` means Redis is unauthenticated.
**Fix:** Build the client with kwargs: `redis.Redis(host=..., port=..., db=..., password=_redis_password or None)`.

#### H-9 — TLS Certificate Verification Disableable via Config
**Files:** `story.py:67-71`, `material.py:22-36`, `image_gen.py:37-41`, `music_gen.py:32-36`
```python
def _get_tls_verify() -> bool:
    return bool(config.app.get("tls_verify", True))
```
**Impact:** `tls_verify=false` disables SSL validation for all outbound requests → every header-borne API key interceptable. Combined with C-1/H-3 (keys already in URLs) → full exfiltration channel.
**Fix:** Remove the full-disable option; if needed for on-prem, scope to a custom CA bundle path.

### MEDIUM

- **M-1 — API error bodies in exceptions** (`story.py:118,182,345,419`): `r.text[:300]` of upstream errors logged at ERROR; may echo auth headers/request IDs. Log status only; body at DEBUG.
- **M-2 — Seedance auth header forwarded to API-controlled URLs** (`story.py:347-359`): credential-forwarding SSRF. Validate `status_url`/`response_url` host before attaching `Authorization`.
- **M-3 — HF token written to `os.environ`** (`story.py:293-294,456-457`): visible via `/proc/<pid>/environ`, APM agents. Prefer `huggingface_hub.login(token=...)` or restore prior value.
- **M-4 — Redis keys lack namespace prefix** (`state.py:118-133`): raw `task_id` keys; `scan` walks all keys in a shared DB. Prefix `mpt:task:` and scope scans.
- **M-5 — No upload size limit** (`video.py:263-280,310-335`): reads whole file into memory; no cap → disk/OOM DoS. Check `file.size`; enforce max.
- **M-6 — No `max_length` on free-text schema fields** (`schema.py:73-104`): `video_subject`, `video_script`, `voice_name`, `bgm_file`, `video_source` unbounded; some feed FS paths/LLM. Add `Field(max_length=...)`, `Literal[...]` for `video_source`.
- **M-7 — `verify_token` passes on empty `api_key`** (`base.py:21-23`): unconfigured `api_key=""` provides no security even if auth re-enabled. Require non-empty `api_key` at startup; guard `token is None`.
- **M-8 — `ffmpeg_path`/`imagemagick_path` not identity-verified** (`config.py:191-197`): only `os.path.isfile`. If config is writable, redirects all processing to an arbitrary exe. Verify via `-version`.
- **M-9 — Full Cloudflare response logged at INFO** (`llm.py:438-439`): `logger.info(result)` records all inference output + request metadata. Log status + preview at DEBUG.
- **M-10 — `g4f` (unofficial GPT4Free) optional dep** (`pyproject.toml`): ToS-violating, supply-chain risk. Already gated behind `enable_g4f`; remove from optional deps, document as unsupported.

### LOW

- **L-1 — `X-Task-Id` header unsanitized (log injection)** (`base.py:9-13`): newline/ANSI injection; also feeds H-4. Sanitize/validate.
- **L-2 — Unquoted filename in `Content-Disposition`** (`video.py:393-394`): RFC 6266 violation; header param injection if user-derived. Quote + escape.
- **L-3 — `ast.literal_eval` on Redis values without length guard** (`state.py:143-146`): deep/long literals → CPU/stack exhaustion on shared Redis. Add length guard.
- **L-4 — Viggle `job_id` interpolated into URL path** (`material.py:393-396`): validate format before use.
- **L-5 — Pixabay key logged in full URL at INFO** (`material.py:129-132`): redact `key=` before logging.
- **L-6 — Outdated/unmaintained deps** (`requirements.txt`): `pyyaml==6.0.3`, `pydub==0.25.1`, `socksio==1.0.0`. No known active CVEs; add `pip/uv audit` to CI.

---

## Findings Index

| ID | Sev | File | Line(s) | Summary |
|----|-----|------|---------|---------|
| C-1 | CRIT | story.py | 439-440 | Gemini API key in `?key=` URL |
| C-2 | CRIT | video.py, llm.py, config.py | 37-38, 16-17, 175 | No auth on any endpoint; 0.0.0.0 bind |
| H-1 | HIGH | material.py | 42-44 | Full config (all secrets) in error message |
| H-2 | HIGH | story.py, material.py, luma.py, image_gen.py | multiple | SSRF via unvalidated URLs from API responses |
| H-3 | HIGH | llm.py | 443-452 | Ernie creds + access_token in URL query params |
| H-4 | HIGH | video.py | 217-227 | Path traversal via `task_id` → `shutil.rmtree` |
| H-5 | HIGH | asgi.py | 56-64 | CORS wildcard + `allow_credentials=True` |
| H-6 | HIGH | asgi.py | 67-69 | `follow_symlink=True` + dir listing on task dir |
| H-7 | HIGH | story.py | 708-711 | FFmpeg filter-graph injection via subtitle path |
| H-8 | HIGH | video.py | 41-48 | Redis DSN plaintext password; unauth by default |
| H-9 | HIGH | story/material/image_gen/music_gen | multiple | TLS verification disableable via config |
| M-1 | MED | story.py | 118,182,345,419 | Raw API error bodies in exceptions |
| M-2 | MED | story.py | 347-359 | Seedance auth header forwarded to API URLs |
| M-3 | MED | story.py | 293-294,456-457 | HF token written to process env |
| M-4 | MED | state.py | 118-133 | Redis keys lack namespace prefix |
| M-5 | MED | video.py | 263-280,310-335 | No upload file size limit (DoS) |
| M-6 | MED | schema.py | 73-104 | No `max_length` on free-text fields |
| M-7 | MED | base.py | 21-23 | `verify_token` passes when api_key empty |
| M-8 | MED | config.py | 191-197 | ffmpeg/imagemagick path not identity-verified |
| M-9 | MED | llm.py | 438-439 | Full Cloudflare response logged at INFO |
| M-10 | MED | pyproject.toml | — | `g4f` unofficial GPT4Free supply-chain risk |
| L-1 | LOW | base.py | 9-13 | `X-Task-Id` header log injection |
| L-2 | LOW | video.py | 393-394 | Unquoted filename in Content-Disposition |
| L-3 | LOW | state.py | 143-146 | `ast.literal_eval` without length guard |
| L-4 | LOW | material.py | 393-396 | Viggle `job_id` unvalidated in URL |
| L-5 | LOW | material.py | 129-132 | Pixabay key logged in full URL |
| L-6 | LOW | requirements.txt | — | Outdated/unmaintained deps |
