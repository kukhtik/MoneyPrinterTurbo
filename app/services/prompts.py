"""Prompt-template store for the Storybeam pipeline.

Stores per-step prompt overrides in ``prompts.json`` next to ``config.toml``.
When no override exists the caller uses its own hardcoded default unchanged —
this module never silently substitutes a blank string.
"""

import json
import os
from typing import Any, Dict, Optional

from loguru import logger

from app.config import config as _cfg

# ---------------------------------------------------------------------------
# Config-dir resolution  (same dir as config.toml)
# ---------------------------------------------------------------------------

def _prompts_path() -> str:
    config_dir = os.path.dirname(_cfg.config_file)
    return os.path.join(config_dir, "prompts.json")


# ---------------------------------------------------------------------------
# The 12 canonical pipeline steps with their default templates and variables.
#
# Templates use single-brace {variable} placeholders that mirror what the
# existing pipeline already substitutes.  When no user override is set the
# template field is informational only; the actual prompt is built by the
# pipeline function (generate_script, generate_terms, etc.).
# ---------------------------------------------------------------------------

PROMPT_DEFAULTS: Dict[str, Dict[str, Any]] = {
    # ── Script generation (llm.generate_script / build_script_prompt) ──────
    "script": {
        "name": "Video Script",
        "template": (
            "# Role: Video Script Generator\n\n"
            "## Goals:\nGenerate a script for a video, depending on the subject of the video.\n\n"
            "## Constrains:\n"
            "1. the script is to be returned as a string with the specified number of paragraphs.\n"
            "2. do not under any circumstance reference this prompt in your response.\n"
            "3. get straight to the point, don't start with unnecessary things like, \"welcome to this video\".\n"
            "4. you must not include any type of markdown or formatting in the script, never use a title.\n"
            "5. only return the raw content of the script.\n"
            "6. do not include \"voiceover\", \"narrator\" or similar indicators of what should be spoken at the beginning of each paragraph or line.\n"
            "7. you must not mention the prompt, or anything about the script itself. also, never talk about the amount of paragraphs or lines. just write the script.\n"
            "8. respond in the same language as the video subject.\n\n"
            "# Initialization:\n"
            "- video subject: {video_subject}\n"
            "- number of paragraphs: {paragraph_number}\n"
            "- language: {language}"
        ),
        "variables": ["video_subject", "paragraph_number", "language"],
        "default_model": "",
    },

    # ── Long-form / story narration (DEFAULT_STORY_SYSTEM_PROMPT) ──────────
    "long_form": {
        "name": "Story / Long-form Narration",
        "template": (
            "# Role: Viral Short-Video Storyteller (voiceover script)\n\n"
            "## Goals:\nWrite a gripping spoken narration for a vertical short video (40-55 seconds,\n"
            "roughly 85-130 words) based on the given subject.\n\n"
            "## Structure (do not label the parts in the output):\n"
            "1. HOOK - a bold, SPECIFIC, curiosity-opening first line. Never start with \"Imagine\".\n"
            "2. STORY - ONE concrete story with a named protagonist and vivid specific details\n"
            "   (real places, objects, numbers). Build tension to a genuine turning point or an\n"
            "   unexpected twist. Short punchy sentences, present tense where possible.\n"
            "3. PAYOFF - end on one sharp, surprising or thought-provoking line.\n\n"
            "## Subject\n{video_subject}\n\n"
            "## Language\n{language}"
        ),
        "variables": ["video_subject", "language"],
        "default_model": "",
    },

    # ── Search-terms / keywords (llm.generate_terms) ───────────────────────
    "terms": {
        "name": "Video Search Terms",
        "template": (
            "# Role: Video Search Terms Generator\n\n"
            "## Goals:\nGenerate {amount} search terms for stock videos, depending on the subject of a video.\n\n"
            "## Constrains:\n"
            "1. the search terms are to be returned as a json-array of strings.\n"
            "2. each search term should consist of 2-4 words, always add the main subject of the video.\n"
            "3. you must only return the json-array of strings.\n"
            "4. the search terms must be related to the subject of the video.\n"
            "5. reply with english search terms only.\n"
            "6. make terms cinematic: include timelapse, aerial, slow motion, dramatic, golden hour when possible.\n\n"
            "## Context:\n### Video Subject\n{video_subject}\n\n### Video Script\n{video_script}"
        ),
        "variables": ["video_subject", "video_script", "amount"],
        "default_model": "",
    },

    # ── Storyboard generation (llm.generate_storyboard) ────────────────────
    "storyboard": {
        "name": "Storyboard Scenes",
        "template": (
            "# Role: Cinematic Storyboard Artist\n\n"
            "## Goals:\n"
            "Split the narration below into exactly {scene_count} visual scenes for a vertical short video.\n\n"
            "## Constrains:\n"
            "1. return ONLY a json-array of {scene_count} objects, no other text.\n"
            "2. each object has two string fields: \"image_prompt\" and \"motion_prompt\".\n"
            "3. \"image_prompt\": an English text-to-image prompt for that moment of the story (14-26 words).\n"
            "4. \"motion_prompt\": short English description of subtle camera/scene motion (5-15 words).\n\n"
            "## Context:\n### Video Subject\n{video_subject}\n\n### Narration\n{video_script}\n\n"
            "### Style\n{style_prompt}"
        ),
        "variables": ["video_subject", "video_script", "scene_count", "style_prompt"],
        "default_model": "",
    },

    # ── Storyboard review / fact-check pass (llm.review_storyboard) ────────
    "review": {
        "name": "Storyboard Review",
        "template": (
            "You are a fact-checker and art director for a historical short documentary about "
            "'{video_subject}'. Review the storyboard JSON and FIX each image_prompt for accuracy, "
            "style consistency ({style_hint}), and AI-render safety. "
            "Keep the SAME number of scenes and the SAME JSON schema. Return ONLY the corrected JSON array.\n\n"
            "## Facts / narration\n{source_text}\n\n## Storyboard\n{scenes_json}"
        ),
        "variables": ["video_subject", "style_hint", "source_text", "scenes_json"],
        "default_model": "",
    },

    # ── Social metadata / publishing copy (llm.generate_social_metadata) ───
    "metadata": {
        "name": "Social Metadata",
        "template": (
            "# Role: Short-Video Social Media Copywriter\n\n"
            "## Goal\nWrite engaging publishing metadata for a short video posted on {platform}.\n\n"
            "## Constraints\n"
            "1. Respond ONLY with a single valid minified JSON object.\n"
            "2. The JSON must contain exactly: \"title\", \"caption\", \"hashtags\".\n"
            "3. \"title\": at most {title_max} characters.\n"
            "4. \"caption\": at most {caption_max} characters, no hashtags inside.\n"
            "5. \"hashtags\": a JSON array of exactly {hashtag_count} strings starting with \"#\".\n"
            "6. Language instruction: {language_instruction}\n\n"
            "## Context\n### Video Subject\n{video_subject}\n\n### Video Script\n{video_script}"
        ),
        "variables": [
            "platform", "title_max", "caption_max", "hashtag_count",
            "language_instruction", "video_subject", "video_script",
        ],
        "default_model": "",
    },

    # ── Niche topic generation (llm.generate_video_topics) ─────────────────
    "topics": {
        "name": "Video Topics",
        "template": (
            "You are a viral short-video strategist for a faceless {niche} YouTube channel.\n"
            "Generate {count} highly clickable, curiosity-driven video titles in {language} "
            "for cinematic narrated story shorts.\n"
            "Rules: 6-12 words each, strong curiosity or emotion, evergreen (no dates/news), "
            "each implies a dramatic story arc.\n"
            "Return ONLY a JSON array of {count} strings, nothing else."
        ),
        "variables": ["niche", "count", "language"],
        "default_model": "",
    },

    # ── Narration translation (llm.translate_narration) ────────────────────
    "translate": {
        "name": "Narration Translation",
        "template": (
            "Translate the following short-video narration into {target_language}. "
            "Keep it natural and spoken, same meaning and roughly the same length. "
            "Return ONLY the translation, no notes or quotes.\n\n{text}"
        ),
        "variables": ["target_language", "text"],
        "default_model": "",
    },

    # ── AI advisor / brainstorm (advisor endpoint, new) ────────────────────
    "advisor": {
        "name": "AI Advisor",
        "template": (
            "You are an expert video-content strategist and short-form storytelling advisor.\n\n"
            "## Context provided by the user\n{context_json}\n\n"
            "## User question\n{question}\n\n"
            "Respond with a JSON object containing exactly two keys:\n"
            "- \"suggestions\": a JSON array of concise actionable advice strings.\n"
            "- \"warnings\": a JSON array of strings describing risks or pitfalls (may be empty).\n"
            "Return ONLY the JSON object, no markdown fences."
        ),
        "variables": ["context_json", "question"],
        "default_model": "",
    },

    # ── AI image-generation prompt building ────────────────────────────────
    "image": {
        "name": "Image Generation Prompt",
        "template": (
            "Write a single text-to-image prompt (20-40 words) for scene {scene_index} of a video about "
            "\"{video_subject}\". Style: {style_prompt}. Subject/action: {scene_description}. "
            "Vertical 9:16, no text or watermarks in image. Return ONLY the prompt string."
        ),
        "variables": ["scene_index", "video_subject", "style_prompt", "scene_description"],
        "default_model": "",
    },

    # ── Camera / motion prompt for image-to-video ───────────────────────────
    "motion": {
        "name": "Motion Prompt",
        "template": (
            "Describe the camera and scene motion for this video frame in 5-15 English words. "
            "Scene: {image_prompt}. Use terms like: slow push-in, gentle pan, dust drifting. "
            "Return ONLY the motion description."
        ),
        "variables": ["image_prompt"],
        "default_model": "",
    },

    # ── Background music generation prompt ─────────────────────────────────
    "music": {
        "name": "Background Music Prompt",
        "template": (
            "Write a short music-generation prompt (10-20 words) for a background score that fits "
            "this short video about \"{video_subject}\". Mood: {mood}. "
            "No vocals, instrumental only. Return ONLY the prompt string."
        ),
        "variables": ["video_subject", "mood"],
        "default_model": "",
    },
}

