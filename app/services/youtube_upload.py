"""
YouTube upload service (YouTube Data API v3, OAuth2 installed-app flow).

One-time authorization (creates the token file) - run from the project root:
    PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth
It prints a URL; open it in your browser, approve, done. After that the WebUI
"Upload to YouTube" button uses the cached token (auto-refreshed) with no prompt.

Config keys ([app] section in config.toml):
    youtube_client_secret_file : path to the OAuth client_secret JSON (Desktop app)
    youtube_token_file         : where the cached OAuth token is stored
    youtube_privacy_status     : default privacy (private | unlisted | public)
    youtube_category_id        : numeric YouTube category id (default 22)
    youtube_tags               : default tags, comma-separated

Note on proxy: the Gemini tunnel does NOT apply here. The Google API client uses
httplib2 (which ignores env proxies by default), so uploads go out directly -
correct, because the YouTube Data API is not geo-restricted.
"""

import os
import sys

from loguru import logger

from app.config import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _client_secret_file() -> str:
    return config.app.get("youtube_client_secret_file", "") or os.path.join(
        os.getcwd(), "youtube_client_secret.json"
    )


def _token_file() -> str:
    return config.app.get("youtube_token_file", "") or os.path.join(
        os.getcwd(), "storage", "youtube_token.json"
    )


def is_configured() -> bool:
    """True if the OAuth client secret file is present."""
    return os.path.exists(_client_secret_file())


def is_authorized() -> bool:
    """True if a cached token exists (button can upload without a prompt)."""
    return os.path.exists(_token_file())


def _save_token(creds) -> None:
    tok = _token_file()
    os.makedirs(os.path.dirname(tok) or ".", exist_ok=True)
    with open(tok, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    logger.success(f"youtube token saved: {tok}")


def _load_credentials(interactive: bool):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = None
    tok = _token_file()
    if os.path.exists(tok):
        creds = Credentials.from_authorized_user_file(tok, SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_token(creds)
        return creds
    if not interactive:
        raise RuntimeError(
            "YouTube is not authorized yet. Run once from the project root: "
            "PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth"
        )
    from google_auth_oauthlib.flow import InstalledAppFlow

    cs = _client_secret_file()
    if not os.path.exists(cs):
        raise RuntimeError(
            f"OAuth client secret file not found: {cs}. Create a Desktop OAuth "
            f"client in Google Cloud Console, download the JSON, and point "
            f"youtube_client_secret_file at it."
        )
    flow = InstalledAppFlow.from_client_secrets_file(cs, SCOPES)
    creds = flow.run_local_server(port=0, open_browser=False)
    _save_token(creds)
    return creds


def authorize():
    """One-time interactive OAuth; prints a URL to open in your browser."""
    _load_credentials(interactive=True)
    logger.success("YouTube authorized successfully. You can now use the button.")


def upload_video(file_path, title, description="", tags=None, privacy=None, category_id=None, publish_at=None):
    """
    Upload a local video to YouTube. Returns {"id", "url", "privacy"}.
    Requires a prior one-time `authorize()` (cached token).
    """
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    if not os.path.exists(file_path):
        raise FileNotFoundError(file_path)

    creds = _load_credentials(interactive=False)
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    if tags is None:
        raw = config.app.get("youtube_tags", "")
        if isinstance(raw, str):
            tags = [t.strip() for t in raw.split(",") if t.strip()]
        else:
            tags = list(raw or [])
    privacy = privacy or config.app.get("youtube_privacy_status", "private")
    category_id = str(category_id or config.app.get("youtube_category_id", "22"))

    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if publish_at:
        # YouTube native scheduling: requires private + an RFC3339 UTC timestamp.
        # YouTube auto-publishes (makes public) at that time.
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    body = {
        "snippet": {
            "title": (title or "Untitled")[:100],
            "description": (description or "")[:4900],
            "tags": tags,
            "categoryId": category_id,
        },
        "status": status,
    }
    media = MediaFileUpload(file_path, chunksize=-1, resumable=True, mimetype="video/*")
    logger.info(f"[youtube] uploading {os.path.basename(file_path)} as '{privacy}'...")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    vid = response.get("id", "")
    url = f"https://youtu.be/{vid}" if vid else ""
    logger.success(f"[youtube] uploaded: {url}")
    return {"id": vid, "url": url, "privacy": status["privacyStatus"], "publish_at": publish_at}


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "auth":
        authorize()
    else:
        print("usage: PYTHONPATH=. .venv/bin/python -m app.services.youtube_upload auth")
