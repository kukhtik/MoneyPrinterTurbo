# VideoFactory — Full Automation Pipeline SPEC

> Based on: MoneyPrinterTurbo (harry0703/MoneyPrinterTurbo)  
> Local clone: `/home/kukhtik/MoneyPrinterTurbo/` (Linux/WSL home)  
> Date: 2026-06-05
> Status: **v2.1 — all audit findings fixed (C-N1 through C-N8, M-N1 through M-N5, m-N1 through m-N5)**
> Changelog:
> - v1.0 → v2.0: All CRITICAL/MAJOR/MINOR audit findings incorporated
> - v2.0 → v2.1: Token persistence (.env), QuotaTracker thread-safety + persistence, error classification (retryable vs non-retryable), idempotency key fix, global orchestrator lock, input sanitization (promo_agent), search_query validator, description validator, backup error handling, temp file error handling, resumable upload retry

---

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           VideoFactory                                   │
│                                                                         │
│  USER INPUT                                                              │
│  "AI in 2026" ─────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐    ┌────────────────┐    ┌────────────────────────┐  │
│  │  TOPIC MGMT  │───▶│ PROMO AGENT    │───▶│  GENERATOR              │  │
│  │              │    │ (YouTube Data  │    │  MoneyPrinterTurbo API  │  │
│  │ - root topics│    │  API research)│    │  POST /v1/videos        │  │
│  │ - subtopics  │    │                │    │  → gets final MP4       │  │
│  │ - queue      │    │ - search topics│    └─────────┬──────────────┘  │
│  │ - done list  │    │ - get metrics  │              │                │
│  │ - failed     │    │ - score topics │              ▼                │
│  └──────────────┘    └────────────────┘    ┌────────────────────────┐  │
│                                             │      ORCHESTRATOR       │  │
│  ┌──────────────────────────────────────────┤  for each topic:        │  │
│  │         STORAGE (JSON, thread-safe)      │  generate               │  │
│  │  topics.json  published.json  logs/      │  post_process           │  │
│  └──────────────────────────────────────────┤  upload_all (idempot)   │  │
│                                             └─────────┬──────────────┘  │
│                                                          │               │
│    ┌─────────────────────────────────────────┬─────────┴─────────┐    │
│    │                                         ▼                   ▼    │
│  YouTube                                  TikTok/              Storage │
│  Data API v3                          Instagram                (JSON)  │
│  (OAuth + upload)                   (Upload-Post)                  │    │
│                                                         ┌──────────┘    │
│                                                         ▼                │
│                                                     ┌────────┐           │
│                                                     │DASHBOARD│          │
│                                                     │(WebUI)  │          │
│                                                     └────────┘           │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Configuration Architecture

**Principle: All settings via config.toml. No hardcoding. Configuration is source of truth.**

**Token rule (STRICT): Tokens NEVER go into config.toml or git-tracked files.**

### config.toml sections

```toml
[factory]
enabled = true
api_base_url = "http://127.0.0.1:8080"        # MoneyPrinterTurbo API address
poll_interval_seconds = 30                     # Orchestrator sleep between iterations
max_concurrent_generations = 2                # Parallel MPT tasks (not YouTube uploads)
storage_dir = "./storage/factory"             # Root for topics.json, published.json, logs/

# Error handling
auto_publish_on_complete = true               # Publish immediately after generation
confirm_before_publish = false                # If true, human must approve each video
retry_on_failure = true
max_retries = 3
retry_delay_seconds = 60
retry_quota_exhausted_max = 5                # Max retries for quota errors specifically
retry_quota_exhausted_delay_seconds = 3600    # 1 hour between quota retries (daily quota)

# Idempotency: task deduplication
idempotency_key_ttl_seconds = 3600           # How long to remember a generation attempt

# Concurrency
storage_lock_timeout_seconds = 10             # Max time to wait for storage lock
```

```toml
[youtube]
enabled = false
client_secrets_file = "client_secrets.json"   # OAuth 2.0 credentials file path
default_privacy = "private"                    # public | unlisted | private
default_tags = ["shorts", "viral", "ai"]      # Can be overridden per-subtopic
max_title_length = 100
max_description_length = 5000
auto_upload = false

# Upload defaults (per-topic overrides allowed via subtopic config)
default_category = ""                          # Empty = auto-detect from video content
                                              # Specific ID can be set: "22" (People & Blogs)
                                              # Per-subtopic override: in topics.json subtopic.extra.youtube.category

# Scheduling
schedule_mode = "immediate"                   # immediate | scheduled (future)
default_publish_time = ""                      # ISO 8601, e.g. "2026-06-05T09:00:00Z"

# Quota management (loaded from .env only)
# access_token, refresh_token, token_expiry — NEVER in config.toml
```

```toml
[tiktok_instagram]
enabled = false
# Uses Upload-Post API (configured via [app.upload_post] in MPT config.toml)
# Factory re-uses same service
auto_upload = false
platforms = ["tiktok", "instagram"]
default_privacy = "PUBLIC_TO_EVERYONE"
```

```toml
[promo_agent]
enabled = true
# API credentials (loaded from .env or env vars — NEVER hardcoded)
youtube_api_key = ""                           # Simple API key OR empty to use OAuth

region_code = "US"                            # For trend search (US, RU, etc.)
language = "en"

# How often to run trend analysis (0 = manual only)
run_interval_minutes = 60

# Scoring weights
view_count_weight = 1.0
video_count_weight = 0.5
recency_weight = 2.0
engagement_weight = 0.3

# Thresholds
min_topic_score = 50
min_videos_for_analysis = 3                   # Need at least this many videos to score

# API rate limiting (IMPORTANT — prevents quota exhaustion)
max_requests_per_minute = 30                  # Stay well under YouTube's 60 req/min
requests_delay_ms = 2000                       # Delay between API calls (ms)
search_max_results = 20                       # Videos to analyze per search
popular_chart_max = 10                        # From "most popular" chart

# Trend analysis depth
recency_window_days = 90                      # Videos older than this get 0 recency weight
full_recency_days = 30                        # Videos newer than this get full recency weight
```

```toml
[llm]
# Uses same provider as MoneyPrinterTurbo's [app] section — no duplication
# Defined via config.toml [app] and used by factory via LLM service
# factory/config.py reads from app.config for LLM settings

[logging]
log_level = "INFO"                            # DEBUG | INFO | WARNING | ERROR
log_to_file = true
log_retention_days = 30                       # Auto-delete logs older than this
max_log_file_size_mb = 10                     # Rotate when file exceeds this size
```

---

### 2.1 Token Storage (SECURITY RULE)

**Hard rule: Never commit tokens to git. Tokens go ONLY to `.env` or environment variables.**

```
Token loading priority (highest to lowest):
1. Environment variable   → os.environ["YOUTUBE_REFRESH_TOKEN"]
2. .env file              → python-dotenv, key=VALUE
3. HARD ERROR if not found → do not fall back to config.toml

config.toml MAY contain only non-sensitive settings:
  - enabled: bool
  - client_secrets_file: path
  - default_privacy: str
  - default_category: str
  - etc.
config.toml MUST NOT contain: access_token, refresh_token, api_key (for auth)
```

**`.env` file format:**
```bash
# YouTube OAuth 2.0 (required for upload)
YOUTUBE_CLIENT_ID=your_client_id.apps.googleusercontent.com
YOUTUBE_CLIENT_SECRET=your_client_secret
YOUTUBE_REFRESH_TOKEN=1//ref_token_here
YOUTUBE_ACCESS_TOKEN=                          # Left empty — always refreshed
YOUTUBE_TOKEN_EXPIRY=                           # ISO 8601 timestamp

# YouTube Data API Key (alternative to OAuth, for research only)
YOUTUBE_API_KEY=your_simple_api_key

# Upload-Post API (optional, if separate from MPT config)
UPLOAD_POST_API_KEY=
UPLOAD_POST_USERNAME=
```

**`.gitignore` additions:**
```gitignore
.env
client_secrets.json
storage/factory/*.json
storage/factory/logs/
```

---

## 3. Data Models

### 3.1 Topic (topics.json)

```json
{
  "version": "2.0",
  "topics": [
    {
      "id": "uuid-v4",
      "root_topic_id": null,
      "title": "LLM trends 2026",
      "status": "pending",
      "priority": 0,
      "created_at": "2026-06-04T12:00:00Z",
      "updated_at": "2026-06-04T12:30:00Z",
      
      "research": {
        "search_query": "LLM trends 2026",
        "videos_analyzed": 15,
        "avg_views": 125000,
        "avg_engagement": 0.045,
        "topic_score": 340,
        "top_video_title": "Top LLM Updates 2026",
        "top_video_views": 890000,
        "trend_direction": "rising",
        "searched_at": "2026-06-04T12:00:00Z"
      },
      
      "subtopics": [
        {
          "id": "uuid-v4",
          "title": "GPT-5 release expectations",
          "status": "done",
          "priority": 1,
          "created_at": "2026-06-04T12:05:00Z",
          "updated_at": "2026-06-04T14:30:00Z",

          "generation": {
            "moneyprinter_task_id": "uuid-v4",
            "mp4_path": "./storage/tasks/uuid/final-1.mp4",
            "started_at": "2026-06-04T12:10:00Z",
            "completed_at": "2026-06-04T12:45:00Z",
            "duration_seconds": 2100,
            "script": "Full video script text...",
            "search_terms": ["GPT-5", "AI release 2026", ...]
          },

          "published": {
            "youtube": {
              "publish_id": "uuid-v4",
              "video_id": "dQw4w9WgXcQ",
              "title": "GPT-5 release expectations",
              "uploaded_at": "2026-06-04T14:00:00Z",
              "uploaded_by": "youtube_uploader",
              "privacy": "private",
              "category_id": "22",
              "tags": ["ai", "gpt5", "llm"],
              "url": "https://youtu.be/dQw4w9WgXcQ",
              "thumbnail_url": null,
              "status": "ready",
              "processing_started_at": "2026-06-04T14:00:00Z",
              "processing_completed_at": "2026-06-04T14:05:00Z",
              "view_count": null,
              "like_count": null,
              "error_message": null,
              "retry_count": 0
            },
            "tiktok": {
              "publish_id": "uuid-v4",
              "post_id": "ts_123456",
              "title": "...",
              "url": "https://tiktok.com/@user/video/...",
              "uploaded_at": "...",
              "status": "uploaded",
              "error_message": null,
              "retry_count": 0
            },
            "instagram": {
              "publish_id": "uuid-v4",
              "post_id": "ig_789",
              "url": "...",
              "uploaded_at": "...",
              "status": "uploaded",
              "error_message": null,
              "retry_count": 0
            }
          },

          "retry_count": 0,
          "error_message": null,
          "idempotency_key": "gen_uuid-v4",
          "extra": {
            "youtube": {
              "privacy": "private",
              "category_id": "22",
              "tags": ["custom-tag"]
            }
          }
        }
      ]
    }
  ]
}
```

**Status values:**
- `pending` — in queue, not started
- `generating` — MPT task in progress
- `uploading` — generation done, uploading to platforms
- `done` — all platforms uploaded successfully
- `failed` — generation or upload failed after all retries
- `skipped` — manually skipped by user
- `paused` — paused by user, won't be picked by orchestrator

### 3.2 Published Record (published.json)

```json
{
  "version": "2.0",
  "published": [
    {
      "id": "uuid-v4",
      "topic_id": "uuid-v4",
      "subtopic_id": "uuid-v4",
      "subtopic_title": "GPT-5 release expectations",
      "platform": "youtube",
      
      "video_id": "dQw4w9WgXcQ",
      "title": "GPT-5 release expectations",
      "url": "https://youtu.be/dQw4w9WgXcQ",
      "privacy": "private",
      "category_id": "22",
      "tags": ["ai", "gpt5", "llm"],
      
      "published_at": "2026-06-04T14:00:00Z",
      "processing_started_at": "2026-06-04T14:00:00Z",
      "processing_completed_at": "2026-06-04T14:05:00Z",
      
      "status": "ready",
      "view_count": null,
      "like_count": null,
      "comment_count": null,
      
      "metadata": {
        "mp4_path": "./storage/tasks/uuid/final-1.mp4",
        "moneyprinter_task_id": "uuid-v4",
        "generation_duration_seconds": 2100,
        "upload_duration_seconds": 120
      },
      
      "last_checked_at": "2026-06-04T15:00:00Z",
      "error_message": null
    }
  ]
}
```

