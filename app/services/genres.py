"""Genre presets for the Storybeam pipeline.

Built-in genre definitions live in GENRE_DEFAULTS.  User-defined genres are
stored in ``genres.json`` next to ``config.toml``.  ``list_genres()`` merges
both, with user entries taking precedence (same id overwrites built-in).
"""

import json
import os
from copy import deepcopy
from typing import Any, Dict, List, Optional

from loguru import logger

from app.config import config as _cfg

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

def _genres_path() -> str:
    config_dir = os.path.dirname(_cfg.config_file)
    return os.path.join(config_dir, "genres.json")


# ---------------------------------------------------------------------------
# Built-in genre defaults
#
# Each genre has:
#   id         – stable slug used in API paths
#   name       – human-readable label (may contain emoji/Unicode)
#   aspect     – "portrait" (9:16) or "landscape" (16:9)
#   style_prompt – default art-direction hint fed to the storyboard/image steps
#   defaults   – partial VideoParams overrides suggested to the UI
# ---------------------------------------------------------------------------

GENRE_DEFAULTS: List[Dict[str, Any]] = [
    {
        "id": "shorts_facts",
        "name": "Shorts·факты",
        "aspect": "portrait",
        "style_prompt": "cinematic documentary, sharp photorealistic, dramatic lighting",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 5,
        },
        "builtin": True,
    },
    {
        "id": "story_cinema",
        "name": "Story·кино",
        "aspect": "portrait",
        "style_prompt": "soviet cinematic parable, rich oil-painting texture, warm amber palette",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 6,
        },
        "builtin": True,
    },
    {
        "id": "doc_long",
        "name": "Док·длинное",
        "aspect": "landscape",
        "style_prompt": "BBC-style documentary, high-contrast black-and-white archive aesthetic",
        "defaults": {
            "video_source": "pexels",
            "voice_name": "",
            "subtitle_enabled": True,
            "paragraph_number": 4,
            "video_clip_duration": 8,
        },
        "builtin": True,
    },
    {
        "id": "reel_lifestyle",
        "name": "Reel·лайфстайл",
        "aspect": "portrait",
        "style_prompt": "modern lifestyle photography, warm pastel tones, soft bokeh",
        "defaults": {
            "video_source": "pexels",
            "voice_name": "",
            "subtitle_enabled": True,
            "paragraph_number": 2,
            "video_clip_duration": 4,
        },
        "builtin": True,
    },
    {
        "id": "finance_us",
        "name": "Finance·US",
        "aspect": "portrait",
        "style_prompt": "flat_illustration",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 5,
            "story_i2v_provider": "veo",
            "story_i2v_scenes": 99,
            "story_factcheck": True,
            "story_transition": "dissolve",
            "subtitle_provider": "whisper",
            "niche": "everyday Americans building wealth from zero - financial psychology, hidden money rules, and true stories of ordinary people making or losing fortunes",
        },
        "builtin": True,
    },
    {
        "id": "psychology_us",
        "name": "Psychology·US",
        "aspect": "portrait",
        "style_prompt": "noir",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 5,
            "story_i2v_provider": "veo",
            "story_i2v_scenes": 99,
            "story_factcheck": True,
            "story_transition": "dissolve",
            "subtitle_provider": "whisper",
            "niche": "dark psychology, hidden persuasion, and the irrational human mind",
        },
        "builtin": True,
    },
    {
        "id": "history_us",
        "name": "History·US",
        "aspect": "portrait",
        "style_prompt": "cinematic_parable",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 6,
            "story_i2v_provider": "veo",
            "story_i2v_scenes": 99,
            "story_factcheck": True,
            "story_transition": "dissolve",
            "subtitle_provider": "whisper",
            "niche": "world history - the hidden decisions, betrayals and accidents that changed everything",
        },
        "builtin": True,
    },
    {
        "id": "soviet_tales",
        "name": "Soviet·быль",
        "aspect": "portrait",
        "style_prompt": "soviet",
        "defaults": {
            "video_source": "story",
            "voice_name": "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male",
            "subtitle_enabled": True,
            "paragraph_number": 1,
            "video_clip_duration": 6,
            "story_i2v_provider": "veo",
            "story_i2v_scenes": 99,
            "story_factcheck": True,
            "story_transition": "dissolve",
            "subtitle_provider": "whisper",
            "niche": "untold personal stories from Soviet everyday life - ordinary citizens in extraordinary circumstances and the absurdities of the system",
        },
        "builtin": True,
    },
]

