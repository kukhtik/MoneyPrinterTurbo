"""TTS preview endpoint — POST /api/v1/voices/preview

Synthesises a short audio sample for a given voice and returns it as a
streaming audio response (audio/mpeg).  voice.tts() is blocking, so it is
dispatched to a thread-pool executor so it does not block the event loop.
"""

import os
import tempfile
from typing import Optional

from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from loguru import logger

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import TtsPreviewRequest

router = new_router(dependencies=[Depends(base.verify_token)])

_DEFAULT_PREVIEW_TEXT = (
    "Hello! This is a preview of the selected voice. "
    "Your videos will sound like this."
)


@router.post("/voices/preview")
async def voices_preview(body: TtsPreviewRequest):
    """Synthesise a short audio clip for the requested voice and stream it back.

    Uses run_in_threadpool (FastAPI wrapper around asyncio.get_event_loop()
    .run_in_executor) so the blocking voice.tts() call does NOT stall the
    event loop.
    """
    from app.services import voice  # lazy import to avoid heavy init at module load

    text = (body.text or _DEFAULT_PREVIEW_TEXT).strip() or _DEFAULT_PREVIEW_TEXT

    # Write to a temp file so voice.tts has a concrete output path.
    suffix = ".mp3"
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp.close()
    voice_file = tmp.name

    parsed_voice_name = voice.parse_voice_name(body.voice_name)

    def _synthesise() -> Optional[object]:
        return voice.tts(
            text=text,
            voice_name=parsed_voice_name,
            voice_rate=body.voice_rate if body.voice_rate is not None else 1.0,
            voice_file=voice_file,
            voice_volume=body.voice_volume if body.voice_volume is not None else 1.0,
        )

    try:
        sub_maker = await run_in_threadpool(_synthesise)
    except Exception as exc:
        logger.error(f"[tts_preview] synthesis raised: {exc}")
        # Clean up on error
        try:
            os.unlink(voice_file)
        except OSError:
            pass
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=f"TTS synthesis failed: {exc}")

    if sub_maker is None or not os.path.exists(voice_file) or os.path.getsize(voice_file) == 0:
        try:
            os.unlink(voice_file)
        except OSError:
            pass
        from fastapi import HTTPException
        raise HTTPException(
            status_code=500,
            detail=(
                f"TTS synthesis produced no audio for voice '{body.voice_name}'. "
                "Check that the voice provider credentials are configured correctly."
            ),
        )

    # Determine MIME type from extension.
    ext = os.path.splitext(voice_file)[1].lower()
    media_type_map = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".ogg": "audio/ogg",
        ".aac": "audio/aac",
    }
    media_type = media_type_map.get(ext, "audio/mpeg")

    def _iter_file():
        try:
            with open(voice_file, "rb") as f:
                while True:
                    chunk = f.read(64 * 1024)
                    if not chunk:
                        break
                    yield chunk
        finally:
            try:
                os.unlink(voice_file)
            except OSError:
                pass

    return StreamingResponse(
        _iter_file(),
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="preview{ext}"',
        },
    )