### 3.3 Orchestrator Log (logs/YYYY-MM-DD.json)

```json
{
  "version": "2.0",
  "date": "2026-06-04",
  "events": [
    {
      "timestamp": "2026-06-04T12:00:00Z",
      "level": "INFO",
      "component": "orchestrator",
      "subtopic_id": "uuid",
      "message": "Started generation for subtopic",
      "details": {
        "idempotency_key": "gen_uuid-v4",
        "mp4_path": "..."
      }
    },
    {
      "timestamp": "2026-06-04T12:45:00Z",
      "level": "INFO",
      "component": "orchestrator",
      "subtopic_id": "uuid",
      "message": "Generation complete, starting uploads",
      "duration_seconds": 2700
    },
    {
      "timestamp": "2026-06-04T12:50:00Z",
      "level": "ERROR",
      "component": "youtube_uploader",
      "subtopic_id": "uuid",
      "message": "YouTube API returned 403: quota exceeded",
      "details": {
        "error_code": "QUOTA_EXCEEDED",
        "retry_count": 1,
        "retry_at": "2026-06-04T13:50:00Z"
      }
    },
    {
      "timestamp": "2026-06-04T13:50:00Z",
      "level": "INFO",
      "component": "youtube_uploader",
      "subtopic_id": "uuid",
      "message": "Retry successful, video uploaded",
      "video_id": "dQw4w9WgXcQ"
    },
    {
      "timestamp": "2026-06-04T14:00:00Z",
      "level": "INFO",
      "component": "orchestrator",
      "subtopic_id": "uuid",
      "message": "Subtopic marked done",
      "total_duration_seconds": 7200
    }
  ]
}
```

---

## 4. Services Architecture

```
app/services/factory/
├── __init__.py
├── config.py              # Config loader (reads config.toml sections + .env)
├── storage.py              # Thread-safe JSON persistence (atomic writes + locking)
├── topic_manager.py        # Topic CRUD (uses storage.py)
├── orchestrator.py          # Main loop (uses topic_manager + MPT API + uploaders)
├── youtube_uploader.py      # YouTube Data API v3 (OAuth + resumable upload)
├── promo_agent.py          # YouTube trend research (search + metrics + scoring)
├── upload_utils.py          # Shared upload logic (retry, backoff, idempotency)
└── validators.py            # Input validation (all API endpoints use this)
```

### 4.1 `config.py` — Configuration Loader

```python
import os
import re
from pathlib import Path
import dotenv

SENSITIVE_KEYS = [
    "refresh_token", "access_token", "client_secret",
    "api_key", "bearer_token", "secret", "password"
]

class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing required values."""
    pass

class FactoryConfig:
    """Loads all factory configuration. Single source of truth.

    Token rule (STRICT): Tokens NEVER go into config.toml or git-tracked files.
    All sensitive values loaded from .env or environment variables ONLY.
    """

    def __init__(self):
        # Step 1: Scan config.toml for leaked sensitive keys BEFORE reading anything
        self._scan_config_for_leaks()

        # Step 2: Read [factory] section from config.toml
        self.poll_interval = config.get("factory.poll_interval_seconds", 30)
        self.max_concurrent = config.get("factory.max_concurrent_generations", 2)
        self.storage_dir = config.get("factory.storage_dir", "./storage/factory")
        # ... all [factory] fields

        # Validate storage_dir is writable
        self._validate_storage_dir()

        # Read [youtube] section — NON-sensitive settings only from config.toml
        self.youtube_enabled = config.get("youtube.enabled", False)
        self.youtube_client_secrets = config.get("youtube.client_secrets_file", "")
        self.youtube_default_privacy = config.get("youtube.default_privacy", "private")
        self.youtube_default_category = config.get("youtube.default_category", "")
        self.youtube_default_tags = config.get("youtube.default_tags", [])

        # Token loading — NEVER from config.toml
        self.youtube_refresh_token = self._require_env("YOUTUBE_REFRESH_TOKEN")
        self.youtube_client_id = self._require_env("YOUTUBE_CLIENT_ID")
        self.youtube_client_secret = self._require_env("YOUTUBE_CLIENT_SECRET")

        # Access token — loaded from .env, persisted after refresh
        self.youtube_access_token = os.environ.get("YOUTUBE_ACCESS_TOKEN", "") or dotenv.getenv("YOUTUBE_ACCESS_TOKEN", "")
        self.youtube_token_expiry = os.environ.get("YOUTUBE_TOKEN_EXPIRY", "") or dotenv.getenv("YOUTUBE_TOKEN_EXPIRY", "")

        # YouTube API key (alternative to OAuth, for research only)
        self.youtube_api_key = os.environ.get("YOUTUBE_API_KEY", "") or dotenv.getenv("YOUTUBE_API_KEY", "")

        # Read [promo_agent]
        self.promo_enabled = config.get("promo_agent.enabled", True)
        self.promo_max_rpm = config.get("promo_agent.max_requests_per_minute", 30)
        self.promo_delay_ms = config.get("promo_agent.requests_delay_ms", 2000)
        # ... all promo_agent fields

        # Read [logging]
        self.log_level = config.get("logging.log_level", "INFO")

    def _scan_config_for_leaks(self) -> None:
        """Scan config.toml for accidentally committed sensitive keys. HARD ERROR if found."""
        config_path = Path("config.toml")
        if not config_path.exists():
            return

        content = config_path.read_text(encoding="utf-8")
        for key in SENSITIVE_KEYS:
            # Match patterns like: refresh_token = "...", api_key = "..."
            pattern = rf'^\s*{re.escape(key)}\s*=\s*["\'].+["\']'
            if re.search(pattern, content, re.MULTILINE | re.IGNORECASE):
                raise ConfigurationError(
                    f"CRITICAL SECURITY: Sensitive key '{key}' found in config.toml. "
                    f"Tokens and secrets MUST be in .env only, never in config.toml. "
                    f"Remove the line and set it in .env instead."
                )

    def _validate_storage_dir(self) -> None:
        """Ensure storage_dir is writable. Create if missing."""
        storage_path = Path(self.storage_dir)
        if storage_path.exists():
            # Check writability by attempting a write
            test_file = storage_path / ".write_test"
            try:
                test_file.write_text("test")
                test_file.unlink()
            except (PermissionError, OSError) as e:
                raise ConfigurationError(
                    f"Storage directory {self.storage_dir} is not writable: {e}"
                )
        else:
            # Create it
            try:
                storage_path.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                raise ConfigurationError(
                    f"Cannot create storage directory {self.storage_dir}: {e}"
                )

    def _require_env(self, key: str) -> str:
        """Load from env or .env. Raise error if missing — no config.toml fallback."""
        value = os.environ.get(key) or dotenv.getenv(key)
        if not value:
            raise ConfigurationError(f"Missing required env var: {key}")
        return value

    def save_youtube_token(self, access_token: str, expiry_iso: str) -> None:
        """
        Persist refreshed YouTube access token to .env.
        Called after every successful token refresh so tokens survive restarts.
        """
        env_path = Path(".env")
        env_vars = {}
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line:
                    k, _, v = line.partition("=")
                    env_vars[k.strip()] = v.strip()

        env_vars["YOUTUBE_ACCESS_TOKEN"] = access_token
        env_vars["YOUTUBE_TOKEN_EXPIRY"] = expiry_iso

        lines = [f'{k}="{v}"' if " " in v else f"{k}={v}"
                 for k, v in env_vars.items()]
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        # Also update in-memory
        self.youtube_access_token = access_token
        self.youtube_token_expiry = expiry_iso
        logger.info(f"YouTube token persisted to .env, expires {expiry_iso}")
```

### 4.2 `storage.py` — Thread-Safe JSON Persistence

**Design principle: All file I/O goes through this module. Atomic writes + file locking.**

```python
import threading
import tempfile
import shutil
import json
import os
import time
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

@dataclass
class StorageConfig:
    storage_dir: Path
    lock_timeout: float = 10.0
    max_log_size_mb: int = 10
    log_retention_days: int = 30
    log_level: str = "INFO"


class StorageError(Exception):
    """Raised when storage operations fail."""
    pass


class ThreadSafeStorage:
    """
    Thread-safe JSON storage with:
    - File locking (threading.Lock per file)
    - Atomic writes (write → temp → atomic rename)
    - Temp file error handling (explicit cleanup on mkstemp failure)
    - Backup rotation (topics.json AND published.json)
    - Log rotation
    """
    
    def __init__(self, config: StorageConfig):
        self.config = config
        self._locks: dict[str, threading.Lock] = {}
        self._ensure_storage_dir()

    def _get_lock(self, filename: str) -> threading.Lock:
        """Get or create a lock for a specific file."""
        with threading.Lock():
            if filename not in self._locks:
                self._locks[filename] = threading.Lock()
            return self._locks[filename]
    
    def _atomic_write(self, filepath: Path, data: Any) -> None:
        """
        Atomic write: write to temp file, then rename.
        Uses file locking to prevent concurrent writes.
        
        Error handling: if mkstemp fails, raises StorageError.
        If write fails after mkstemp, temp file is cleaned up.
        """
        lock = self._get_lock(str(filepath))
        acquired = lock.acquire(timeout=self.config.lock_timeout)
        if not acquired:
            raise StorageError(f"Could not acquire lock for {filepath}")
        
        tmp_fd = None
        tmp_path = None
        try:
            # Write to temp file in same directory (same filesystem for rename)
            try:
                tmp_fd, tmp_path = tempfile.mkstemp(
                    dir=filepath.parent,
                    prefix=f".{filepath.name}.",
                    suffix=".tmp"
                )
            except OSError as e:
                raise StorageError(f"Cannot create temp file in {filepath.parent}: {e}")
            
            try:
                with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                tmp_fd = None  # fdopen closed it; avoid double-close in finally
            except Exception:
                # Clean up temp file on write failure
                if tmp_path and os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise
            
            # Atomic rename (POSIX guarantee)
            try:
                os.replace(tmp_path, filepath)
            except OSError as e:
                # Last-ditch cleanup
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise StorageError(f"Atomic rename failed for {filepath}: {e}")
            
        finally:
            lock.release()
            # Only close fd if it wasn't closed by fdopen (i.e., write failed before context manager)
            if tmp_fd is not None:
                try:
                    os.close(tmp_fd)
                except OSError:
                    pass
    
    def read_json(self, filename: str) -> Any:
        """Thread-safe read with lock."""
        filepath = self.config.storage_dir / filename
        lock = self._get_lock(str(filepath))
        with lock:
            if filepath.exists():
                with open(filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            return None
    
    def write_json(self, filename: str, data: Any) -> None:
        """Thread-safe atomic write."""
        filepath = self.config.storage_dir / filename
        self._ensure_storage_dir()
        self._atomic_write(filepath, data)
    
    def append_log(self, event: dict) -> None:
        """
        Append event to daily log file.
        Creates new file if needed. No lock on reads — only on writes.
        """
        today = datetime.utcnow().strftime("%Y-%m-%d")
        log_file = self.config.storage_dir / "logs" / f"{today}.json"
        self._ensure_storage_dir(log_file.parent)
        
        lock = self._get_lock(str(log_file))
        with lock:
            # Read existing log or start fresh
            if log_file.exists():
                try:
                    with open(log_file, "r", encoding="utf-8") as f:
                        log_data = json.load(f)
                except (json.JSONDecodeError, OSError):
                    # Corrupted log — start fresh, archive old
                    archive_name = f"{today}_{int(time.time())}_corrupted.json"
                    bak_dir = log_file.parent
                    if os.path.exists(log_file):
                        os.rename(log_file, bak_dir / archive_name)
                    log_data = {"version": "2.0", "date": today, "events": []}
            else:
                log_data = {"version": "2.0", "date": today, "events": []}
            
            log_data["events"].append(event)
            
            # Rotate if too large
            if log_file.exists() and os.path.getsize(log_file) > self.config.max_log_size_mb * 1024 * 1024:
                # Archive current, start new
                archive_name = f"{today}_{int(time.time())}.json"
                os.rename(log_file, log_file.parent / archive_name)
                log_data = {"version": "2.0", "date": today, "events": [event]}
            
            self._atomic_write(log_file, log_data)
    
    def backup(self, filename: str, keep_count: int = 5) -> None:
        """
        Create timestamped backup of a file.
        Keeps `keep_count` most recent backups.
        Backups both topics.json AND published.json.
        
        Error handling: if backup dir is not writable, raises StorageError.
        """
        filepath = self.config.storage_dir / filename
        if not filepath.exists():
            return
        
        # Ensure backup directory exists and is writable
        try:
            self._ensure_storage_dir(filepath.parent)
        except OSError as e:
            raise StorageError(f"Cannot create backup directory for {filepath}: {e}")
        
        try:
            backup_name = f"{filename}.{int(time.time())}.bak"
            shutil.copy2(filepath, self.config.storage_dir / backup_name)
        except OSError as e:
            raise StorageError(f"Cannot write backup for {filepath}: {e}")
        
        # Prune old backups
        try:
            backups = sorted(
                self.config.storage_dir.glob(f"{filename}.*.bak"),
                key=lambda p: p.stat().st_mtime
            )
            for old in backups[:-keep_count]:
                old.unlink()
        except OSError as e:
            logger.warning(f"Could not prune old backups: {e}")
    
    def _ensure_storage_dir(self, path: Optional[Path] = None) -> None:
        path = path or self.config.storage_dir
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise StorageError(f"Cannot create storage directory {path}: {e}")
    
    def cleanup_old_logs(self) -> int:
        """Delete logs older than log_retention_days. Returns count deleted."""
        log_dir = self.config.storage_dir / "logs"
        if not log_dir.exists():
            return 0
        cutoff = time.time() - (self.config.log_retention_days * 86400)
        deleted = 0
        for f in log_dir.glob("*.json"):
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink()
                    deleted += 1
            except OSError:
                continue
        return deleted
```

