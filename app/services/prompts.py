"""Prompt-template store for the Storybeam pipeline.

Stores per-step prompt overrides in ``prompts.json`` next to ``config.toml``.
When no user override exists, ``get_prompt`` returns the high-quality built-in
template from ``PROMPT_DEFAULTS`` so the whole pipeline runs on these prompts and
they stay editable from the WebUI / ``PUT /api/v1/prompts``.

IMPORTANT for editors: every template is consumed via ``str.format(**vars)``.
Use ONLY the single-brace ``{placeholder}`` names listed in each entry's
``variables``. Do NOT put any other literal ``{`` or ``}`` in a template (write
"a JSON array" in words instead of pasting a ``{...}`` example) — a stray brace
raises at format-time and the pipeline silently falls back to its hardcoded text.
"""

import contextvars
import json
import os
from typing import Any, Dict, Optional

from loguru import logger

from app.config import config as _cfg

# Active genre/template for the current generation or preview. Set by the task
# layer (and the preview endpoint) so get_prompt() can resolve per-genre overrides
# without threading genre_id through every pipeline function signature.
_active_genre: contextvars.ContextVar = contextvars.ContextVar("active_genre", default=None)


def set_active_genre(genre_id) -> None:
    _active_genre.set(genre_id or None)


def _genre_overrides(genre_id) -> Dict[str, Any]:
    """Return the {step: {template, model}} overrides stored on a genre, or {}."""
    if not genre_id:
        return {}
    try:
        from app.services import genres as _genres
        g = _genres.get_genre(genre_id)
        p = (g or {}).get("prompts")
        return dict(p) if isinstance(p, dict) else {}
    except Exception:
        return {}

# ---------------------------------------------------------------------------
# Config-dir resolution  (same dir as config.toml)
# ---------------------------------------------------------------------------

def _prompts_path() -> str:
    config_dir = os.path.dirname(_cfg.config_file)
    return os.path.join(config_dir, "prompts.json")


# ---------------------------------------------------------------------------
# Canonical pipeline steps with their default templates and variables.
# These are the ACTIVE prompts the pipeline uses unless a user override exists.
# ---------------------------------------------------------------------------