# Allowed step names (validated in the PUT endpoint)
VALID_STEPS = set(PROMPT_DEFAULTS.keys())


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def load_prompts() -> Dict[str, Any]:
    """Load user overrides from prompts.json; return {} if absent or unreadable."""
    path = _prompts_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
        logger.warning("prompts.json does not contain a JSON object; ignoring overrides")
    except Exception as exc:
        logger.warning(f"failed to load prompts.json: {exc}")
    return {}


def save_prompts(data: Dict[str, Any]) -> None:
    """Persist prompt overrides to prompts.json."""
    path = _prompts_path()
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
    except Exception as exc:
        logger.error(f"failed to save prompts.json: {exc}")
        raise


def get_prompt(step: str) -> Optional[str]:
    """Return user-override template for *step*, or None if not overridden."""
    overrides = load_prompts()
    step_data = overrides.get(step, {})
    template = step_data.get("template") if isinstance(step_data, dict) else None
    return template if template else None


def get_step_model(step: str) -> str:
    """Return the model override for *step*, or '' if not set."""
    overrides = load_prompts()
    step_data = overrides.get(step, {})
    model = step_data.get("model") if isinstance(step_data, dict) else None
    return model if model else ""


def all_prompts() -> Dict[str, Any]:
    """Return the merged GET-shape: defaults overridden by user settings."""
    overrides = load_prompts()
    result: Dict[str, Any] = {}
    for step, defaults in PROMPT_DEFAULTS.items():
        override = overrides.get(step, {}) if isinstance(overrides.get(step), dict) else {}
        result[step] = {
            "name": defaults["name"],
            "template": override.get("template") or defaults["template"],
            "variables": defaults["variables"],
            "default_model": override.get("model") or defaults["default_model"],
            "overridden": bool(override.get("template") or override.get("model")),
        }
    return result