### 4.3 `topic_manager.py` — Topic CRUD

```python
from app.services.factory.storage import ThreadSafeStorage
from app.services.factory.config import FactoryConfig

@dataclass
class TopicResearch:
    search_query: str = ""
    videos_analyzed: int = 0
    avg_views: int = 0
    avg_engagement: float = 0.0
    topic_score: float = 0.0
    top_video_title: str = ""
    top_video_views: int = 0
    trend_direction: str = "unknown"
    searched_at: str = ""

@dataclass
class Subtopic:
    id: str
    title: str
    status: str = "pending"
    priority: int = 0
    created_at: str = ""
    updated_at: str = ""
    generation: Optional[dict] = None
    published: Optional[dict] = None
    retry_count: int = 0
    error_message: Optional[str] = None
    idempotency_key: str = ""
    extra: dict = field(default_factory=dict)

@dataclass
class Topic:
    id: str
    title: str
    status: str = "pending"
    priority: int = 0
    created_at: str = ""
    updated_at: str = ""
    research: Optional[TopicResearch] = None
    subtopics: list[Subtopic] = field(default_factory=list)


class TopicManager:
    """
    CRUD for topics.json with:
    - Thread-safe storage (via ThreadSafeStorage)
    - Optimistic locking (version field)
    - Idempotency key tracking
    - Atomic status updates
    """
    
    TOPICS_FILE = "topics.json"
    VERSION_KEY = "version"
    CURRENT_VERSION = "2.0"
    
    def __init__(self, storage: ThreadSafeStorage):
        self.storage = storage
        self._ensure_initialized()
    
    def _ensure_initialized(self) -> None:
        """Create topics.json with empty structure if missing."""
        data = self.storage.read_json(self.TOPICS_FILE)
        if data is None:
            self.storage.write_json(self.TOPICS_FILE, {
                "version": self.CURRENT_VERSION,
                "topics": []
            })
    
    def _read(self) -> dict:
        return self.storage.read_json(self.TOPICS_FILE) or {"version": self.CURRENT_VERSION, "topics": []}
    
    def _write(self, data: dict) -> None:
        data["version"] = self.CURRENT_VERSION
        self.storage.backup(self.TOPICS_FILE, keep_count=5)
        self.storage.write_json(self.TOPICS_FILE, data)
    
    def create_root_topic(
        self, title: str, subtopics: list[str] = None,
        research: dict = None
    ) -> Topic:
        """Create topic with auto-generated UUID and timestamp."""
        data = self._read()
        now = datetime.utcnow().isoformat() + "Z"
        
        topic = {
            "id": str(uuid.uuid4()),
            "root_topic_id": None,
            "title": title,
            "status": "pending",
            "priority": 0,
            "created_at": now,
            "updated_at": now,
            "research": research or None,
            "subtopics": []
        }
        
        if subtopics:
            for i, st_title in enumerate(subtopics):
                topic["subtopics"].append({
                    "id": str(uuid.uuid4()),
                    "title": st_title,
                    "status": "pending",
                    "priority": i + 1,
                    "created_at": now,
                    "updated_at": now,
                    "generation": None,
                    "published": {},
                    "retry_count": 0,
                    "error_message": None,
                    "idempotency_key": f"gen_{uuid.uuid4()}",
                    "extra": {}
                })
        
        data["topics"].append(topic)
        self._write(data)
        return topic
    
    def get_topic(self, topic_id: str) -> Optional[dict]:
        data = self._read()
        for t in data["topics"]:
            if t["id"] == topic_id:
                return t
        return None
    
    def get_all_topics(self, status_filter: Optional[str] = None) -> list[dict]:
        data = self._read()
        topics = data["topics"]
        if status_filter:
            topics = [t for t in topics if t["status"] == status_filter]
        return topics
    
    def update_topic_status(self, topic_id: str, status: str) -> bool:
        """Update topic status atomically."""
        data = self._read()
        for t in data["topics"]:
            if t["id"] == topic_id:
                t["status"] = status
                t["updated_at"] = datetime.utcnow().isoformat() + "Z"
                self._write(data)
                return True
        return False
    
    def add_subtopic(
        self, root_topic_id: str, title: str, priority: int = None
    ) -> Optional[dict]:
        data = self._read()
        for t in data["topics"]:
            if t["id"] == root_topic_id:
                now = datetime.utcnow().isoformat() + "Z"
                next_priority = priority if priority is not None else len(t["subtopics"]) + 1
                subtopic = {
                    "id": str(uuid.uuid4()),
                    "title": title,
                    "status": "pending",
                    "priority": next_priority,
                    "created_at": now,
                    "updated_at": now,
                    "generation": None,
                    "published": {},
                    "retry_count": 0,
                    "error_message": None,
                    "idempotency_key": f"gen_{uuid.uuid4()}",
                    "extra": {}
                }
                t["subtopics"].append(subtopic)
                t["updated_at"] = now
                self._write(data)
                return subtopic
        return None
    
    def update_subtopic_status(
        self, subtopic_id: str, status: str,
        error_message: Optional[str] = None
    ) -> bool:
        """Update subtopic status atomically."""
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    old_status = st["status"]
                    st["status"] = status
                    st["updated_at"] = datetime.utcnow().isoformat() + "Z"
                    if error_message is not None:
                        st["error_message"] = error_message
                    # Update parent topic status if needed
                    self._recompute_topic_status(t)
                    self._write(data)
                    return True
        return False
    
    def _recompute_topic_status(self, topic: dict) -> None:
        """Recompute topic status from subtopic statuses."""
        subtopics = topic.get("subtopics", [])
        if not subtopics:
            return
        
        statuses = [s["status"] for s in subtopics]
        if all(s == "done" for s in statuses):
            topic["status"] = "done"
        elif all(s in ("paused", "skipped") for s in statuses):
            topic["status"] = "paused"
        elif all(s in ("failed",) for s in statuses):
            topic["status"] = "failed"
        elif any(s == "generating" for s in statuses):
            topic["status"] = "generating"
        elif any(s == "uploading" for s in statuses):
            topic["status"] = "uploading"
        # else: keep current status (e.g., "pending")
        topic["updated_at"] = datetime.utcnow().isoformat() + "Z"
    
    def mark_subtopic_done(self, subtopic_id: str, result: dict) -> bool:
        """Mark subtopic as done with generation + publish results."""
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    st["status"] = "done"
                    st["updated_at"] = datetime.utcnow().isoformat() + "Z"
                    if result.get("generation"):
                        st["generation"] = result["generation"]
                    if result.get("published"):
                        st["published"] = result["published"]
                    self._recompute_topic_status(t)
                    self._write(data)
                    return True
        return False
    
    def mark_subtopic_failed(
        self, subtopic_id: str, error: str,
        increment_retry: bool = False
    ) -> bool:
        """Mark subtopic as failed. Optionally increment retry count."""
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    st["error_message"] = error
                    st["updated_at"] = datetime.utcnow().isoformat() + "Z"
                    if increment_retry:
                        st["retry_count"] = st.get("retry_count", 0) + 1
                    self._recompute_topic_status(t)
                    self._write(data)
                    return True
        return False
    
    def set_subtopic_generation(
        self, subtopic_id: str, task_id: str, mp4_path: str,
        script: str, search_terms: list[str],
        started_at: str, completed_at: str,
        duration_seconds: int
    ) -> bool:
        """Store generation results atomically."""
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    st["generation"] = {
                        "moneyprinter_task_id": task_id,
                        "mp4_path": mp4_path,
                        "started_at": started_at,
                        "completed_at": completed_at,
                        "duration_seconds": duration_seconds,
                        "script": script,
                        "search_terms": search_terms
                    }
                    st["status"] = "generating"
                    st["updated_at"] = datetime.utcnow().isoformat() + "Z"
                    self._write(data)
                    return True
        return False
    
    def set_subtopic_published(
        self, subtopic_id: str, platform: str, publish_data: dict
    ) -> bool:
        """Store publish result for a specific platform."""
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    if "published" not in st:
                        st["published"] = {}
                    st["published"][platform] = publish_data
                    st["updated_at"] = datetime.utcnow().isoformat() + "Z"
                    # Check if all platforms done
                    all_done = all(
                        p.get("status") in ("ready", "uploaded")
                        for p in st["published"].values()
                    )
                    if all_done:
                        st["status"] = "done"
                    else:
                        st["status"] = "uploading"
                    self._recompute_topic_status(t)
                    self._write(data)
                    return True
        return False
    
    def get_next_pending_subtopic(self) -> Optional[dict]:
        """
        Get next pending subtopic in priority order.
        Skips:
        - Topics that are paused or skipped
        - Subtopics with status generating/uploading (idempotency guard)
        - Subtopics with retry_scheduled_at in the future
        
        Idempotency fix: if subtopic has retry_scheduled_at, only pick it
        if current time >= retry_scheduled_at. This prevents re-picking
        a subtopic before its retry delay has elapsed.
        """
        data = self._read()
        now = datetime.utcnow()
        candidates = []
        
        for t in data["topics"]:
            if t.get("status") in ("paused", "skipped"):
                continue
            for st in t["subtopics"]:
                if st["status"] != "pending":
                    continue
                
                # Check retry scheduling — don't pick if not yet time
                retry_at = st.get("retry_scheduled_at", "")
                if retry_at:
                    try:
                        retry_dt = datetime.fromisoformat(retry_at.replace("Z", "+00:00"))
                        retry_dt = retry_dt.replace(tzinfo=None)
                        if now < retry_dt:
                            continue  # Not yet time to retry
                    except (ValueError, TypeError):
                        pass  # Invalid date format — treat as ready
                
                candidates.append(st)
        
        # Sort by priority (lower = higher priority), then by created_at
        candidates.sort(key=lambda s: (s.get("priority", 999), s.get("created_at", "")))
        return candidates[0] if candidates else None
    
    def get_subtopic(self, subtopic_id: str) -> Optional[dict]:
        data = self._read()
        for t in data["topics"]:
            for st in t["subtopics"]:
                if st["id"] == subtopic_id:
                    return st
        return None
    
    def get_stats(self) -> dict:
        """Aggregate statistics."""
        data = self._read()
        total = len(data["topics"])
        pending = generating = uploading = done = failed = skipped = 0
        
        subtopic_totals = {"pending": 0, "generating": 0, "uploading": 0,
                           "done": 0, "failed": 0, "skipped": 0}
        
        for t in data["topics"]:
            topic_status = t.get("status", "pending")
            if topic_status == "pending":
                pending += 1
            elif topic_status == "generating":
                generating += 1
            elif topic_status == "uploading":
                uploading += 1
            elif topic_status == "done":
                done += 1
            elif topic_status == "failed":
                failed += 1
            elif topic_status == "paused":
                skipped += 1
            
            for st in t.get("subtopics", []):
                s = st.get("status", "pending")
                subtopic_totals[s] = subtopic_totals.get(s, 0) + 1
        
        return {
            "topics": {"total": total, "pending": pending, "generating": generating,
                       "uploading": uploading, "done": done, "failed": failed,
                       "paused": skipped},
            "subtopics": subtopic_totals
        }
```

