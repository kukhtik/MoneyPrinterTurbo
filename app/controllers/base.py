import hashlib
import hmac
import secrets
import time
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import Request

from app.config import config
from app.models.exception import HttpException

# Only these prefixes may be accessed with a signed media URL instead of a header.
_MEDIA_PATH_PREFIXES = ("/tasks/", "/api/v1/stream/", "/api/v1/download/")
_MEDIA_TOKEN_TTL_SECONDS = 3600


def get_task_id(request: Request):
    task_id = request.headers.get("x-task-id")
    if not task_id:
        task_id = uuid4()
    return str(task_id)


def get_api_key(request: Request):
    api_key = request.headers.get("x-api-key")
    return api_key


def _media_signature(path: str, expires: int) -> str:
    """HMAC signature binding a media path to an expiry timestamp."""
    secret = str(config.app.get("api_key", "")).encode("utf-8")
    message = f"{path}\n{expires}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def create_media_token(path: str, ttl: int = _MEDIA_TOKEN_TTL_SECONDS) -> dict:
    """Return a short-lived signature for a media path.

    The caller is already authenticated; the resulting URL can be used by
    <video>/<a> tags, which cannot send an X-Api-Key header.
    """
    expires = int(time.time()) + int(ttl)
    return {"expires": expires, "signature": _media_signature(path, expires)}


def _has_valid_media_signature(request: Request) -> bool:
    path = urlparse(str(request.url)).path
    if not path.startswith(_MEDIA_PATH_PREFIXES):
        return False
    query = getattr(request, "query_params", None)
    if query is None:
        return False
    expires = query.get("expires")
    signature = query.get("signature")
    if not isinstance(expires, str) or not isinstance(signature, str):
        return False
    try:
        expires_at = int(expires)
    except (TypeError, ValueError):
        return False
    if expires_at < int(time.time()):
        return False
    return secrets.compare_digest(signature, _media_signature(path, expires_at))


def verify_token(request: Request):
    expected = config.app.get("api_key", "")
    if not expected:
        raise HttpException(
            task_id=get_task_id(request),
            status_code=500,
            message="api_key is not configured",
        )
    token = get_api_key(request) or ""
    if secrets.compare_digest(
        token.encode("utf-8"), str(expected).encode("utf-8")
    ):
        return
    # <video> and <a download> cannot set headers; allow a signed media URL
    # for the three media prefixes only.
    if _has_valid_media_signature(request):
        return
    request_id = get_task_id(request)
    request_url = request.url
    user_agent = request.headers.get("user-agent")
    raise HttpException(
        task_id=request_id,
        status_code=401,
        message=f"invalid token: {request_url}, {user_agent}",
    )
