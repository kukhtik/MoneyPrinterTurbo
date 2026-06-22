"""Batch video generation endpoints

POST /api/v1/batch              — start a batch run; returns {batch_id} immediately
GET  /api/v1/batch/{batch_id}   — poll state / progress / results

The heavy work (LLM topic generation + video generation + YouTube scheduling) is
run in a background daemon thread so the POST handler returns without blocking.
State is persisted in sm.state (MemoryState or RedisState) via the M1a batch
accessors: set_batch / update_batch / get_batch.
"""

import datetime
import threading
import uuid

from fastapi import Depends, HTTPException
from loguru import logger

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import BatchRequest, BatchStartResponse, BatchStatusResponse

router = new_router(dependencies=[Depends(base.verify_token)])

# Batch lifecycle states
_STATE_PENDING = "pending"
_STATE_RUNNING = "running"
_STATE_DONE = "done"
_STATE_ERROR = "error"


def _run_batch(
    batch_id: str,
    subjects: list,
    params: dict,
) -> None:
    """Background worker — runs in its own daemon thread.

    subjects is either a list of explicit topic strings (when the caller
    supplied them directly) or a niche string + count to generate topics from
    via llm.generate_video_topics.

    params dict may contain:
        niche           — str, niche used for topic generation (mutually
                          exclusive with explicit subjects list)
        count           — int, number of topics to generate (default 10)
        start_utc       — ISO-8601 UTC datetime string (default: now)
        interval_hours  — int (default 24)
        voice_name      — str (default "gemini:Charon-Male")
        upload          — bool (default True)
        style           — str style_prompt (default "")
    """
    from app.services import batch as batch_svc
    from app.services import llm
    from app.services import state as sm

    try:
        sm.state.update_batch(batch_id, state=_STATE_RUNNING)

        # --- Step 1: resolve topics ---
        niche = params.get("niche", "")
        count = int(params.get("count", len(subjects) or 10))
        language = params.get("language", "English")

        if subjects:
            topics = list(subjects)
        elif niche:
            logger.info(f"[batch:{batch_id}] generating {count} topics for niche '{niche}'")
            sm.state.update_batch(batch_id, progress=5)
            topics = llm.generate_video_topics(niche=niche, count=count, language=language)
        else:
            raise ValueError("BatchRequest must supply at least one subject or a niche.")

        if not topics:
            raise ValueError("No topics were resolved — check niche / subjects.")

        sm.state.update_batch(batch_id, progress=10, results=[])

        # --- Step 2: parse scheduling params ---
        start_utc_str = params.get("start_utc") or ""
        if start_utc_str:
            try:
                start_utc = datetime.datetime.fromisoformat(start_utc_str.replace("Z", "+00:00"))
                # Strip tz info — generate_and_schedule works with naive UTC datetimes
                start_utc = start_utc.replace(tzinfo=None)
            except ValueError:
                start_utc = datetime.datetime.utcnow()
        else:
            start_utc = datetime.datetime.utcnow()

        interval_hours = int(params.get("interval_hours", 24))
        voice_name = params.get("voice_name", "gemini:Charon-Male")
        upload = bool(params.get("upload", True))
        style_prompt = params.get("style", "")
        privacy = params.get("privacy", "private")
        video_aspect = params.get("video_aspect", "portrait")

        total = len(topics)

        def _on_log(msg: str):
            logger.info(f"[batch:{batch_id}] {msg}")

        # --- Step 3: generate & schedule ---
        logger.info(f"[batch:{batch_id}] starting generate_and_schedule for {total} topics")
        results = batch_svc.generate_and_schedule(
            topics=topics,
            start_utc=start_utc,
            interval_hours=interval_hours,
            voice_name=voice_name,
            style_prompt=style_prompt,
            video_aspect=video_aspect,
            privacy=privacy,
            upload=upload,
            on_log=_on_log,
        )

        sm.state.update_batch(
            batch_id,
            state=_STATE_DONE,
            progress=100,
            results=results,
        )
        logger.success(f"[batch:{batch_id}] completed — {len(results)} items")

    except Exception as exc:
        logger.error(f"[batch:{batch_id}] failed: {exc}")
        try:
            from app.services import state as sm  # re-import in case of early failure
            sm.state.update_batch(batch_id, state=_STATE_ERROR, error=str(exc))
        except Exception:
            pass  # nothing more we can do


@router.post("/batch", response_model=BatchStartResponse)
async def start_batch(body: BatchRequest):
    """Start a batch video generation run.

    Returns {batch_id} immediately.  Poll GET /api/v1/batch/{batch_id} for
    state, progress (0-100), results, and error.

    Either ``subjects`` (non-empty list of topic strings) or ``params.niche``
    must be provided; if neither is present the model validator raises a 422.
    """
    from app.services import state as sm

    batch_id = uuid.uuid4().hex

    sm.state.set_batch(
        batch_id,
        {
            "batch_id": batch_id,
            "state": _STATE_PENDING,
            "progress": 0,
            "results": [],
            "error": None,
        },
    )

    # Build the params dict to hand off to the thread
    # body.params may contain scheduling/voice overrides
    params = dict(body.params or {})

    # Background thread — daemon so it doesn't block server shutdown
    t = threading.Thread(
        target=_run_batch,
        args=(batch_id, list(body.subjects or []), params),
        daemon=True,
        name=f"batch-{batch_id[:8]}",
    )
    t.start()

    return BatchStartResponse(
        status=200,
        message="success",
        data={"batch_id": batch_id},
    )


@router.get("/batch/{batch_id}", response_model=BatchStatusResponse)
async def get_batch_status(batch_id: str):
    """Return the current state of a batch run.

    Returns state (pending/running/done/error), progress (0-100),
    results list, and error string (None if no error).
    """
    from app.services import state as sm

    data = sm.state.get_batch(batch_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found.")

    return BatchStatusResponse(
        status=200,
        message="success",
        data=data,
    )