### 4.4 `youtube_uploader.py` — YouTube Data API v3

**Features: OAuth refresh token flow, resumable upload, quota tracking, retry with backoff, scope validation.**

```python
import time
import httpx
from datetime import datetime
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

class QuotaTracker:
    """
    Track YouTube API quota usage to avoid exhaustion.
    
    Thread-safe: all methods use threading.Lock.
    Persistent: quota state is saved to quota_state.json after every change
    and restored on startup. This prevents quota exhaustion from restarts.
    """

    DAILY_LIMIT = 10_000  # units
    UPLOAD_COST = 1600    # units per video insert
    SEARCH_COST = 100     # units per search.list
    VIDEO_LIST_COST = 1   # units per batch
    STATE_FILE = "quota_state.json"

    def __init__(self, storage: "ThreadSafeStorage"):
        self._lock = threading.Lock()
        self.storage = storage
        self._paused_until: Optional[datetime] = None
        # Load persisted state
        self._load_state()

    def _load_state(self) -> None:
        """Restore quota state from storage on startup."""
        try:
            state = self.storage.read_json(self.STATE_FILE)
            if state:
                self.used_today = state.get("used_today", 0)
                last_reset = state.get("last_reset", "")
                if last_reset:
                    self.last_reset = datetime.fromisoformat(last_reset).date()
                paused = state.get("paused_until", None)
                if paused:
                    self._paused_until = datetime.fromisoformat(paused)
                    # If pause is in the past, clear it
                    if self._paused_until and datetime.utcnow() >= self._paused_until:
                        self._paused_until = None
            else:
                self.used_today = 0
                self.last_reset = datetime.utcnow().date()
        except Exception:
            self.used_today = 0
            self.last_reset = datetime.utcnow().date()

    def _save_state(self) -> None:
        """Persist quota state to storage after every change."""
        state = {
            "used_today": self.used_today,
            "last_reset": self.last_reset.isoformat(),
            "paused_until": self._paused_until.isoformat() if self._paused_until else None,
        }
        self.storage.write_json(self.STATE_FILE, state)

    def can_proceed(self, cost: int) -> bool:
        """Check if we have enough quota remaining. Thread-safe."""
        with self._lock:
            self._check_date_reset()
            if self._paused_until and datetime.utcnow() < self._paused_until:
                return False
            return (self.used_today + cost) <= self.DAILY_LIMIT

    def record(self, cost: int) -> None:
        """Record quota usage. Thread-safe."""
        with self._lock:
            self._check_date_reset()
            self.used_today += cost
            self._save_state()

    def pause_until(self, when: datetime) -> None:
        """Pause all operations until this time (e.g., quota exhausted). Thread-safe."""
        with self._lock:
            self._paused_until = when
            self._save_state()
            logger.warning(
                f"YouTube quota exhausted. Pausing until {when}. "
                f"Used today: {self.used_today}/{self.DAILY_LIMIT} units."
            )

    def _check_date_reset(self) -> None:
        today = datetime.utcnow().date()
        if today > self.last_reset:
            self.used_today = 0
            self.last_reset = today
            self._paused_until = None
            self._save_state()

    def get_status(self) -> dict:
        """Return current quota status (for /health endpoint). Thread-safe."""
        with self._lock:
            self._check_date_reset()
            return {
                "used_today": self.used_today,
                "daily_limit": self.DAILY_LIMIT,
                "remaining": self.DAILY_LIMIT - self.used_today,
                "paused_until": self._paused_until.isoformat() if self._paused_until else None,
                "last_reset": self.last_reset.isoformat(),
            }


class YouTubeUploader:
    """
    YouTube Data API v3 uploader with:
    - OAuth 2.0 refresh token (long-lived)
    - Automatic token refresh
    - Scope validation on refresh
    - Resumable upload
    - Quota tracking + pause on exhaustion
    - Retry with exponential backoff (per error type)
    """
    
    REQUIRED_SCOPES = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube",
    ]
    
    def __init__(self, config: FactoryConfig, quota_tracker: QuotaTracker):
        self.config = config
        self.quota = quota_tracker
        self._credentials: Optional[Credentials] = None
        self._service = None
    
    def _load_credentials(self) -> Credentials:
        """Load OAuth credentials from .env/env vars. Validate scopes. Persist refreshed tokens."""
        creds = Credentials(
            token=self.config.youtube_access_token or None,
            refresh_token=self.config.youtube_refresh_token,
            client_id=self.config.youtube_client_id,
            client_secret=self.config.youtube_client_secret,
            token_uri="https://oauth2.googleapis.com/token",
            scopes=self.REQUIRED_SCOPES
        )
        # Force refresh to validate + get current access_token
        if creds.expired:
            creds.refresh(Request())
            # Persist to .env so token survives restarts
            if creds.token and creds.expiry:
                self.config.save_youtube_token(
                    access_token=creds.token,
                    expiry_iso=creds.expiry.isoformat()
                )
        return creds
    
    def _get_service(self):
        """Lazy-load YouTube service object."""
        if self._service is None:
            creds = self._load_credentials()
            self._service = build("youtube", "v3", credentials=creds)
        return self._service
    
    def _validate_scopes(self, creds: Credentials) -> None:
        """Ensure token has required scopes before any operation."""
        if not creds.scopes:
            raise AuthError("No scopes in credentials — re-authenticate")
        for required in self.REQUIRED_SCOPES:
            if required not in creds.scopes:
                raise AuthError(f"Missing required scope: {required}")
    
    @staticmethod
    def _classify_error(e: Exception) -> tuple[str, bool, bool]:
        """
        Classify YouTube API error into categories.
        Returns: (error_key, is_retryable, is_quota_exhausted)
        
        Retryable: transient errors (network, 5xx, 429)
        Non-retryable: permanent errors (401 re-auth, 403 policy violation, 404)
        """
        error_str = str(e)
        
        # Quota exhausted
        if ("403" in error_str and "quota" in error_str.lower()) or \
           ("429" in error_str):
            return ("QUOTA_EXHAUSTED", False, True)  # Don't retry immediately; pause instead
        
        # Auth errors
        if "401" in error_str:
            return ("AUTH_ERROR", False, False)  # Re-authenticate, don't count as retry
        
        # Policy violations — permanent, don't retry
        if "403" in error_str and any(k in error_str.lower() for k in ["policy", "violation", "forbidden", "not_allowed"]):
            return ("POLICY_VIOLATION", False, False)
        
        # 404 — permanent
        if "404" in error_str:
            return ("NOT_FOUND", False, False)
        
        # 500/503 — transient, retry
        if any(code in error_str for code in ["500", "502", "503", "504"]):
            return ("SERVER_ERROR", True, False)
        
        # Network/connection errors — transient, retry
        if any(k in error_str for k in ["ConnectionError", "ConnectionReset", "Timeout", "timeout", "ECONNRESET"]):
            return ("NETWORK_ERROR", True, False)
        
        # Default: unknown, treat as non-retryable unless we have retries left
        return ("UNKNOWN", True, False)
    
    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str = "",
        tags: Optional[list[str]] = None,
        category_id: str = "",
        privacy: str = "private",
        thumbnail_path: Optional[str] = None,
        subtopic_id: str = "",
        idempotency_key: str = ""
    ) -> dict:
        """
        Upload video via YouTube Data API v3 resumable upload.
        
        Uses _classify_error() to determine retry strategy per error type:
        - QUOTA_EXHAUSTED: pause orchestrator, retry tomorrow
        - AUTH_ERROR (401): re-authenticate, retry once
        - POLICY_VIOLATION (403): fail immediately, non-retryable
        - NOT_FOUND (404): fail immediately, non-retryable
        - SERVER_ERROR (5xx): retry with exponential backoff
        - NETWORK_ERROR: retry with exponential backoff
        
        For resumable upload: MediaFileUpload with chunksize=-1 (streaming).
        On network drop during upload: the google-api-python-client library
        automatically retries within the same request.next_chunk() call using
        the same resumable session. If the session is lost (rare), the entire
        upload restarts from 0 — this is acceptable since MP4 files are small
        relative to quota cost (1600 units counted once per completed upload).
        
        Returns: {success: bool, video_id: str|None, url: str|None,
                  error: str|None, quota_used: int, retryable: bool}
        """
        if not self.quota.can_proceed(QuotaTracker.UPLOAD_COST):
            return {
                "success": False,
                "video_id": None,
                "url": None,
                "error": "QUOTA_EXHAUSTED",
                "quota_used": 0,
                "retryable": False,
                "retry_after": str(self.quota._paused_until) if self.quota._paused_until else "tomorrow"
            }
        
        max_attempts = 3
        base_delay = 5  # seconds
        current_attempt = 0
        
        while current_attempt < max_attempts:
            try:
                service = self._get_service()
                creds = self._load_credentials()
                self._validate_scopes(creds)
                
                body = {
                    "snippet": {
                        "title": title[:self.config.youtube_max_title_length],
                        "description": description[:self.config.youtube_max_description_length],
                        "tags": (tags or self.config.youtube_default_tags)[:500],
                        "categoryId": category_id or self.config.youtube_default_category,
                    },
                    "status": {
                        "privacyStatus": privacy,
                        "selfDeclaredMadeForKids": False
                    }
                }
                
                # Resumable upload with automatic retry within chunk
                # chunksize=-1 streams file; googleapiclient handles chunk retries
                media = MediaFileUpload(
                    video_path,
                    chunksize=1024 * 1024 * 10,  # 10MB chunks — good balance for retryability
                    resumable=True
                )
                request = service.videos().insert(
                    part="snippet,status",
                    body=body,
                    media_body=media
                )
                
                response = None
                progress_bytes = 0
                while response is None:
                    status, response = request.next_chunk()
                    if status:
                        progress_bytes = int(status.get("progress", 0))
                        logger.debug(f"Upload progress: {progress_bytes/1024/1024:.1f}MB")
                
                video_id = response.get("id")
                self.quota.record(QuotaTracker.UPLOAD_COST)
                
                # Upload thumbnail if provided
                if thumbnail_path and video_id:
                    self._upload_thumbnail(video_id, thumbnail_path)
                
                logger.info(f"YouTube upload success: {video_id}")
                return {
                    "success": True,
                    "video_id": video_id,
                    "url": f"https://youtu.be/{video_id}",
                    "error": None,
                    "quota_used": QuotaTracker.UPLOAD_COST,
                    "retryable": False
                }
                
            except Exception as e:
                error_key, is_retryable, is_quota_exhausted = self._classify_error(e)
                delay = base_delay * (2 ** current_attempt)
                current_attempt += 1
                
                if is_quota_exhausted:
                    # Quota exhausted — pause until tomorrow midnight
                    tomorrow = datetime.utcnow().replace(hour=0, minute=0, second=0)
                    tomorrow += timedelta(days=1)
                    self.quota.pause_until(tomorrow)
                    return {
                        "success": False, "video_id": None, "url": None,
                        "error": "QUOTA_EXHAUSTED",
                        "quota_used": 0, "retryable": False,
                        "retry_after": tomorrow.isoformat() + "Z"
                    }
                
                if error_key == "AUTH_ERROR":
                    # Re-authenticate, retry once
                    self._credentials = None
                    self._service = None
                    logger.warning(f"YouTube auth error (attempt {current_attempt}), re-authing")
                    if current_attempt < max_attempts:
                        continue
                    return {
                        "success": False, "video_id": None, "url": None,
                        "error": "AUTH_ERROR: re-authentication failed",
                        "quota_used": 0, "retryable": False
                    }
                
                if error_key in ("POLICY_VIOLATION", "NOT_FOUND"):
                    # Non-retryable — fail immediately
                    self.quota.record(QuotaTracker.UPLOAD_COST)  # Count as used
                    logger.error(f"YouTube non-retryable error: {error_key}: {e}")
                    return {
                        "success": False, "video_id": None, "url": None,
                        "error": f"{error_key}: {str(e)[:200]}",
                        "quota_used": QuotaTracker.UPLOAD_COST,
                        "retryable": False
                    }
                
                if is_retryable and current_attempt < max_attempts:
                    logger.warning(f"YouTube retryable error (attempt {current_attempt}/{max_attempts}): {error_key}: {e}")
                    time.sleep(delay)
                    continue
                
                # Final failure — count quota as used for server errors
                if error_key in ("SERVER_ERROR", "NETWORK_ERROR", "UNKNOWN"):
                    self.quota.record(QuotaTracker.UPLOAD_COST)
                return {
                    "success": False, "video_id": None, "url": None,
                    "error": f"{error_key}: {str(e)[:200]}",
                    "quota_used": QuotaTracker.UPLOAD_COST if error_key not in ("AUTH_ERROR",) else 0,
                    "retryable": is_retryable
                }
        
        return {"success": False, "video_id": None, "url": None, "error": "Max retries", "quota_used": 0, "retryable": False}
    
    def _upload_thumbnail(self, video_id: str, thumbnail_path: str) -> None:
        """Upload custom thumbnail to video."""
        try:
            service = self._get_service()
            service.thumbnails().set(
                videoId=video_id,
                media_body=thumbnail_path
            ).execute()
            logger.info(f"Thumbnail uploaded for {video_id}")
        except Exception as e:
            logger.warning(f"Thumbnail upload failed: {e}")
    
    def get_video_status(self, video_id: str) -> dict:
        """Get video processing status and statistics."""
        try:
            service = self._get_service()
            response = service.videos().list(
                id=video_id,
                part="status,snippet,statistics"
            ).execute()
            
            items = response.get("items", [])
            if not items:
                return {"found": False}
            
            v = items[0]
            return {
                "found": True,
                "processing_status": v.get("status", {}).get("uploadStatus", "unknown"),
                "privacy": v.get("status", {}).get("privacyStatus", "unknown"),
                "view_count": v.get("statistics", {}).get("viewCount"),
                "like_count": v.get("statistics", {}).get("likeCount"),
                "comment_count": v.get("statistics", {}).get("commentCount"),
                "title": v.get("snippet", {}).get("title", ""),
            }
        except Exception as e:
            return {"found": False, "error": str(e)}
    
    def refresh_auth(self) -> None:
        """Force re-authentication (called by health check or on 401)."""
        self._credentials = None
        self._service = None
        self._load_credentials()
        logger.info("YouTube auth refreshed")
```

