"""YouTube endpoints

GET  /api/v1/youtube/status  — return {configured, authorized}
POST /api/v1/youtube/upload  — upload a generated video to YouTube

upload_video() is a blocking HTTP call (resumable upload), so it is dispatched
to a thread-pool executor via run_in_threadpool.
"""

import os

from fastapi import Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from loguru import logger

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import YoutubeStatusResponse, YoutubeUploadRequest, YoutubeUploadResponse

router = new_router(dependencies=[Depends(base.verify_token)])


@router.get("/youtube/status", response_model=YoutubeStatusResponse)
async def youtube_status():
    """Return whether the YouTube integration is configured (client secret present)
    and authorized (cached OAuth token present)."""
    from app.services import youtube_upload

    configured = youtube_upload.is_configured()
    authorized = youtube_upload.is_authorized()

    return YoutubeStatusResponse(
        status=200,
        message="success",
        data={"configured": configured, "authorized": authorized},
    )


@router.post("/youtube/upload", response_model=YoutubeUploadResponse)
async def youtube_upload_video(body: YoutubeUploadRequest):
    """Upload a previously generated video file to YouTube.

    The video file is identified by task_id — we look for the finished video on
    disk (task output directory).  Returns {youtube_url, video_id} on success.

    If YouTube is not configured or not authorized the endpoint returns 400 with
    instructions to run the one-time server-side auth; it does NOT attempt an
    interactive OAuth flow from within the request handler.
    """
    from app.services import youtube_upload
    from app.services import state as sm

    # --- pre-flight checks ---
    if not youtube_upload.is_configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "YouTube is not configured. Add a YouTube OAuth client secret "
                "file and set 'youtube_client_secret_file' in config.toml."
            ),
        )

    if not youtube_upload.is_authorized():
        raise HTTPException(
            status_code=409,
            detail=(
                "YouTube is not authorized yet. Run the one-time OAuth flow from "
                "the project root: "
                "PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth"
            ),
        )

    # Resolve the video file from the task state.
    task = sm.state.get_task(body.task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task '{body.task_id}' not found.")

    # The task result stores videos as a list under the 'videos' key.
    videos = (task or {}).get("videos") or []
    if not videos:
        raise HTTPException(
            status_code=422,
            detail=f"Task '{body.task_id}' has no completed video to upload.",
        )
    file_path = videos[0]

    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=422,
            detail=f"Video file not found on disk: {file_path}",
        )

    # Build privacy and tags from the request.
    privacy = body.privacy_status or "private"
    tags = body.tags or []

    def _upload():
        return youtube_upload.upload_video(
            file_path=file_path,
            title=body.title,
            description=body.description or "",
            tags=tags,
            privacy=privacy,
            publish_at=body.publish_at or None,
        )

    try:
        result = await run_in_threadpool(_upload)
    except RuntimeError as exc:
        # _load_credentials raises RuntimeError when not authorized.
        logger.error(f"[youtube_upload] credentials error: {exc}")
        raise HTTPException(status_code=409, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error(f"[youtube_upload] upload failed: {exc}")
        raise HTTPException(status_code=500, detail=f"YouTube upload failed: {exc}")

    video_id = result.get("id", "")
    youtube_url = result.get("url", "")

    return YoutubeUploadResponse(
        status=200,
        message="success",
        data={"youtube_url": youtube_url, "video_id": video_id},
    )
