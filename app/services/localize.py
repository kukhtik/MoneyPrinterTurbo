"""
Multi-language micro-documentary pipeline.

Render the visuals ONCE, then localize to many languages cheaply: reuse the
generated scene clips and only redo the voice (ElevenLabs is multilingual - same
voice id for every language) + whisper subtitles + remux. Visuals (images + i2v)
are the expensive part and are paid for once.
"""

import os
import shutil

from loguru import logger

from app.models.schema import VideoAspect, VideoParams
from app.services import llm
from app.services import research
from app.services import task as tm
from app.utils import utils

# code -> human name (ElevenLabs multilingual covers all of these with one voice)
LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "pt": "Portuguese",
    "de": "German",
    "fr": "French",
    "ru": "Russian",
}

DEFAULT_VOICE = "elevenlabs:JBFqnCBsd6RMkjVDRZzb-Male"


def _params(subject, script, lang_code, voice_name, style_prompt, aspect):
    aspectv = VideoAspect.portrait.value if aspect == "portrait" else VideoAspect.landscape.value
    return VideoParams(
        video_subject=subject,
        video_script=script,
        video_aspect=aspectv,
        video_source="story",
        image_provider="auto",
        animate_provider="hybrid",   # i2v hook + Ken Burns (only on the first/base render)
        music_mode="random",
        voice_name=voice_name,
        video_language=lang_code,
        video_clip_duration=5,
        video_count=1,
        style_prompt=style_prompt,
    )


def make_multilang(task_id, subject, script_en, languages, voice_name=DEFAULT_VOICE,
                   style_prompt="soviet", aspect="portrait", on_log=None):
    """Render the base (English) video, then localize. Returns {lang: final_path}.
    Scene clips are reused across languages (the base render makes them; later
    languages reuse the existing scene-*.mp4)."""

    def log(m):
        logger.info(m)
        if on_log:
            try:
                on_log(m)
            except Exception:
                pass

    outdir = utils.task_dir(task_id)
    os.makedirs(outdir, exist_ok=True)
    results = {}

    log("rendering base visuals + English voice ...")
    r = tm.start(task_id=task_id, params=_params(subject, script_en, "en", voice_name, style_prompt, aspect))
    if not r or not r.get("videos"):
        log("base render failed")
        return results
    en_out = os.path.join(outdir, "final_en.mp4")
    shutil.copy(r["videos"][0], en_out)
    results["en"] = en_out
    log(f"  en -> {en_out}")

    for code, name in languages.items():
        if code == "en":
            continue
        try:
            log(f"localizing -> {name} ({code})")
            script_l = llm.translate_narration(script_en, name)
            rl = tm.start(task_id=task_id, params=_params(subject, script_l, code, voice_name, style_prompt, aspect))
            if rl and rl.get("videos"):
                out = os.path.join(outdir, f"final_{code}.mp4")
                shutil.copy(rl["videos"][0], out)
                results[code] = out
                log(f"  {code} -> {out}")
            else:
                log(f"  {code} FAILED (no video)")
        except Exception as e:
            log(f"  {code} FAILED: {e}")
    return results


def make_documentary(query, task_id, languages=None, src_lang="en",
                     style_prompt="soviet", voice_name=DEFAULT_VOICE, on_log=None):
    """Full pipeline: research a real topic on Wikipedia, write a grounded
    documentary script, render + localize. Returns {source, title, finals}."""
    languages = languages or LANGUAGES
    fact = research.research_topic(query, src_lang)
    if not fact:
        raise ValueError(f"no Wikipedia article found for: {query}")
    script_en = llm.generate_documentary_script(fact["title"], fact["extract"], "English")
    finals = make_multilang(task_id, fact["title"], script_en, languages,
                            voice_name=voice_name, style_prompt=style_prompt, on_log=on_log)
    return {"source": fact["url"], "title": fact["title"], "script_en": script_en, "finals": finals}