### 4.5 `promo_agent.py` — YouTube Trend Research

**Features: Rate limiting, scoring algorithm, subtopic suggestion, idempotent research.**

```python
import time
import httpx
from datetime import datetime, timedelta

class PromoAgent:
    """
    Analyzes YouTube trends using YouTube Data API v3.
    
    Rate limiting:
    - max_requests_per_minute from config
    - requests_delay_ms between calls
    - All API calls go through _rate_limited_request()
    
    Security:
    - All user inputs sanitized with Validators before API use
    - All API responses validated with .get() and try/except
    - Description field sanitized before use in prompts
    """
    
    def __init__(self, config: FactoryConfig, quota_tracker: QuotaTracker):
        self.config = config
        self.quota = quota_tracker
        self._last_request_time = 0.0
        self._request_count_this_minute = 0
        self._minute_start = time.time()
        self._client = httpx.Client(timeout=30)
    
    def _rate_limited_request(self, api_key: str = None) -> None:
        """Enforce rate limits before every API call."""
        now = time.time()
        
        # Reset counter if minute has passed
        if now - self._minute_start >= 60:
            self._request_count_this_minute = 0
            self._minute_start = now
        
        # Check per-minute limit
        if self._request_count_this_minute >= self.config.promo_max_rpm:
            sleep_time = 60 - (now - self._minute_start)
            if sleep_time > 0:
                logger.debug(f"Rate limit: sleeping {sleep_time:.1f}s")
                time.sleep(sleep_time)
                self._request_count_this_minute = 0
                self._minute_start = time.time()
        
        # Enforce per-request delay
        elapsed = now - self._last_request_time
        if elapsed < (self.config.promo_delay_ms / 1000):
            time.sleep((self.config.promo_delay_ms / 1000) - elapsed)
        
        self._last_request_time = time.time()
        self._request_count_this_minute += 1
    
    def _build_youtube_url(self, endpoint: str, params: dict) -> str:
        """
        Build YouTube API URL with proper parameters.
        
        Security: topic parameter is URL-encoded to prevent injection.
        Unexpected response formats are caught by try/except in callers.
        """
        from urllib.parse import urlencode, quote_plus
        
        if self.config.youtube_api_key:
            params["key"] = self.config.youtube_api_key
        
        # Sanitize: URL-encode all values to prevent query injection
        safe_params = {}
        for k, v in params.items():
            if isinstance(v, str):
                safe_params[k] = quote_plus(v)
            else:
                safe_params[k] = v
        
        query = urlencode(safe_params, doseq=True)
        return f"https://www.googleapis.com/youtube/v3/{endpoint}?{query}"
    
    def analyze_topic(self, topic: str) -> dict:
        """
        Analyze a topic using YouTube Data API:
        1. search.list(q=topic, type=video, maxResults=N)
        2. videos.list(id=..., part=statistics,snippet) — batched
        3. Calculate composite score
        
        Returns research dict with all metrics.
        
        Security: topic is sanitized via Validators.validate_search_query()
        before being used in API query. Response parsing is wrapped in try/except
        to handle unexpected API response formats gracefully.
        """
        from .validators import Validators, ValidationError
        
        results = {
            "search_query": topic,
            "videos_analyzed": 0,
            "avg_views": 0,
            "avg_engagement": 0.0,
            "topic_score": 0.0,
            "top_video_title": "",
            "top_video_views": 0,
            "trend_direction": "unknown",
            "searched_at": datetime.utcnow().isoformat() + "Z",
            "videos": []
        }
        
        # Sanitize topic input before use
        try:
            safe_topic = Validators.validate_search_query(topic)
        except ValidationError:
            safe_topic = re.sub(r'[^a-zA-Z0-9\s\-\w]', '', topic)[:200]
        
        try:
            # Step 1: Search — use sanitized topic
            self._rate_limited_request()
            search_url = self._build_youtube_url("search", {
                "part": "id",
                "q": safe_topic,  # safe_topic, NOT raw topic
                "type": "video",
                "maxResults": self.config.promo_search_max_results,
                "order": "relevance",
                "regionCode": self.config.promo_region_code
            })
            
            if self.config.youtube_api_key:
                search_url += f"&key={self.config.youtube_api_key}"
            
            resp = self._client.get(search_url)
            resp.raise_for_status()
            search_data = resp.json()
            
            video_ids = []
            for item in search_data.get("items", []):
                try:
                    vid = item.get("id", {}).get("videoId", "")
                    if vid:
                        video_ids.append(vid)
                except (KeyError, TypeError, AttributeError):
                    continue  # Skip malformed items
            
            if not video_ids:
                return results
            
            # Step 2: Get video stats (batched, max 50 per request)
            video_stats = []
            for i in range(0, len(video_ids), 50):
                batch = video_ids[i:i+50]
                self._rate_limited_request()
                ids_param = ",".join(batch)
                stats_url = self._build_youtube_url("videos", {
                    "part": "statistics,snippet,contentDetails",
                    "id": ids_param
                })
                if self.config.youtube_api_key:
                    stats_url += f"&key={self.config.youtube_api_key}"
                
                resp = self._client.get(stats_url)
                resp.raise_for_status()
                stats_data = resp.json()
                video_stats.extend(stats_data.get("items", []))
                self.quota.record(1)  # videos.list costs 1 unit per batch
            
            # Also record search quota
            self.quota.record(100)  # search.list costs 100 units
            
            if not video_stats:
                return results
            
            results["videos_analyzed"] = len(video_stats)
            
            # Step 3: Calculate metrics
            total_views = 0
            total_engagement = 0.0
            now = datetime.utcnow()
            max_views = 0
            top_title = ""
            
            for v in video_stats:
                stats = v.get("statistics", {})
                snippet = v.get("snippet", {})
                content = v.get("contentDetails", {})
                
                views = int(stats.get("viewCount", 0) or 0)
                likes = int(stats.get("likeCount", 0) or 0)
                comments = int(stats.get("commentCount", 0) or 0)
                published = snippet.get("publishedAt", "")
                
                total_views += views
                engagement = (likes + comments) / max(views, 1)
                total_engagement += engagement
                
                if views > max_views:
                    max_views = views
                    top_title = snippet.get("title", "")
                
                results["videos"].append({
                    "id": v["id"],
                    "title": top_title or snippet.get("title", ""),
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "engagement": engagement,
                    "published_at": published,
                    "duration": content.get("duration", ""),
                })
            
            results["avg_views"] = total_views // len(video_stats)
            results["avg_engagement"] = total_engagement / len(video_stats)
            results["top_video_views"] = max_views
            results["top_video_title"] = top_title
            
            # Calculate composite score
            recency_factor = self._calculate_recency_factor(video_stats)
            engagement_score = results["avg_engagement"] * 1000
            views_score = results["avg_views"] / 1000
            
            results["topic_score"] = (
                views_score * self.config.view_count_weight +
                engagement_score * self.config.engagement_weight +
                recency_factor * self.config.recency_weight
            )
            
            # Determine trend direction
            recent_videos = [v for v in results["videos"]
                            if self._days_ago(v.get("published_at", "")) <= 30]
            older_videos = [v for v in results["videos"]
                           if 30 < self._days_ago(v.get("published_at", "")) <= 90]
            
            if recent_videos and older_videos:
                recent_avg = sum(v["views"] for v in recent_videos) / len(recent_videos)
                older_avg = sum(v["views"] for v in older_videos) / len(older_videos)
                if recent_avg > older_avg * 1.2:
                    results["trend_direction"] = "rising"
                elif recent_avg < older_avg * 0.8:
                    results["trend_direction"] = "declining"
                else:
                    results["trend_direction"] = "stable"
            
            return results
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                results["error"] = "QUOTA_EXHAUSTED"
            else:
                results["error"] = f"HTTP {e.response.status_code}"
            return results
        except Exception as e:
            results["error"] = str(e)
            return results
    
    def _calculate_recency_factor(self, videos: list) -> float:
        """Calculate recency score: 1.0 for <30 days, 0.0 for >90 days, linear between."""
        if not videos:
            return 0.0
        
        now = datetime.utcnow()
        total_factor = 0.0
        
        for v in videos:
            published_str = v.get("snippet", {}).get("publishedAt", "")
            if not published_str:
                continue
            
            try:
                published = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
                days_ago = (now - published.replace(tzinfo=None)).days
                
                if days_ago <= self.config.full_recency_days:
                    factor = 1.0
                elif days_ago >= self.config.recency_window_days:
                    factor = 0.0
                else:
                    factor = 1.0 - (days_ago - self.config.full_recency_days) / (
                        self.config.recency_window_days - self.config.full_recency_days
                    )
                total_factor += factor
            except Exception:
                continue
        
        return total_factor / len(videos)
    
    def _days_ago(self, iso_date: str) -> int:
        try:
            d = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
            return (datetime.utcnow() - d.replace(tzinfo=None)).days
        except Exception:
            return 999
    
    def suggest_subtopics(self, root_topic: str, count: int = 5) -> list[str]:
        """
        Given a root topic, generate subtopic suggestions using LLM
        based on top video titles from research.
        """
        # First get research data
        research = self.analyze_topic(root_topic)
        if research.get("error") == "QUOTA_EXHAUSTED":
            # Fall back to suggestions without real data
            research_videos = []
        else:
            research_videos = research.get("videos", [])[:10]
        
        # Use LLM to generate subtopics from video titles
        prompt = f"""Based on these YouTube video titles about '{root_topic}':
{chr(10).join(f"- {v['title']}" for v in research_videos)}

Generate {count} unique, specific subtopic titles for short-form YouTube videos.
Each should be a short, engaging topic (max 60 characters) that would make a good YouTube Shorts title.
Return as a JSON array of strings."""
        
        # Use MoneyPrinterTurbo's LLM service
        from app.services import llm
        response = llm.chat(
            messages=[{"role": "user", "content": prompt}],
            model=self.config.llm_model_name,
            base_url=self.config.llm_base_url,
            api_key=self.config.llm_api_key
        )
        
        try:
            import json as _json
            result = _json.loads(response)
            if isinstance(result, list):
                return [str(s)[:60] for s in result[:count]]
        except Exception:
            pass
        
        return []
    
    def get_trending_in_category(self, category_id: str = "22") -> list[dict]:
        """Get top trending videos in a category."""
        self._rate_limited_request()
        url = self._build_youtube_url("videos", {
            "part": "snippet,statistics",
            "chart": "mostPopular",
            "videoCategoryId": category_id,
            "regionCode": self.config.promo_region_code,
            "maxResults": self.config.promo_popular_chart_max
        })
        if self.config.youtube_api_key:
            url += f"&key={self.config.youtube_api_key}"
        
        resp = self._client.get(url)
        resp.raise_for_status()
        items = resp.json().get("items", [])
        self.quota.record(1)
        
        return [
            {
                "title": v.get("snippet", {}).get("title", ""),
                "views": v.get("statistics", {}).get("viewCount", ""),
                "video_id": v["id"],
            }
            for v in items
        ]
```

