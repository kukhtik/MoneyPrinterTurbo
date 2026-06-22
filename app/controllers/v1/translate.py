"""Translate-all endpoint.

POST /api/v1/tasks/{task_id}/translate
    Body: {"languages": ["en","ru","es"]}  (optional – defaults to config translate_languages)
    Returns: {"job_id": "<uuid>"}

GET /api/v1/translate/{job_id}
    Returns job status: {job_id, status, progress, results, error}

The heavy work runs in a background thread using the existing
localize.make_multilang() pipeline.  Progress is tracked via the
state.set_batch / state.update_batch / state.get_batch accessors
(same mechanism as the batch video endpoint from M1a).
"""
import threading
import uuid
from typing import Any, Dict, List, Optional

from fastapi import Depends, Path, Request
from loguru import logger
from pydantic import BaseModel

from app.config import config
from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.exception import HttpException
from app.services.state import state
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])

# ---------------------------------------------------------------------------
# Default languages (overridden by config translate_languages)
# ---------------------------------------------------------------------------

_DEFAULT_LANGUAGES = ["en", "ru", "es"]


def _get_default_languages() -> List[str]:
    cfg_value = config.app.get("translate_languages", _DEFAULT_LANGUAGES)
    if isinstance(cfg_value, list):
        return [str(x).strip() for x in cfg_value if str(x).strip()]
    if isinstance(cfg_value, str):
        return [x.strip() for x in cfg_value.split(",") if x.strip()]
    return _DEFAULT_LANGUAGES


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class TranslateRequest(BaseModel):
    languages: Optional[List[str]] = None
    # Optionally override the English script; if absent, task subject is used.
    script_en: Optional[str] = None
    # Optionally pass a voice name; falls back to localize.DEFAULT_VOICE
    voice_name: Optional[str] = None
    # Style prompt forwarded to make_multilang
    style_prompt: Optional[str] = None
    # Aspect: "portrait" or "landscape"
    aspect: Optional[str] = "portrait"


class TranslateStartResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: Dict[str, Any]


class TranslateStatusResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: Dict[str, Any]


# ---------------------------------------------------------------------------
# Background worker
# ---------------------------------------------------------------------------

def _run_translate_job(
    job_id: str,
    task_id: str,
    script_en: str,
    languages: List[str],
    voice_name: str,
    style_prompt: str,
    aspect: str,
) -> None:
    """Background worker: calls make_multilang and updates batch state."""
    from app.services.localize import LANGUAGES as KNOWN_LANGUAGES, make_multilang

    # Resolve language codes -> human names expected by make_multilang
    # make_multilang accepts a dict {code: name} for the languages param
    lang_dict = {}
    for code in languages:
        if code in KNOWN_LANGUAGES:
            lang_dict[code] = KNOWN_LANGUAGES[code]
        else:
            # Unknown code: pass code as both key and value; make_multilang
            # will call translate_narration(script_en, code) which works fine.
            lang_dict[code] = code

    total = len(lang_dict)
    done = 0

    def on_log(msg: str) -> None:
        nonlocal done
        state.append_task_log(job_id, msg)
        # Rough progress: count "-> final_*.mp4" completions
        if "-> " in msg and ".mp4" in msg:
            done += 1
            pct = min(99, int(done / max(total, 1) * 100))
            state.update_batch(job_id, progress=pct)

    try:
        state.update_batch(job_id, status="running", progress=0)
        results = make_multilang(
            task_id=task_id,
            subject="",           # subject not required for localize-only run
            script_en=script_en,
            languages=lang_dict,
            voice_name=voice_name,
            style_prompt=style_prompt or "cinematic",
            aspect=aspect or "portrait",
            on_log=on_log,
        )
        state.update_batch(
            job_id,
            status="completed",
            progress=100,
            results=results,
            error=None,
        )
        logger.success(f"translate job {job_id} completed: {list(results.keys())}")
    except Exception as exc:
        logger.error(f"translate job {job_id} failed: {exc}")
        state.update_batch(
            job_id,
            status="failed",
            progress=0,
            results={},
            error=str(exc),
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post(
    "/tasks/{task_id}/translate",
    response_model=TranslateStartResponse,
    summary="Translate task output to multiple languages",
)
def start_translate(
    request: Request,
    task_id: str = Path(..., description="Source task id"),
    body: TranslateRequest = ...,
):
    """Start a background translation job for an existing task.

    ``languages`` defaults to ``translate_languages`` in config (or
    ``["en","ru","es"]``).  Returns ``{job_id}`` immediately.
    """
    request_id = base.get_task_id(request)

    # Validate source task exists
    task = state.get_task(task_id)
    if task is None:
        raise HttpException(
            task_id=request_id,
            status_code=404,
            message=f"{request_id}: task '{task_id}' not found",
        )

    languages = body.languages if body.languages else _get_default_languages()
    if not languages:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=f"{request_id}: no languages specified",
        )

    # Resolve English script: body.script_en > task param > task video_subject
    script_en = (body.script_en or "").strip()
    if not script_en:
        # Try to pull the script from the stored task params
        script_en = (
            task.get("video_script")
            or task.get("params", {}).get("video_script", "")
            if isinstance(task, dict)
            else ""
        )
    if not script_en:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=(
                f"{request_id}: no script_en provided and task has no stored video_script. "
                "Pass 'script_en' in the request body."
            ),
        )

    from app.services.localize import DEFAULT_VOICE

    voice_name = (body.voice_name or "").strip() or DEFAULT_VOICE
    style_prompt = (body.style_prompt or "").strip()
    aspect = (body.aspect or "portrait").strip()

    job_id = f"translate-{uuid.uuid4().hex[:12]}"
    state.set_batch(
        job_id,
        {
            "job_id": job_id,
            "task_id": task_id,
            "status": "pending",
            "progress": 0,
            "languages": languages,
            "results": {},
            "error": None,
        },
    )

    t = threading.Thread(
        target=_run_translate_job,
        args=(job_id, task_id, script_en, languages, voice_name, style_prompt, aspect),
        daemon=True,
    )
    t.start()
    logger.info(f"started translate job {job_id} for task {task_id}, langs={languages}")

    return utils.get_response(200, {"job_id": job_id})


@router.get(
    "/translate/{job_id}",
    response_model=TranslateStatusResponse,
    summary="Get translate job status",
)
def get_translate_status(
    request: Request,
    job_id: str = Path(..., description="Translate job id returned by POST translate"),
):
    """Return the current status of a translate job."""
    request_id = base.get_task_id(request)
    job = state.get_batch(job_id)
    if job is None:
        raise HttpException(
            task_id=request_id,
            status_code=404,
            message=f"{request_id}: translate job '{job_id}' not found",
        )
    return utils.get_response(200, job)
