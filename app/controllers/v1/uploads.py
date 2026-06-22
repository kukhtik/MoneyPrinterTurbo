"""General-purpose file upload endpoint.

POST /api/v1/uploads  — upload audio, video, or image files to storage/temp/
                        and get back a server-side path usable in subsequent
                        task creation requests (e.g. custom_audio_file).
"""
import os
import uuid

from fastapi import Depends, Request, UploadFile
from fastapi.params import File

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.exception import HttpException
from app.models.schema import UploadResponse
from app.utils import file_security, utils

router = new_router(dependencies=[Depends(base.verify_token)])

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Extension allowlist: audio + video + image
_ALLOWED_AUDIO_EXTS = {"mp3", "wav", "aac", "ogg", "flac", "m4a"}
_ALLOWED_VIDEO_EXTS = {"mp4", "mov", "avi", "flv", "mkv", "webm"}
_ALLOWED_IMAGE_EXTS = {"jpg", "jpeg", "png", "gif", "webp", "bmp"}
_ALLOWED_EXTS = _ALLOWED_AUDIO_EXTS | _ALLOWED_VIDEO_EXTS | _ALLOWED_IMAGE_EXTS

# 200 MB hard limit
_MAX_FILE_SIZE_BYTES = 200 * 1024 * 1024


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _temp_dir(create: bool = True) -> str:
    return utils.storage_dir("temp", create=create)


def _sanitize_upload_filename(filename: str, request_id: str) -> str:
    """Strip directory separators and traversal fragments from *filename*,
    keeping only the pure basename.  Raises 400 on an invalid result."""
    normalized = (filename or "").replace("\\", "/").split("/")[-1].strip()
    if not normalized or normalized in {".", ".."}:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=f"{request_id}: invalid filename",
        )
    return normalized


def _check_extension(filename: str, request_id: str) -> str:
    """Return the lowercase extension (without dot) or raise 400."""
    ext = os.path.splitext(filename)[1].lstrip(".").lower()
    if ext not in _ALLOWED_EXTS:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=(
                f"{request_id}: file extension '.{ext}' is not allowed. "
                f"Allowed: {', '.join(sorted(_ALLOWED_EXTS))}"
            ),
        )
    return ext


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------


@router.post(
    "/uploads",
    response_model=UploadResponse,
    summary="Upload an audio/video/image file to storage/temp/",
)
def upload_file(request: Request, file: UploadFile = File(...)):
    """Accept a multipart file upload, enforce extension + size limits, save
    to ``storage/temp/``, and return a ``file_path`` (relative to the project
    root) that callers can pass as ``custom_audio_file`` or a material
    reference in subsequent task-creation requests.

    Constraints:
    - Extensions: audio (mp3, wav, aac, ogg, flac, m4a), video (mp4, mov,
      avi, flv, mkv, webm), image (jpg, jpeg, png, gif, webp, bmp).
    - Max size: 200 MB.
    """
    request_id = base.get_task_id(request)

    # 1. Sanitize filename and check extension.
    safe_name = _sanitize_upload_filename(file.filename or "", request_id)
    ext = _check_extension(safe_name, request_id)

    # 2. Build a unique destination filename to avoid collisions.
    unique_id = uuid.uuid4().hex
    dest_filename = f"{unique_id}_{safe_name}"

    # 3. Resolve destination path safely inside storage/temp/.
    temp_dir = _temp_dir(create=True)
    dest_path = os.path.join(temp_dir, dest_filename)

    # Verify the resolved path is still within temp_dir (belt-and-suspenders).
    try:
        file_security.resolve_path_within_directory(
            temp_dir, dest_filename, require_file=False
        )
    except ValueError as exc:
        raise HttpException(
            task_id=request_id,
            status_code=403,
            message=f"{request_id}: invalid upload path",
        ) from exc

    # 4. Optimistic size check: if Content-Length is present, reject immediately
    #    without writing a single byte (avoids partial-file cleanup altogether).
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            cl = int(content_length)
            if cl > _MAX_FILE_SIZE_BYTES:
                raise HttpException(
                    task_id=request_id,
                    status_code=413,
                    message=(
                        f"{request_id}: file exceeds the maximum allowed size of "
                        f"{_MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB"
                    ),
                )
        except ValueError:
            pass  # malformed header — fall through to streaming check

    # 5. Stream file to disk while enforcing max size.
    file.file.seek(0)
    written = 0
    size_exceeded = False
    try:
        out_fh = open(dest_path, "wb")
        try:
            while True:
                chunk = file.file.read(65536)
                if not chunk:
                    break
                written += len(chunk)
                if written > _MAX_FILE_SIZE_BYTES:
                    size_exceeded = True
                    break
                out_fh.write(chunk)
        finally:
            out_fh.close()
    except HttpException:
        raise
    except OSError as exc:
        raise HttpException(
            task_id=request_id,
            status_code=500,
            message=f"{request_id}: failed to save uploaded file: {exc}",
        ) from exc

    if size_exceeded:
        try:
            os.remove(dest_path)
        except OSError:
            pass  # removal failure is non-fatal — still return 413
        raise HttpException(
            task_id=request_id,
            status_code=413,
            message=(
                f"{request_id}: file exceeds the maximum allowed size of "
                f"{_MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB"
            ),
        )

    # 5. Return a relative path (relative to project root) so the client can
    #    pass it directly as custom_audio_file without knowing the server's
    #    absolute path layout.
    root = utils.root_dir()
    relative_path = os.path.relpath(dest_path, root).replace("\\", "/")

    return utils.get_response(200, {"file_path": relative_path})