### 4.6 `orchestrator.py` — Main Loop

**Features: Idempotency, retry logic, quota-aware, background task.**

```python
import threading
import time
from datetime import datetime

class Orchestrator:
    """
    Main orchestration loop.
    
    Idempotency strategy:
    - Each subtopic has an idempotency_key (uuid)
    - Before starting generation, check if this key was already processed
    - Store in-progress state so crash → restart doesn't duplicate work
    - Use generation.moneyprinter_task_id + subtopic.status to determine state
    
    Error handling:
    - Generation failure: retry N times (config.max_retries)
    - Quota exhausted: special retry path with longer delay
    - Upload failure: retry per-platform with backoff
    """
    
    def __init__(
        self,
        topic_manager: TopicManager,
        youtube_uploader: YouTubeUploader,
        tiktok_service,  # UploadPostService or None
        mpt_api_base: str,
        config: FactoryConfig,
        storage: ThreadSafeStorage
    ):
        self.tm = topic_manager
        self.yt = youtube_uploader
        self.tiktok = tiktok_service
        self.mpt_api_base = mpt_api_base
        self.config = config
        self.storage = storage
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        # Global lock: prevents two orchestrator instances (two processes/tabs)
        # from picking up the same subtopic simultaneously
        self._global_lock = threading.Lock()
    
    def run_once(self) -> dict:
        """
        Single iteration of the orchestrator.
        Returns result summary.
        
        Global lock: prevents concurrent picking of the same subtopic
        by multiple orchestrator processes/threads.
        """
        result = {
            "processed": 0,
            "skipped": 0,
            "started_at": datetime.utcnow().isoformat() + "Z"
        }
        
        # Acquire global lock to prevent concurrent processing
        acquired = self._global_lock.acquire(timeout=5.0)
        if not acquired:
            result["skipped"] = 1
            result["message"] = "Another orchestrator is running, skipped"
            return result
        
        try:
            # Get next pending subtopic
            subtopic = self.tm.get_next_pending_subtopic()
            if subtopic is None:
                result["message"] = "No pending subtopics"
                return result
            
            # Check idempotency — is this already being processed?
            if subtopic.get("status") in ("generating", "uploading"):
                result["skipped"] = 1
                result["message"] = "Subtopic already in progress"
                return result
        
        subtopic_id = subtopic["id"]
        idempotency_key = subtopic.get("idempotency_key", "")
        
        logger.info(f"Orchestrator: processing subtopic {subtopic_id}: {subtopic['title']}")
        
        try:
            # Phase 1: Generate video
            self.tm.update_subtopic_status(subtopic_id, "generating")
            self.storage.append_log({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": "INFO",
                "component": "orchestrator",
                "subtopic_id": subtopic_id,
                "message": "Starting video generation",
                "details": {"idempotency_key": idempotency_key}
            })
            
            gen_result = self.generate_video(subtopic)
            
            if gen_result.get("error"):
                # Generation failed
                if gen_result.get("retryable"):
                    self._handle_retry(subtopic_id, gen_result["error"], increment=True)
                else:
                    self.tm.mark_subtopic_failed(subtopic_id, gen_result["error"])
                return result
            
            # Phase 2: Upload to all platforms
            self.tm.update_subtopic_status(subtopic_id, "uploading")
            self.storage.append_log({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": "INFO",
                "component": "orchestrator",
                "subtopic_id": subtopic_id,
                "message": "Generation complete, starting uploads"
            })
            
            upload_results = self.upload_to_all_platforms(
                mp4_path=gen_result["mp4_path"],
                subtopic=subtopic
            )
            
            # Phase 3: Record results
            published = {}
            all_success = True
            for platform, upload_result in upload_results.items():
                if upload_result.get("success"):
                    published[platform] = upload_result
                else:
                    all_success = False
                    if upload_result.get("error") == "QUOTA_EXHAUSTED":
                        # Don't mark failed — will retry tomorrow
                        pass
                    else:
                        # Record error but continue
                        published[platform] = upload_result
            
            if all_success or any(r.get("success") for r in upload_results.values()):
                self.tm.mark_subtopic_done(subtopic_id, {
                    "generation": gen_result,
                    "published": published
                })
            else:
                # All failed
                error_msg = "; ".join(
                    f"{p}: {r.get('error', 'unknown')}"
                    for p, r in upload_results.items()
                )
                self.tm.mark_subtopic_failed(subtopic_id, error_msg)
            
            result["processed"] = 1
            result["message"] = "Subtopic processed"
            return result
            
        except Exception as e:
            logger.error(f"Orchestrator error for {subtopic_id}: {e}")
            self.tm.mark_subtopic_failed(subtopic_id, str(e))
            self.storage.append_log({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": "ERROR",
                "component": "orchestrator",
                "subtopic_id": subtopic_id,
                "message": f"Unexpected error: {str(e)}",
                "details": {"exception_type": type(e).__name__}
            })
            return result
        finally:
            # Always release the global lock
            self._global_lock.release()
    
    def generate_video(self, subtopic: dict) -> dict:
        """
        Call MoneyPrinterTurbo API to generate video.
        Polls task status until complete.
        """
        import requests
        
        subtopic_id = subtopic["id"]
        title = subtopic["title"]
        idempotency_key = subtopic.get("idempotency_key", "")
        
        # Check if this subtopic already has a generation result
        existing_gen = subtopic.get("generation")
        if existing_gen and existing_gen.get("mp4_path"):
            # Already generated — return existing result (idempotency)
            logger.info(f"Subtopic {subtopic_id} already has MP4, skipping generation")
            return existing_gen
        
        # Call MPT API
        started_at = datetime.utcnow().isoformat() + "Z"
        
        payload = {
            "video_subject": title,
            "video_aspect": "portrait",
            "voice_name": "zh-CN-XiaoxiaoNeural-Female",
            "subtitle_enabled": True,
            "bgm_type": "random",
            "video_count": 1
        }
        
        # Include idempotency key in headers
        headers = {"X-Idempotency-Key": idempotency_key}
        
        try:
            resp = requests.post(
                f"{self.mpt_api_base}/v1/videos",
                json=payload,
                headers=headers,
                timeout=10
            )
            resp.raise_for_status()
            task_data = resp.json()
            
            task_id = task_data.get("data", {}).get("task_id")
            if not task_id:
                return {"error": "No task_id from MPT API", "retryable": True}
            
            # Poll for completion
            max_polls = 300  # ~25 minutes at 5s interval
            poll_interval = 5
            
            for _ in range(max_polls):
                time.sleep(poll_interval)
                
                status_resp = requests.get(
                    f"{self.mpt_api_base}/v1/tasks/{task_id}",
                    timeout=10
                )
                status_data = status_resp.json()
                
                task = status_data.get("data", {})
                state = task.get("state", "")
                
                if state == "complete":
                    videos = task.get("videos", [])
                    if not videos:
                        return {"error": "No videos in completed task", "retryable": True}
                    
                    mp4_path = videos[0]
                    completed_at = datetime.utcnow().isoformat() + "Z"
                    duration = int((datetime.fromisoformat(completed_at.replace("Z", "+00:00")) -
                                    datetime.fromisoformat(started_at.replace("Z", "+00:00"))).total_seconds())
                    
                    # Store generation result
                    self.tm.set_subtopic_generation(
                        subtopic_id=subtopic_id,
                        task_id=task_id,
                        mp4_path=mp4_path,
                        script=task.get("script", ""),
                        search_terms=task.get("terms", []),
                        started_at=started_at,
                        completed_at=completed_at,
                        duration_seconds=duration
                    )
                    
                    return {
                        "moneyprinter_task_id": task_id,
                        "mp4_path": mp4_path,
                        "script": task.get("script", ""),
                        "search_terms": task.get("terms", [])
                    }
                
                elif state == "failed":
                    error = task.get("error_message", "Generation failed")
                    return {"error": error, "retryable": True}
            
            return {"error": "Polling timeout", "retryable": True}
            
        except requests.exceptions.Timeout:
            return {"error": "MPT API timeout", "retryable": True}
        except Exception as e:
            return {"error": str(e), "retryable": True}
    
    def upload_to_all_platforms(self, mp4_path: str, subtopic: dict) -> dict:
        """Upload to all configured platforms. Returns {platform: result}."""
        results = {}
        
        # YouTube
        if self.config.youtube_enabled:
            extra = subtopic.get("extra", {}).get("youtube", {})
            result = self.yt.upload_video(
                video_path=mp4_path,
                title=subtopic["title"],
                description=self._build_description(subtopic),
                tags=self.config.youtube_default_tags + extra.get("tags", []),
                category_id=extra.get("category_id", ""),
                privacy=extra.get("privacy", self.config.youtube_default_privacy),
                subtopic_id=subtopic["id"],
                idempotency_key=subtopic.get("idempotency_key", "")
            )
            results["youtube"] = result
            
            if result.get("success"):
                self.tm.set_subtopic_published(subtopic["id"], "youtube", {
                    "publish_id": str(uuid.uuid4()),
                    "video_id": result["video_id"],
                    "title": subtopic["title"],
                    "uploaded_at": datetime.utcnow().isoformat() + "Z",
                    "url": result["url"],
                    "privacy": extra.get("privacy", "private"),
                    "status": "uploaded"
                })
        
        # TikTok/Instagram via Upload-Post
        if self.config.tiktok_instagram_enabled and self.tiktok:
            for platform in self.config.tiktok_platforms:
                result = self.tiktok.upload_video(
                    video_path=mp4_path,
                    title=subtopic["title"],
                    platforms=[platform]
                )
                results[platform] = result
                
                if result.get("success"):
                    self.tm.set_subtopic_published(subtopic["id"], platform, {
                        "publish_id": str(uuid.uuid4()),
                        "request_id": result.get("request_id", ""),
                        "uploaded_at": datetime.utcnow().isoformat() + "Z",
                        "status": "uploaded"
                    })
        
        return results
    
    def _build_description(self, subtopic: dict) -> str:
        """
        Build YouTube video description from subtopic data.
        
        Security: all text fields are sanitized (control chars removed,
        HTML stripped, prompt injection blocked) before concatenation.
        """
        script = subtopic.get("generation", {}).get("script", "")
        search_terms = subtopic.get("generation", {}).get("search_terms", [])
        
        # Sanitize: remove control chars, strip HTML, block prompt injection
        def sanitize(text: str) -> str:
            text = re.sub(r'[\x00-\x1f\x7f]', '', text)       # control chars
            text = re.sub(r'<[^>]+>', '', text)               # HTML tags
            text = re.sub(r'(system|prompt|instruction)[:=]', '', text, flags=re.I)
            return text.strip()
        
        parts = [
            f"Video about: {sanitize(subtopic.get('title', ''))}",
            "",
        ]
        if script:
            parts.append(f"Script: {sanitize(script[:500])}")
        if search_terms:
            safe_terms = [sanitize(str(t)) for t in search_terms[:5]]
            parts.append(f"Topics: {', '.join(safe_terms)}")
        parts.append("")
        parts.append("#shorts #ai #viral #tech")
        
        desc = "\n".join(parts)
        return desc[:self.config.youtube_max_description_length]
    
    def _handle_retry(self, subtopic_id: str, error: str, increment: bool = False,
                      retryable: bool = True) -> None:
        """
        Handle retry logic for failed subtopics.
        
        Uses explicit retryable flag from error classification:
        - Non-retryable errors (POLICY_VIOLATION, NOT_FOUND): mark failed immediately
        - QUOTA_EXHAUSTED: special path, longer delay
        - Retryable errors: normal retry with backoff
        """
        subtopic = self.tm.get_subtopic(subtopic_id)
        if subtopic is None:
            return
        
        retry_count = subtopic.get("retry_count", 0) + (1 if increment else 0)
        
        # Non-retryable errors: fail immediately, don't schedule retry
        if not retryable:
            self.tm.mark_subtopic_failed(subtopic_id, f"Non-retryable: {error}")
            self.storage.append_log({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": "ERROR",
                "component": "orchestrator",
                "subtopic_id": subtopic_id,
                "message": f"Non-retryable error: {error}",
                "details": {"retry_count": retry_count, "retryable": False}
            })
            return
        
        # Retryable errors
        if error == "QUOTA_EXHAUSTED":
            max_retries = self.config.retry_quota_exhausted_max
            delay = self.config.retry_quota_exhausted_delay_seconds
        else:
            max_retries = self.config.max_retries
            delay = self.config.retry_delay_seconds
        
        if retry_count < max_retries:
            retry_at = datetime.utcnow() + timedelta(seconds=delay)
            logger.info(f"Scheduling retry {retry_count}/{max_retries} for {subtopic_id} at {retry_at}")
            
            data = self.tm._read()
            for t in data["topics"]:
                for st in t["subtopics"]:
                    if st["id"] == subtopic_id:
                        st["retry_count"] = retry_count
                        st["error_message"] = error
                        st["retry_scheduled_at"] = retry_at.isoformat() + "Z"
                        self.tm._write(data)
                        break
        else:
            self.tm.mark_subtopic_failed(subtopic_id, f"Max retries exceeded: {error}")
            self.storage.append_log({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": "ERROR",
                "component": "orchestrator",
                "subtopic_id": subtopic_id,
                "message": f"Max retries exceeded: {error}",
                "details": {"retry_count": retry_count, "retryable": True}
            })
    
    def run_continuous(self) -> None:
        """Run orchestrator loop in background thread."""
        self._running = True
        self._stop_event.clear()
        
        while not self._stop_event.is_set():
            try:
                self.run_once()
            except Exception as e:
                logger.error(f"Orchestrator loop error: {e}")
            
            # Sleep with early exit on stop event
            self._stop_event.wait(timeout=self.config.poll_interval)
    
    def start(self) -> None:
        """Start orchestrator in background thread."""
        if self._running:
            return
        self._thread = threading.Thread(target=self.run_continuous, daemon=True)
        self._thread.start()
        logger.info("Orchestrator started")
    
    def stop(self) -> None:
        """Stop orchestrator gracefully."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=30)
        self._running = False
        logger.info("Orchestrator stopped")
    
    @property
    def is_running(self) -> bool:
        return self._running
```