# Index built-ins by id for fast lookup
_BUILTIN_BY_ID: Dict[str, Dict[str, Any]] = {g["id"]: g for g in GENRE_DEFAULTS}


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def _load_user_genres() -> Dict[str, Dict[str, Any]]:
    """Load user-defined genres from genres.json; return {} if absent/unreadable."""
    path = _genres_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
        logger.warning("genres.json does not contain a JSON object; ignoring user genres")
    except Exception as exc:
        logger.warning(f"failed to load genres.json: {exc}")
    return {}


def _save_user_genres(user_genres: Dict[str, Dict[str, Any]]) -> None:
    """Persist user-defined genres to genres.json."""
    path = _genres_path()
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(user_genres, fh, ensure_ascii=False, indent=2)
    except Exception as exc:
        logger.error(f"failed to save genres.json: {exc}")
        raise


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_genres() -> List[Dict[str, Any]]:
    """Return all genres: built-ins merged with user overrides (user wins on id clash)."""
    user = _load_user_genres()
    # Start from a deep copy of built-ins, then overlay user entries
    merged: Dict[str, Dict[str, Any]] = {g["id"]: deepcopy(g) for g in GENRE_DEFAULTS}
    for gid, gdata in user.items():
        # Strip the internal 'builtin' flag from user-stored entries
        entry = dict(gdata)
        entry.pop("builtin", None)
        merged[gid] = entry
    return list(merged.values())


def get_genre(genre_id: str) -> Optional[Dict[str, Any]]:
    """Return a single genre by id, or None if not found."""
    for g in list_genres():
        if g["id"] == genre_id:
            return g
    return None


def _validate_genre(data: Dict[str, Any], require_id: bool = True) -> None:
    """Raise ValueError on missing/invalid required fields."""
    if require_id and not data.get("id"):
        raise ValueError("genre 'id' is required and must be non-empty")
    if not data.get("name"):
        raise ValueError("genre 'name' is required and must be non-empty")
    aspect = data.get("aspect", "portrait")
    if aspect not in ("portrait", "landscape"):
        raise ValueError("genre 'aspect' must be 'portrait' or 'landscape'")


def create_genre(data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new user-defined genre.  Raises ValueError if id already exists."""
    _validate_genre(data)
    genre_id = str(data["id"]).strip()
    if get_genre(genre_id) is not None:
        raise ValueError(f"genre '{genre_id}' already exists")
    entry = {
        "id": genre_id,
        "name": str(data["name"]).strip(),
        "aspect": data.get("aspect", "portrait"),
        "style_prompt": str(data.get("style_prompt", "")).strip(),
        "defaults": dict(data.get("defaults") or {}),
        "prompts": dict(data.get("prompts") or {}),
    }
    user = _load_user_genres()
    user[genre_id] = entry
    _save_user_genres(user)
    return entry


def update_genre(genre_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Update an existing genre (built-in or user).  Creates a user override for built-ins."""
    existing = get_genre(genre_id)
    if existing is None:
        raise ValueError(f"genre '{genre_id}' not found")
    # Merge: existing fields as base, data as update; id is immutable
    updated = dict(existing)
    updated.pop("builtin", None)
    for field in ("name", "aspect", "style_prompt", "defaults", "prompts"):
        if field in data:
            updated[field] = data[field]
    updated["id"] = genre_id  # immutable
    _validate_genre(updated)
    user = _load_user_genres()
    user[genre_id] = updated
    _save_user_genres(user)
    return updated


def delete_genre(genre_id: str) -> None:
    """Delete a user-defined genre.  Raises ValueError if genre is a built-in or not found."""
    if get_genre(genre_id) is None:
        raise ValueError(f"genre '{genre_id}' not found")
    if genre_id in _BUILTIN_BY_ID:
        # Only allow deleting the user override, not the built-in baseline
        user = _load_user_genres()
        if genre_id not in user:
            raise ValueError(
                f"genre '{genre_id}' is a built-in and cannot be deleted; "
                "update it instead to create an override"
            )
        del user[genre_id]
        _save_user_genres(user)
        return
    user = _load_user_genres()
    if genre_id not in user:
        raise ValueError(f"genre '{genre_id}' not found")
    del user[genre_id]
    _save_user_genres(user)