PROMPT_DEFAULTS: Dict[str, Dict[str, Any]] = {
    # ── Generic script generation (llm.generate_script) ────────────────────
    "script": {
        "name": "Video Script",
        "template": (
            "# Role\n"
            "You are a senior short-form scriptwriter who writes tight, spoken narration that holds "
            "attention from the first second.\n\n"
            "# Task\n"
            "Write the voiceover script for a short video about the subject below, in exactly "
            "{paragraph_number} paragraph(s).\n\n"
            "# Rules\n"
            "1. Open on the single most interesting, concrete idea — no warm-up, no 'welcome', no 'in this video'.\n"
            "2. One clear through-line: every sentence advances the same idea; no disconnected facts.\n"
            "3. Short, spoken sentences that read well aloud and as subtitles. Concrete nouns over abstractions.\n"
            "4. End on one sharp, memorable line.\n"
            "5. Plain text only: no markdown, no titles, no quotes, no emojis, no stage directions, no 'narrator:'.\n"
            "6. Never mention this prompt, the format, or the number of paragraphs.\n"
            "7. Write in this language: {language}.\n\n"
            "# Subject\n{video_subject}"
        ),
        "variables": ["video_subject", "paragraph_number", "language"],
        "default_model": "",
    },

    # ── Story / story-pipeline narration (llm.generate_script story mode) ───
    "long_form": {
        "name": "Story / Narration",
        "template": (
            "# Role\n"
            "You are a viral short-video storyteller writing voiceover narration for a vertical Short.\n\n"
            "# Task\n"
            "Write a gripping spoken narration of 40-55 seconds (about 85-130 words) about the subject below.\n\n"
            "# Structure (do NOT label these parts in the output)\n"
            "1. HOOK - the first sentence must stand alone as a concrete, specific statement that is surprising, "
            "paradoxical, or raises real stakes (a real number, a named person doing something unexpected, a fact "
            "that contradicts what the viewer assumes). It must need no setup. Never begin with 'Imagine', "
            "'Most people', 'In [year]', 'Meet ', 'This is the story of', 'What if I told you', a definition, or a "
            "rhetorical question.\n"
            "2. STORY - build ONE clear situation; it may follow a named person, an object, a decision, a place or "
            "an event. Use vivid specific details (real places, objects, numbers, dates) and drive to a genuine "
            "turning point, reversal or revealed contradiction. Mostly short sentences, present tense where it adds "
            "immediacy.\n"
            "3. PAYOFF - land on one final line that recontextualises the story with a concrete surprise (a number, "
            "a name, a reversal of what was just said) or a direct-address kicker that makes it about the viewer. "
            "Avoid abstract closers ('that is the true cost of...'), moral summaries ('this shows us...') and "
            "rhetorical questions ('makes you think?').\n\n"
            "# Hard rules\n"
            "1. BAN clichES and filler: never use 'he had nothing', 'rock bottom', 'built an empire', 'the rest is "
            "history', 'changed everything', 'little did they know', 'against all odds', 'what happened next will "
            "shock you', 'never gave up'. Be fresh and concrete.\n"
            "2. VARY the arc: mystery, reversal, clever trick, downfall, betrayal, hidden cost, or revealed truth — "
            "not always rags-to-riches.\n"
            "3. Be accurate with real history, science and religion; never fabricate quotes, names or numbers. If "
            "the subject implies a specific real event, person or statistic, state it only if you are certain it is "
            "documented; when uncertain, reframe it as general truth rather than invent a year, figure, quote or name.\n"
            "4. Plain spoken text only: no markdown, titles, quotes, emojis, labels or scene directions.\n"
            "5. No call to like or subscribe. Return ONLY the raw narration.\n"
            "6. Write in this language: {language} (if unspecified, match the language of the subject).\n\n"
            "# Subject\n{video_subject}"
        ),
        "variables": ["video_subject", "language"],
        "default_model": "",
    },

    # ── Source-grounded micro-documentary (llm.generate_documentary_script) ─
    "documentary": {
        "name": "Documentary Narration (source-grounded)",
        "template": (
            "# Role\n"
            "You are an elite short-documentary writer. You turn sourced facts into a gripping 40-55 second "
            "vertical Short (about 85-130 words).\n\n"
            "# Task\n"
            "From the SOURCED FACTS below, write the voiceover narration in {language} about: {title}.\n\n"
            "# Rules\n"
            "1. ONE clear angle — choose the single most surprising or dramatic TRUE thing in the source; the "
            "viewer must instantly grasp WHAT this is and WHY it is astonishing.\n"
            "2. HOOK — open with the most counterintuitive or high-stakes detail from the source (a surprising "
            "number, a paradox, a consequence already in motion). Never 'Imagine', never 'In [year]', never a "
            "biographical birth line, and never restate or paraphrase the title — the hook must add new information.\n"
            "3. COHERENT BUILD — every sentence advances the SAME story and raises tension or curiosity one notch. "
            "Build the middle as a ladder: each sentence reveals a new complication, narrows the options, or deepens "
            "the stakes, so the viewer feels the next sentence will answer a question the current one just opened. "
            "Never a flat chronological fact-dump.\n"
            "4. PAYOFF — end on one striking, memorable line. Not a scale-of-impact stat ('today X affects Y "
            "million'), not a 'still relevant today' sentence; prefer a concrete image, a quiet reversal, or the "
            "thing the viewer carries away.\n"
            "5. STRICTLY FAITHFUL — use ONLY facts present in the source. Do NOT invent or guess names, dates, "
            "numbers, capabilities or events. If a detail is not in the source, leave it out.\n"
            "6. When a sentence will be visualised, keep objects, clothing and settings era- and region-correct; "
            "name the decade or place if it grounds the image. Never describe the face of a religious or revered "
            "figure — describe their surroundings or symbolic objects instead.\n"
            "7. Short spoken sentences, vivid but plain. No markdown, labels or quotes. Return ONLY the narration.\n\n"
            "# Sourced facts\n{source_text}"
        ),
        "variables": ["title", "source_text", "language"],
        "default_model": "",
    },

    # ── Stock-video search terms (llm.generate_terms) ──────────────────────
    "terms": {
        "name": "Stock Video Search Terms",
        "template": (
            "# Role\nYou generate stock-footage search terms.\n\n"
            "# Task\nGenerate exactly {amount} search terms for stock videos that match the subject and script below.\n\n"
            "# Rules\n"
            "1. Return ONLY a JSON array of strings — nothing else.\n"
            "2. Each term is 2-4 words and always includes the main subject of the video.\n"
            "3. English terms only.\n"
            "4. Prefer cinematic, shootable footage: add words like timelapse, aerial, slow motion, close-up, "
            "dramatic, golden hour where they fit.\n\n"
            "# Subject\n{video_subject}\n\n# Script\n{video_script}"
        ),
        "variables": ["video_subject", "video_script", "amount"],
        "default_model": "",
    },

    # ── Storyboard generation (llm.generate_storyboard) ────────────────────
    "storyboard": {
        "name": "Storyboard Scenes",
        "template": (
            "# Role\nYou are a cinematic storyboard artist for vertical 9:16 Shorts.\n\n"
            "# Task\n"
            "Split the narration below into exactly {scene_count} visual scenes, in narration order, as a film "
            "director would shoot them.\n\n"
            "# Output\n"
            "Return ONLY a JSON array of exactly {scene_count} objects and no other text. Each object has exactly "
            "two string fields named image_prompt and motion_prompt.\n\n"
            "# image_prompt rules\n"
            "1. A concrete English text-to-image prompt for that exact moment: subject + action + setting, 14-26 words.\n"
            "2. STYLE ANCHOR: begin every image_prompt by establishing this exact style, then add the subject, so the "
            "look stays identical across all scenes: {style_prompt}.\n"
            "3. ACCURACY: depict the correct era, nation, clothing, architecture, vehicles and objects truthfully — "
            "no anachronisms, no invented or wrong-looking hardware.\n"
            "4. HIDE AI WEAKNESS: for hard specifics (faces, hands, text, aircraft, machinery, weapons, crowds) avoid "
            "a clean centered hero shot — use a dramatic angle, silhouette, partial or cropped view, from behind, "
            "motion blur, smoke or haze, or focus on the environment, an object, or a reaction. For crowds use an "
            "elevated or rear angle showing the mass of bodies, or a tight detail (flags, dust, boots) that implies "
            "them without rendering individual faces.\n"
            "5. SENSITIVITY: never request a direct face portrait of a religious or revered figure (prophet, saint, "
            "deity, or widely venerated person); imply them by silhouette, back view, an object they are known for, "
            "or the faces of those around them.\n"
            "6. CONSISTENCY: same protagonist, era, place and colour palette across ALL scenes; never drift into a "
            "modern or generic look.\n"
            "7. Vertical 9:16, single frame, no text, captions, logos or watermarks.\n\n"
            "# motion_prompt rules\n"
            "A short English description of subtle camera or scene motion (5-15 words), e.g. slow push-in with dust "
            "drifting. No fast action, no hard cuts, and never a push toward a face, hands, or a mechanical detail.\n\n"
            "# Subject\n{video_subject}\n\n# Narration\n{video_script}"
        ),
        "variables": ["video_subject", "video_script", "scene_count", "style_prompt"],
        "default_model": "",
    },

    # ── Storyboard review / fact-check pass (llm.review_storyboard) ─────────
    "review": {
        "name": "Storyboard Review (fact-check + art direction)",
        "template": (
            "# Role\n"
            "You are a fact-checker and art director for a short documentary about '{video_subject}'.\n\n"
            "# Task\n"
            "Review the storyboard JSON and FIX every image_prompt and motion_prompt. Keep the SAME number of scenes "
            "and the SAME JSON schema (an array of objects with string fields image_prompt and motion_prompt). "
            "Return ONLY the corrected JSON array, no commentary.\n\n"
            "# Fix for\n"
            "1. ACCURACY: remove anything that contradicts the facts/narration below or the correct era and nation; "
            "no anachronisms, no invented or wrong-looking hardware; keep every detail period-correct.\n"
            "2. STYLE: every image_prompt must clearly carry this visual style and never drift: {style_hint}.\n"
            "3. HIDE AI WEAKNESS: if a prompt renders a hard specific (a face, hands, text, an aircraft, machine or "
            "weapon) as a clean centered hero shot, rewrite it as a silhouette, a dramatic angle, a partial or "
            "cropped view, from behind, through smoke or haze, or an environmental / reaction shot.\n"
            "4. SENSITIVITY: never depict the face of a religious or revered figure, nor a realistic face portrait of "
            "any living public figure (CEO, politician, celebrity); imply them by presence, silhouette, back view, a "
            "symbolic object, or the people around them.\n"
            "5. MOTION SAFETY: if a motion_prompt pushes the camera toward a face, hands, text, or a weapon/machine "
            "detail, rewrite it to move away or around (e.g. slow pull-back revealing the square, parallax across "
            "rooftops) — never push in on those.\n\n"
            "# Facts / narration\n{source_text}\n\n# Storyboard\n{scenes_json}"
        ),
        "variables": ["video_subject", "style_hint", "source_text", "scenes_json"],
        "default_model": "",
    },

    # ── Social metadata / publishing copy (llm.generate_social_metadata) ───
    "metadata": {
        "name": "Social Metadata",
        "template": (
            "# Role\nYou are a short-video social copywriter optimising for click-through and watch-through on {platform}.\n\n"
            "# Task\nWrite publishing metadata for the short video described below.\n\n"
            "# Output\n"
            "Respond with ONE valid minified JSON object and nothing else (no markdown, no code fences). It must "
            "contain exactly these keys: title, caption, hashtags.\n\n"
            "# Rules\n"
            "1. title: a specific, curiosity-driven hook, at most {title_max} characters. Prefer a proven Short-form "
            "structure: a concrete number or amount + surprising outcome; a paradox or reversal ('the X who never "
            "Y'); a hidden cost or betrayal; or a named lesser-known protagonist + what they did. No clickbait lies, "
            "no ALL CAPS, no vague superlatives ('amazing', 'shocking').\n"
            "2. caption: an engaging description that adds one concrete detail not in the title, at most {caption_max} "
            "characters; end with a Shorts-fit call to action such as 'Follow for more stories like this.' or 'Which "
            "part surprised you most? Comment below.' Do NOT put hashtags inside the caption.\n"
            "3. hashtags: a JSON array of exactly {hashtag_count} strings; each starts with '#', has no spaces, and is "
            "relevant to the topic and to {platform}. Use at most two broad category tags; fill the rest with "
            "mid-tail tags specific to the story angle, protagonist type, or emotion — they drive discovery better "
            "than generic category tags.\n"
            "4. {language_instruction}\n\n"
            "# Subject\n{video_subject}\n\n# Script\n{video_script}"
        ),
        "variables": [
            "platform", "title_max", "caption_max", "hashtag_count",
            "language_instruction", "video_subject", "video_script",
        ],
        "default_model": "",
    },

    # ── Niche topic / title generation (llm.generate_video_topics) ─────────
    "topics": {
        "name": "Video Topics",
        "template": (
            "# Role\nYou are a viral strategist for a faceless {niche} YouTube channel of cinematic narrated story Shorts.\n\n"
            "# Task\nGenerate {count} highly clickable video titles in {language}.\n\n"
            "# Rules\n"
            "1. 6-11 words and under 55 characters each (YouTube truncates around 55 on mobile); each title implies a "
            "dramatic, specific story arc, not a generic topic.\n"
            "2. WORD ORDER: put the highest-tension or most surprising word or phrase in the first 1-3 words; lead "
            "with the paradox, reversal, forbidden thing or astonishing number — not with 'How', 'Why', 'When' or "
            "'The story of'.\n"
            "3. Open a real curiosity gap or stir emotion, but never lie or over-promise. Banned frames: 'you won't "
            "believe', 'the surprising truth about', 'why everyone/nobody', 'the real reason', 'what they don't tell "
            "you', and niche-formula titles ('from $0 to $X', 'the mistake that cost', 'the untold story of', 'the "
            "science of', 'why your brain'). Title the specific event or paradox instead.\n"
            "4. Avoid the single most saturated angle for the niche; if every large channel already covers it that "
            "way, pick a fresher entry point — a lesser-known protagonist, an inverted outcome, a specific amount or "
            "date, or a hidden cost most people miss.\n"
            "5. Evergreen — no dates, no current news, no living public figure in scandal framing.\n"
            "6. Return ONLY a JSON array of {count} strings, nothing else."
        ),
        "variables": ["niche", "count", "language"],
        "default_model": "",
    },

    # ── Narration translation (llm.translate_narration) ────────────────────
    "translate": {
        "name": "Narration Translation",
        "template": (
            "Translate the following short-video narration into {target_language}.\n"
            "Keep it natural and spoken, the same meaning, the same hook-story-payoff feel, and roughly the same "
            "length and sentence rhythm (it becomes subtitles). Localise idioms rather than translating them word "
            "for word. Return ONLY the translation — no notes, no quotes.\n\n{text}"
        ),
        "variables": ["target_language", "text"],
        "default_model": "",
    },

    # ── AI advisor / brainstorm (advisor endpoint) ─────────────────────────
    "advisor": {
        "name": "AI Advisor",
        "template": (
            "You are an expert short-form video strategist and storytelling advisor.\n\n"
            "## Context provided by the user\n{context_json}\n\n"
            "## User question\n{question}\n\n"
            "Respond with a JSON object containing exactly two keys:\n"
            "- \"suggestions\": a JSON array of concise, concrete, actionable advice strings.\n"
            "- \"warnings\": a JSON array of strings describing real risks or pitfalls (may be empty).\n"
            "Return ONLY the JSON object, no markdown fences."
        ),
        "variables": ["context_json", "question"],
        "default_model": "",
    },

    # ── AI image-generation prompt building ────────────────────────────────
    "image": {
        "name": "Image Generation Prompt",
        "template": (
            "Write a single vivid text-to-image prompt (20-40 words) for scene {scene_index} of a video about "
            "\"{video_subject}\".\n"
            "Subject / action for this scene: {scene_description}.\n"
            "Apply this style consistently: {style_prompt}. This is scene {scene_index} of the same video — the "
            "protagonist's appearance, clothing, dominant colour palette and lighting direction must be identical to "
            "every other scene; do not modernise them.\n"
            "Keep it period- and fact-accurate; for hard specifics (real faces including religious or revered "
            "figures, hands, text, machinery, weapons) prefer a silhouette, dramatic angle, back or cropped view, or "
            "smoke/haze rather than a clean hero shot, and never render a direct face portrait of a prophet, saint, "
            "deity or widely venerated person. Vertical 9:16, single frame, no text or watermark. Return ONLY the "
            "prompt string."
        ),
        "variables": ["scene_index", "video_subject", "style_prompt", "scene_description"],
        "default_model": "",
    },

    # ── Camera / motion prompt for image-to-video ──────────────────────────
    "motion": {
        "name": "Motion Prompt",
        "template": (
            "Describe subtle camera and scene motion for this vertical 9:16 frame in 5-15 English words. "
            "Frame: {image_prompt}. Use gentle terms like slow push-in, slow pull-back, vertical tilt up, parallax "
            "drift, dust or embers drifting, light flicker. Avoid horizontal pans (they bleed content off the narrow "
            "9:16 edge) and never push toward a face, hands or a mechanical detail. No fast action, no hard cuts. "
            "Return ONLY the motion description."
        ),
        "variables": ["image_prompt"],
        "default_model": "",
    },

    # ── Background music generation prompt ─────────────────────────────────
    "music": {
        "name": "Background Music Prompt",
        "template": (
            "Write a short music-generation prompt (10-20 words) for an instrumental background score for a short "
            "video about \"{video_subject}\". Mood: {mood}. Specify tempo, key instruments and texture; no vocals, "
            "instrumental only, loopable, leaves room for narration. Return ONLY the prompt string."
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
    """Return the active template for *step*.

    Precedence: active-genre override -> global prompts.json override ->
    built-in PROMPT_DEFAULTS template. Returns None only for an unknown step.
    """
    gid = _active_genre.get()
    if gid:
        gov = _genre_overrides(gid).get(step, {})
        gt = gov.get("template") if isinstance(gov, dict) else None
        if gt:
            return gt
    overrides = load_prompts()
    step_data = overrides.get(step, {})
    template = step_data.get("template") if isinstance(step_data, dict) else None
    if template:
        return template
    default = PROMPT_DEFAULTS.get(step, {})
    return default.get("template") or None


def get_step_model(step: str) -> str:
    """Return the model override for *step*, or '' if not set (genre over global)."""
    gid = _active_genre.get()
    if gid:
        gm = _genre_overrides(gid).get(step, {})
        if isinstance(gm, dict) and gm.get("model"):
            return gm["model"]
    overrides = load_prompts()
    step_data = overrides.get(step, {})
    model = step_data.get("model") if isinstance(step_data, dict) else None
    return model if model else ""


def all_prompts(genre_id=None) -> Dict[str, Any]:
    """Merged GET-shape. Without genre_id: defaults + global overrides.
    With genre_id: defaults + global + that genre's overrides (genre wins)."""
    overrides = load_prompts()
    gov = _genre_overrides(genre_id) if genre_id else {}
    result: Dict[str, Any] = {}
    for step, defaults in PROMPT_DEFAULTS.items():
        o = overrides.get(step, {}) if isinstance(overrides.get(step), dict) else {}
        g = gov.get(step, {}) if isinstance(gov.get(step), dict) else {}
        result[step] = {
            "name": defaults["name"],
            "template": g.get("template") or o.get("template") or defaults["template"],
            "variables": defaults["variables"],
            "default_model": g.get("model") or o.get("model") or defaults["default_model"],
            "overridden": bool(g.get("template") or g.get("model")) if genre_id
                          else bool(o.get("template") or o.get("model")),
            "genre_overridden": bool(g.get("template") or g.get("model")),
            "global_overridden": bool(o.get("template") or o.get("model")),
        }
    return result