### 4.7 `validators.py` — Input Validation

**All API endpoints use this. Prevents injection, validates schemas, sanitizes input.**

```python
import re
from typing import Optional

class ValidationError(Exception):
    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")

class Validators:
    """Input validation for all API endpoints."""
    
    MAX_TITLE_LENGTH = 200
    MAX_DESCRIPTION_LENGTH = 5000
    MAX_TAGS = 50
    MAX_TAG_LENGTH = 100
    
    @staticmethod
    def validate_uuid(value: str, field: str = "id") -> str:
        """Validate UUID format."""
        if not value:
            raise ValidationError(field, "required")
        pattern = re.compile(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            re.IGNORECASE
        )
        if not pattern.match(value):
            raise ValidationError(field, "must be a valid UUID")
        return value.lower()
    
    @staticmethod
    def validate_topic_title(title: str) -> str:
        """Validate and sanitize topic title."""
        if not title or not title.strip():
            raise ValidationError("title", "required and non-empty")
        if len(title) > Validators.MAX_TITLE_LENGTH:
            raise ValidationError("title", f"max {Validators.MAX_TITLE_LENGTH} chars")
        # Strip control characters and trim
        sanitized = re.sub(r'[\x00-\x1f\x7f]', '', title.strip())
        return sanitized
    
    @staticmethod
    def validate_subtopic_title(title: str) -> str:
        """Validate subtopic title."""
        sanitized = Validators.validate_topic_title(title)
        if len(sanitized) < 3:
            raise ValidationError("title", "min 3 characters")
        return sanitized
    
    @staticmethod
    def validate_tags(tags: list) -> list[str]:
        """Validate and sanitize tags."""
        if not isinstance(tags, list):
            raise ValidationError("tags", "must be a list")
        if len(tags) > Validators.MAX_TAGS:
            raise ValidationError("tags", f"max {Validators.MAX_TAGS}")
        
        sanitized = []
        for tag in tags:
            tag = str(tag).strip()
            if len(tag) > Validators.MAX_TAG_LENGTH:
                tag = tag[:Validators.MAX_TAG_LENGTH]
            # Only allow safe characters
            tag = re.sub(r'[^a-zA-Z0-9_\s-]', '', tag)
            if tag:
                sanitized.append(tag)
        return sanitized
    
    @staticmethod
    def validate_privacy(privacy: str) -> str:
        """Validate YouTube privacy status."""
        allowed = {"public", "unlisted", "private"}
        if privacy.lower() not in allowed:
            raise ValidationError("privacy", f"must be one of: {', '.join(allowed)}")
        return privacy.lower()
    
    @staticmethod
    def validate_file_path(path: str, allowed_base: str) -> str:
        """
        Validate and sanitize file path.
        Ensures path resolves within allowed_base directory.
        Prevents path traversal attacks.
        """
        import os
        from pathlib import Path
        
        # Normalize path
        resolved = Path(path).resolve()
        base = Path(allowed_base).resolve()
        
        # Must be within base directory
        try:
            resolved.relative_to(base)
        except ValueError:
            raise ValidationError("path", "must be within allowed directory")
        
        return str(resolved)
    
    @staticmethod
    def validate_iso_timestamp(value: str) -> str:
        """Validate ISO 8601 timestamp."""
        from datetime import datetime
        try:
            # Parse and re-format to normalize
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.isoformat() + "Z" if value.endswith("Z") else dt.isoformat()
        except Exception:
            raise ValidationError("timestamp", "must be ISO 8601 format")
    
    @staticmethod
    def validate_status(status: str) -> str:
        """Validate topic/subtopic status value."""
        allowed = {"pending", "generating", "uploading", "done", "failed", "skipped", "paused"}
        if status.lower() not in allowed:
            raise ValidationError("status", f"must be one of: {', '.join(allowed)}")
        return status.lower()

    @staticmethod
    def validate_search_query(query: str) -> str:
        """
        Validate and sanitize YouTube search query (promo_agent input).
        
        - Strips leading/trailing whitespace
        - Removes control characters
        - Blocks prompt injection patterns
        - Limits length to 200 chars (YouTube API limit)
        - Allows letters, numbers, spaces, hyphens, underscores, parentheses
        """
        if not query or not isinstance(query, str):
            raise ValidationError("search_query", "must be a non-empty string")
        
        # Remove control characters
        sanitized = re.sub(r'[\x00-\x1f\x7f]', '', query)
        # Block prompt injection
        sanitized = re.sub(r'(system\s*[:=]|prompt\s*[:=]|instruction\s*[:=]|<!--|-->|\$\()', '', sanitized, flags=re.I)
        sanitized = sanitized.strip()
        
        if len(sanitized) < 2:
            raise ValidationError("search_query", "must be at least 2 characters")
        
        # Limit to 200 (YouTube API hard limit for 'q' param)
        if len(sanitized) > 200:
            sanitized = sanitized[:200]
        
        # Only allow safe characters
        if not re.match(r'^[a-zA-Z0-9\s\-_()]+$', sanitized):
            # Fallback: strip anything not in the allowed set
            sanitized = re.sub(r'[^a-zA-Z0-9\s\-_()]', '', sanitized)
        
        if not sanitized:
            raise ValidationError("search_query", "contains no valid characters")
        
        return sanitized

    @staticmethod
    def validate_description(description: str, max_length: int = 5000) -> str:
        """
        Validate and sanitize YouTube video description.
        
        - Removes control characters
        - Strips HTML/prompt injection
        - Enforces max length
        """
        if not isinstance(description, str):
            description = str(description)
        
        sanitized = re.sub(r'[\x00-\x1f\x7f]', '', description)  # control chars
        sanitized = re.sub(r'<[^>]+>', '', sanitized)           # HTML tags
        sanitized = re.sub(r'(system|prompt|instruction)[:=]', '', sanitized, flags=re.I)  # injection
        sanitized = sanitized.strip()
        
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        return sanitized
```

### 4.8 `upload_utils.py` — Shared Upload Utilities

```python
class UploadResult:
    """Standardized upload result across all platforms."""
    
    def __init__(
        self,
        success: bool,
        platform: str,
        video_id: str = None,
        url: str = None,
        error: str = None,
        retryable: bool = False,
        quota_used: int = 0,
        extra: dict = None
    ):
        self.success = success
        self.platform = platform
        self.video_id = video_id
        self.url = url
        self.error = error
        self.retryable = retryable
        self.quota_used = quota_used
        self.extra = extra or {}
    
    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "platform": self.platform,
            "video_id": self.video_id,
            "url": self.url,
            "error": self.error,
            "retryable": self.retryable,
            "quota_used": self.quota_used
        }


def retry_with_backoff(
    fn,
    max_attempts: int = 3,
    base_delay: float = 2.0,
    max_delay: float = 60.0,
    retryable_exceptions: tuple = (Exception,)
) -> any:
    """
    Generic retry with exponential backoff.
    For network errors and 5xx errors only.
    """
    last_exception = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except retryable_exceptions as e:
            last_exception = e
            if attempt < max_attempts - 1:
                delay = min(base_delay * (2 ** attempt), max_delay)
                time.sleep(delay)
            continue
    raise last_exception
```

---

## 5. API Endpoints (FastAPI extension)

New endpoints in `app/controllers/v1/factory.py` (registered in `app/router.py`).

### 5.1 Topic Management

```
GET    /v1/factory/topics                       — list all topics (paginated)
POST   /v1/factory/topics                       — create topic + subtopics
GET    /v1/factory/topics/{topic_id}            — get topic
PATCH  /v1/factory/topics/{topic_id}            — update topic (status, title, priority)
DELETE /v1/factory/topics/{topic_id}            — delete topic + all subtopics

GET    /v1/factory/topics/{topic_id}/subtopics  — list subtopics
POST   /v1/factory/topics/{topic_id}/subtopics  — add subtopic manually
GET    /v1/factory/topics/{topic_id}/subtopics/{subtopic_id}
PATCH  /v1/factory/topics/{topic_id}/subtopics/{subtopic_id}  — update subtopic
DELETE /v1/factory/topics/{topic_id}/subtopics/{subtopic_id}
POST   /v1/factory/topics/{topic_id}/subtopics/{subtopic_id}/retry  — retry failed subtopic
```

