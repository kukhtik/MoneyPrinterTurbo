"""
HTTP API client for MoneyPrinterTurbo REST API.

Sends every request with the X-Api-Key header.
Base URL defaults to http://<listen_host>:<listen_port> from config.
Token is NEVER logged.
"""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx


def _make_base_url() -> str:
    """Construct base URL from config without importing at module level
    (allows the module to be imported even if config has not loaded yet)."""
    try:
        from app.config import config as cfg
        host = cfg.listen_host or "127.0.0.1"
        port = cfg.listen_port or 8080
        return f"http://{host}:{port}"
    except Exception:
        return "http://127.0.0.1:8080"


def _get_api_key() -> str:
    try:
        from app.config import config as cfg
        return cfg.app.get("api_key", "")
    except Exception:
        return ""


class APIError(Exception):
    """Raised when the API returns a non-2xx status or an error envelope."""
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"API error {status_code}: {message}")


class MPTClient:
    """Async HTTPX client wrapping the MoneyPrinterTurbo REST API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: float = 30.0,
    ) -> None:
        self._base_url = base_url or _make_base_url()
        self._api_key = api_key or _get_api_key()
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self._api_key, "Content-Type": "application/json"}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            headers=self._headers(),
            timeout=self._timeout,
        )

    async def _get(self, path: str, params: Optional[dict] = None) -> Any:
        async with self._client() as client:
            resp = await client.get(path, params=params)
        return self._unwrap(resp)

    async def _post(self, path: str, body: Optional[dict] = None) -> Any:
        async with self._client() as client:
            resp = await client.post(path, json=body or {})
        return self._unwrap(resp)

    async def _put(self, path: str, body: Optional[dict] = None) -> Any:
        async with self._client() as client:
            resp = await client.put(path, json=body or {})
        return self._unwrap(resp)

    async def _delete(self, path: str) -> Any:
        async with self._client() as client:
            resp = await client.delete(path)
        return self._unwrap(resp)

    def _unwrap(self, resp: httpx.Response) -> Any:
        if resp.status_code == 401:
            raise APIError(401, "Unauthorised — check api_key in config.toml")
        if resp.status_code == 500:
            try:
                data = resp.json()
                raise APIError(500, data.get("message", "Internal server error"))
            except (ValueError, KeyError):
                raise APIError(500, resp.text or "Internal server error")
        resp.raise_for_status()
        try:
            envelope = resp.json()
        except ValueError:
            return resp.content  # binary (e.g. audio/video preview)
        if isinstance(envelope, dict) and "data" in envelope:
            return envelope["data"]
        return envelope

    # ------------------------------------------------------------------ #
    # Videos / Tasks
    # ------------------------------------------------------------------ #

    async def create_video(self, params: dict) -> str:
        """POST /api/v1/videos → task_id str"""
        data = await self._post("/api/v1/videos", params)
        return data["task_id"]

    async def get_task(self, task_id: str) -> dict:
        """GET /api/v1/tasks/{task_id} → task dict"""
        return await self._get(f"/api/v1/tasks/{task_id}")

    async def list_tasks(self, page: int = 1, page_size: int = 10) -> dict:
        """GET /api/v1/tasks → { tasks, total, page, page_size }"""
        return await self._get("/api/v1/tasks", params={"page": page, "page_size": page_size})

    async def delete_task(self, task_id: str) -> dict:
        """DELETE /api/v1/tasks/{task_id}"""
        return await self._delete(f"/api/v1/tasks/{task_id}")

    # ------------------------------------------------------------------ #
    # Scripts / Terms / Social metadata (LLM)
    # ------------------------------------------------------------------ #

    async def generate_script(self, subject: str, language: str = "", paragraph_number: int = 1) -> str:
        """POST /api/v1/scripts → video_script str"""
        data = await self._post("/api/v1/scripts", {
            "video_subject": subject,
            "video_language": language,
            "paragraph_number": paragraph_number,
        })
        return data.get("video_script", "")

    async def generate_terms(self, subject: str, script: str = "", amount: int = 5) -> list[str]:
        """POST /api/v1/terms → video_terms list"""
        data = await self._post("/api/v1/terms", {
            "video_subject": subject,
            "video_script": script,
            "amount": amount,
        })
        return data.get("video_terms", [])

    async def generate_social_metadata(
        self, subject: str, script: str = "", language: str = "auto", platform: str = "tiktok"
    ) -> dict:
        """POST /api/v1/social-metadata → { title, caption, hashtags }"""
        return await self._post("/api/v1/social-metadata", {
            "video_subject": subject,
            "video_script": script,
            "language": language,
            "platform": platform,
        })

    # ------------------------------------------------------------------ #
    # Topics
    # ------------------------------------------------------------------ #

    async def generate_topics(self, niche: str, count: int = 10, language: str = "English") -> list[str]:
        """POST /api/v1/topics → topics list"""
        data = await self._post("/api/v1/topics", {
            "niche": niche,
            "count": count,
            "language": language,
        })
        return data.get("topics", [])

    # ------------------------------------------------------------------ #
    # Advisor
    # ------------------------------------------------------------------ #

    async def ask_advisor(self, context: dict, question: Optional[str] = None) -> dict:
        """POST /api/v1/advisor → { suggestions, warnings }"""
        body: dict[str, Any] = {"context": context}
        if question:
            body["question"] = question
        return await self._post("/api/v1/advisor", body)

    # ------------------------------------------------------------------ #
    # Translate
    # ------------------------------------------------------------------ #

    async def start_translate(
        self,
        task_id: str,
        languages: Optional[list[str]] = None,
        voice_name: Optional[str] = None,
        aspect: str = "portrait",
    ) -> str:
        """POST /api/v1/tasks/{task_id}/translate → job_id str"""
        body: dict[str, Any] = {"aspect": aspect}
        if languages:
            body["languages"] = languages
        if voice_name:
            body["voice_name"] = voice_name
        data = await self._post(f"/api/v1/tasks/{task_id}/translate", body)
        return data.get("job_id", "")

    async def get_translate_status(self, job_id: str) -> dict:
        """GET /api/v1/translate/{job_id} → { job_id, task_id, status, progress, languages, results, error }"""
        return await self._get(f"/api/v1/translate/{job_id}")

    # ------------------------------------------------------------------ #
    # Genres
    # ------------------------------------------------------------------ #

    async def list_genres(self) -> list[dict]:
        """GET /api/v1/genres → list of genre dicts"""
        data = await self._get("/api/v1/genres")
        if isinstance(data, list):
            return data
        return []

    async def create_genre(self, id: str, name: str, aspect: str = "portrait", style_prompt: str = "") -> dict:
        """POST /api/v1/genres"""
        return await self._post("/api/v1/genres", {
            "id": id,
            "name": name,
            "aspect": aspect,
            "style_prompt": style_prompt,
        })

    async def delete_genre(self, genre_id: str) -> None:
        """DELETE /api/v1/genres/{genre_id}"""
        await self._delete(f"/api/v1/genres/{genre_id}")

    # ------------------------------------------------------------------ #
    # Config
    # ------------------------------------------------------------------ #

    async def get_config(self) -> dict:
        """GET /api/v1/config → masked config dict"""
        return await self._get("/api/v1/config")

    async def update_config(self, updates: dict) -> dict:
        """PUT /api/v1/config → updated masked config dict"""
        return await self._put("/api/v1/config", {"updates": updates})

    # ------------------------------------------------------------------ #
    # Voices / Fonts
    # ------------------------------------------------------------------ #

    async def list_voices(self, tts_server: Optional[str] = None) -> list[dict]:
        """GET /api/v1/voices → list of VoiceItem dicts"""
        params = {}
        if tts_server:
            params["tts_server"] = tts_server
        data = await self._get("/api/v1/voices", params=params or None)
        return data.get("voices", [])

    async def list_fonts(self) -> list[str]:
        """GET /api/v1/fonts → list of font filename strings"""
        data = await self._get("/api/v1/fonts")
        return data.get("fonts", [])

    # ------------------------------------------------------------------ #
    # YouTube
    # ------------------------------------------------------------------ #

    async def youtube_status(self) -> dict:
        """GET /api/v1/youtube/status → { configured, authorized }"""
        return await self._get("/api/v1/youtube/status")

    async def youtube_upload(
        self,
        task_id: str,
        title: str,
        description: str = "",
        tags: Optional[list[str]] = None,
        privacy_status: str = "private",
    ) -> dict:
        """POST /api/v1/youtube/upload → { youtube_url, video_id }"""
        return await self._post("/api/v1/youtube/upload", {
            "task_id": task_id,
            "title": title,
            "description": description,
            "tags": tags or [],
            "privacy_status": privacy_status,
        })

    # ------------------------------------------------------------------ #
    # Batch
    # ------------------------------------------------------------------ #

    async def start_batch(self, subjects: Optional[list[str]] = None, params: Optional[dict] = None) -> str:
        """POST /api/v1/batch → batch_id str"""
        body: dict[str, Any] = {}
        if subjects:
            body["subjects"] = subjects
        if params:
            body["params"] = params
        data = await self._post("/api/v1/batch", body)
        return data.get("batch_id", "")

    async def get_batch_status(self, batch_id: str) -> dict:
        """GET /api/v1/batch/{batch_id} → { batch_id, state, progress, results, error }"""
        return await self._get(f"/api/v1/batch/{batch_id}")

    # ------------------------------------------------------------------ #
    # Download helper (returns raw bytes)
    # ------------------------------------------------------------------ #

    async def download_file(self, file_path: str) -> bytes:
        """GET /api/v1/download/{file_path} → raw bytes"""
        async with self._client() as client:
            resp = await client.get(f"/api/v1/download/{file_path}", timeout=120.0)
            resp.raise_for_status()
            return resp.content

    # ------------------------------------------------------------------ #
    # System
    # ------------------------------------------------------------------ #

    async def shutdown(self) -> dict:
        """POST /api/v1/shutdown → {ok: True}"""
        return await self._post("/api/v1/shutdown")