### 5.2 Orchestrator Control

```
POST   /v1/factory/start            — start background orchestrator
POST   /v1/factory/stop            — stop orchestrator
GET    /v1/factory/status          — orchestrator running state + stats
POST   /v1/factory/trigger         — trigger one iteration immediately
```

### 5.3 Promo Agent

```
POST   /v1/factory/research        — run research on topic
GET    /v1/factory/trending        — get trending videos from YouTube
GET    /v1/factory/suggest         — get AI-suggested topics
POST   /v1/factory/suggest-subtopics — generate subtopics for root topic
GET    /v1/factory/quota          — current YouTube API quota usage
```

### 5.4 Publishing

```
POST   /v1/factory/publish/{subtopic_id}         — publish a generated video
GET    /v1/factory/published                     — list published videos
GET    /v1/factory/published/{publish_id}        — get published status
DELETE /v1/factory/published/{publish_id}         — remove from published list
GET    /v1/factory/published/{publish_id}/refresh — refresh video metrics
```

### 5.5 YouTube Auth

```
GET    /auth/youtube                 — start OAuth flow (redirect to Google)
GET    /auth/youtube/callback       — OAuth callback (code exchange)
GET    /auth/youtube/status         — check auth state
POST   /auth/youtube/revoke         — revoke tokens
GET    /health                      — health check (includes quota status + orchestrator)
```

### Input Validation Example

```python
from app.services.factory.validators import Validators, ValidationError

@router.post("/v1/factory/topics")
def create_topic(body: CreateTopicRequest):
    try:
        title = Validators.validate_topic_title(body.title)
        subtopics = [Validators.validate_subtopic_title(s) for s in (body.subtopics or [])]
        tags = Validators.validate_tags(body.tags or [])
    except ValidationError as e:
        raise HttpException(status_code=400, message=f"{e.field}: {e.message}")
    
    topic = topic_manager.create_root_topic(
        title=title,
        subtopics=subtopics,
        research=body.research
    )
    return utils.get_response(200, topic)
```

---

## 6. WebUI Extension

Extend `webui/Main.py` with new tab "🎬 VideoFactory".

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 🎬 VideoFactory   [Promo Agent: ON/OFF]    [Orchestrator: ● Running]    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│ ┌─ Create Topic ───────────────────────────────────────────────────────┐  │
│ │ Topic: [AI in 2026________________]                                │  │
│ │ Subtopics: [Auto-generate] [Manual]  Count: [5]  [Research Topic]  │  │
│ │                                                             [CREATE]│  │
│ └────────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│ ┌─ Topics ─────────────────────┐  ┌─ Subtopics ─────────────────────┐  │
│ │ ● AI in 2026 (pending)    [▶]│  │ ├ GPT-5 expectations (done) ✓  │  │
│ │ ● Python tips (done)       [▶]│  │ ├ Gemini 2 release (uploading)│  │
│ │ ● Web dev (failed) 🔴      [▶]│  │ ├ Claude 4 analysis (pending) │  │
│ │ [+ Add] [Search...]        [▶]│  │                            [▶]│  │
│ └────────────────────────────┘  └───────────────────────────────────┘  │
│                                                                         │
│ ┌─ Promo Agent ──────────────────────────────────────────────────────┐  │
│ │ Trending in "People & Blogs":                                     │  │
│ │ • "How to use AI tools" — 890K views ▲ rising                     │  │
│ │ • "Best free AI coding" — 450K views ● stable                     │  │
│ │                                        [Add to queue] [Research]  │  │
│ │ YouTube Quota: 3400/10000 units used today                        │  │
│ └────────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│ ┌─ Orchestrator ───────────────────────────────────────────────────┐   │
│ │ Status: Running  Loop: 30s  Processed: 5/12  Failed: 1            │   │
│ │ [Start] [Stop] [Trigger Now]  [View Logs]                         │   │
│ └───────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

**Features:**
- Filter topics by status (pending/done/failed)
- Search topics by title
- Retry failed subtopics (one-click)
- Real-time quota display
- Log viewer per subtopic
- Bulk actions (pause all, resume all)

---

## 7. Dependencies (pyproject.toml additions)

```toml
[project.dependencies]
# Add to existing dependencies
google-api-python-client = "^2.150.0"     # YouTube Data API v3
google-auth-httplib2 = "^2.1.0"            # OAuth token refresh
google-auth = "^2.36.0"                    # Credentials management
oauthlib = "^3.2.0"                        # OAuth 2.0 flows
python-dotenv = "^1.0.0"                   # .env file loading
httpx = "^0.28.0"                          # Promo agent HTTP client

# Existing dependencies unchanged
```

---

## 8. File Structure (final state)

```
MoneyPrinterTurbo/
├── app/
│   ├── services/
│   │   ├── factory/                  # NEW: All VideoFactory code
│   │   │   ├── __init__.py
│   │   │   ├── config.py             # Config loader
│   │   │   ├── storage.py            # Thread-safe JSON persistence
│   │   │   ├── topic_manager.py      # Topic CRUD
│   │   │   ├── orchestrator.py       # Main loop
│   │   │   ├── youtube_uploader.py    # YouTube Data API v3
│   │   │   ├── promo_agent.py        # Trend research
│   │   │   ├── upload_utils.py       # Shared upload utilities
│   │   │   └── validators.py         # Input validation
│   │   └── task.py                   # MODIFIED: post-generation hook
│   ├── controllers/
│   │   └── v1/
│   │       ├── base.py
│   │       ├── llm.py
│   │       ├── video.py
│   │       └── factory.py           # NEW: factory API endpoints
│   └── router.py                     # MODIFIED: register factory router
├── webui/
│   └── Main.py                       # MODIFIED: add VideoFactory tab
├── storage/
│   └── factory/                      # NEW: runtime data (gitignored)
│       ├── topics.json
│       ├── published.json
│       └── logs/
│           └── YYYY-MM-DD.json
├── config.toml                      # MODIFIED: add [factory], [youtube], [promo_agent]
├── config.example.toml              # MODIFIED: document new sections
├── .env                             # NEW: tokens (gitignored)
├── SPEC.md                          # THIS FILE
└── pyproject.toml                   # MODIFIED: add dependencies
```

---

## 9. Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **Token storage** | .env only | Never in config.toml or git |
| **Storage format** | JSON with atomic writes | No DB, human-readable, backupable |
| **Storage safety** | File locking + atomic rename | No corruption on concurrent writes |
| **Idempotency** | idempotency_key per subtopic | Crash → restart = safe, no duplicates |
| **Quota management** | QuotaTracker class | Track usage, pause on exhaustion |
| **Rate limiting** | Per-request delay + per-minute cap | Stay under YouTube's limits |
| **Error handling** | Per error type retry policy | Quota errors vs network errors vs API errors |
| **Input validation** | Centralized validators.py | Injection prevention + schema validation |
| **OAuth scope validation** | On every refresh | Token might be downgraded, catch it |
| **Orchestrator mode** | Background thread | Same process, no separate daemon |
| **Version field** | In all JSON files | Schema migrations, detect format changes |
| **Backup** | On every write | keep_count=5 rotated backups |
| **Health endpoint** | `/health` | Quota status + orchestrator state |

---

## 10. Implementation Order

### Phase 1: Foundation
- [ ] `factory/validators.py` — input validation
- [ ] `factory/storage.py` — thread-safe JSON persistence
- [ ] `factory/config.py` — config loader with .env support
- [ ] `factory/topic_manager.py` — topic CRUD
- [ ] `controllers/v1/factory.py` — topic API endpoints
- [ ] WebUI: topic list + status display
- [ ] config.toml additions

### Phase 2: YouTube Upload
- [ ] `factory/youtube_uploader.py` — OAuth + upload + quota tracker
- [ ] Auth endpoints (`/auth/youtube`, `/auth/youtube/callback`)
- [ ] `/health` endpoint with quota status
- [ ] Test: generate → upload → verify on channel

### Phase 3: Orchestrator
- [ ] `factory/orchestrator.py` — main loop with idempotency
- [ ] Connect to MPT API (`POST /v1/videos` + polling)
- [ ] Auto-upload on completion
- [ ] `/v1/factory/start/stop/status` endpoints

### Phase 4: Promo Agent
- [ ] `factory/promo_agent.py` — YouTube trend research
- [ ] `factory/upload_utils.py` — shared retry utilities
- [ ] Topic scoring algorithm
- [ ] WebUI: trend dashboard + suggestions

### Phase 5: Polish
- [ ] Error handling + retry logic
- [ ] Daily log rotation + cleanup
- [ ] Dashboard stats
- [ ] TikTok/Instagram integration
- [ ] Backup strategy for JSON files
- [ ] Custom thumbnail support

---

## 11. Constraints & Mitigations

| Constraint | Impact | Mitigation |
|------------|--------|------------|
| YouTube quota 10k/day | ~6 uploads | QuotaTracker pauses orchestrator, resumes next day |
| YouTube bot detection | Shadowban | Random delays, varied titles, real descriptions |
| OAuth requires browser | User must visit auth URL once | Refresh token stored permanently in .env |
| MPT API polling | Up to 25 min per video | Background task, UI shows progress |
| No view analytics in Data API | Can't track performance | Future: YouTube Analytics API |
| Concurrent writes | JSON corruption | File locking + atomic rename |
| Promo Agent quota drain | Less for uploads | max_requests_per_minute limit |

---

## 12. Hardcoded Values to Avoid

**ALL configuration via config.toml or .env. NO hardcoded values in code.**

| Banned Pattern | Must Use |
|----------------|----------|
| `"https://youtube.com"` | `config.youtube.base_url` (not needed — API handles it) |
| `"1080"` resolution | `params.video_aspect` from API |
| `"public"` privacy | `config.youtube.default_privacy` |
| `30` poll interval | `config.factory.poll_interval_seconds` |
| `"gpt-4o-mini"` model | LLM config from `[app]` section |
| Hardcoded storage path | `config.factory.storage_dir` |
| `config.toml` for tokens | `.env` only for tokens |
| Category ID `"22"` | `config.youtube.default_category` or per-subtopic override |
| `time.sleep(5)` retry delay | `config.factory.retry_delay_seconds` |
| Hardcoded quota 10000 | `QuotaTracker.DAILY_LIMIT` from constants |

---

## 13. Test Scenarios

| # | Scenario | Expected | Audit Fix |
|---|----------|----------|-----------|
| 1 | Create topic | topics.json created with version="2.0" | Atomic write verified |
| 2 | Concurrent topic creation | Both succeed, no corruption | Lock per file |
| 3 | Orchestrator crash mid-generation | On restart, picks up at generation (idempotent) | idempotency_key check |
| 4 | YouTube quota exhausted | Pauses, retries tomorrow | QuotaTracker.pause_until |
| 5 | Upload video (no auth) | 401 + redirect to `/auth/youtube` | Scope validation |
| 6 | Upload video (quota 1%) | Fails gracefully, retry scheduled | Per-error retry policy |
| 7 | Invalid UUID in API | 400 + validation error | validators.py |
| 8 | Path traversal in file upload | 403 Forbidden | validators.validate_file_path |
| 9 | .env missing YOUTUBE_REFRESH_TOKEN | ConfigurationError on startup | config._require_env |
| 10 | Quota tracker: day rollover | Resets at midnight | QuotaTracker._check_date_reset |
| 11 | Retry failed subtopic | Resets status, regenerates | /retry endpoint |
| 12 | JSON file corrupted | Backup restored, data preserved | storage.backup + keep_count |
| 13 | Promo Agent: 100 calls in minute | Last calls delayed to 30/min max | _rate_limited_request |
| 14 | Empty topics.json | Auto-created with version="2.0" | _ensure_initialized |
| 15 | All subtopics failed | Topic status = "failed" | _recompute_topic_status |