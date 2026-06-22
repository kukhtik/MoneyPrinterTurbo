"""Ollama Cloud model-list endpoint.

GET /api/v1/ollama/models
  Returns: {models: [{id, name, ...}], source: "api" | "fallback"}

Fetches the model catalogue from the Ollama Cloud OpenAI-compatible API.
If the key is missing or the endpoint is unreachable, returns a small static
fallback list so the UI never breaks.

NOTE: The exact Ollama Cloud public API path and authentication scheme were
not confirmed at implementation time.  The base URL and path used here
(``/api/tags``) are based on the local Ollama server convention and the
documented ``https://ollama.com/v1`` OpenAI-compatible base.  The operator
MUST verify the correct endpoint and update ``ollama_cloud_base_url`` in
config if the default is wrong.  The ``source`` field in the response
distinguishes live API data from the static fallback.
"""

import requests
from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from loguru import logger

from app.config import config
from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import OllamaModelsResponse

router = new_router(dependencies=[Depends(base.verify_token)])

# ---------------------------------------------------------------------------
# Static fallback — shown when cloud API is not reachable / not configured
# ---------------------------------------------------------------------------

_FALLBACK_MODELS = [
    {"id": "llama3.1:8b", "name": "Llama 3.1 8B"},
    {"id": "llama3.1:70b", "name": "Llama 3.1 70B"},
    {"id": "mistral:7b", "name": "Mistral 7B"},
    {"id": "gemma3:9b", "name": "Gemma 3 9B"},
    {"id": "qwen3:8b", "name": "Qwen 3 8B"},
]


def _fetch_ollama_cloud_models() -> dict:
    """
    Attempt to fetch the model list from the Ollama Cloud API.

    Returns a dict with keys ``models`` (list) and ``source`` (str).

    The local Ollama server exposes models at ``GET /api/tags``; the Ollama
    Cloud OpenAI-compatible base is assumed to follow the same convention
    (path relative to the configured base url).  Operators can override the
    base url via ``ollama_cloud_base_url`` in config.toml.
    """
    api_key = config.app.get("ollama_cloud_api_key", "").strip()
    base_url = config.app.get("ollama_cloud_base_url", "").strip()
    if not base_url:
        base_url = "https://ollama.com/v1"

    if not api_key:
        logger.info("ollama_cloud_api_key not set; returning static fallback model list")
        return {"models": _FALLBACK_MODELS, "source": "fallback"}

    # Derive the tags endpoint from the base URL.
    # If the base ends in "/v1", the tags API is typically at parent + "/api/tags".
    # This heuristic should be confirmed against the actual Ollama Cloud docs.
    if base_url.rstrip("/").endswith("/v1"):
        parent = base_url.rstrip("/")[: -len("/v1")]
        tags_url = f"{parent}/api/tags"
    else:
        tags_url = f"{base_url.rstrip('/')}/api/tags"

    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        resp = requests.get(tags_url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        raw_models = data.get("models") or []
        models = []
        for m in raw_models:
            if isinstance(m, dict):
                model_id = m.get("name") or m.get("id") or ""
                models.append({"id": model_id, "name": model_id})
            elif isinstance(m, str):
                models.append({"id": m, "name": m})
        if models:
            return {"models": models, "source": "api"}
        logger.warning("ollama cloud API returned empty model list; using fallback")
    except Exception as exc:
        logger.warning(f"ollama cloud model fetch failed: {exc}; using static fallback")

    return {"models": _FALLBACK_MODELS, "source": "fallback"}


@router.get("/ollama/models", response_model=OllamaModelsResponse, summary="List Ollama Cloud models")
async def list_ollama_models():
    """
    Return models available on Ollama Cloud.

    Requires ``ollama_cloud_api_key`` in config.  If the key is absent or the
    cloud endpoint is unreachable, a small static fallback list is returned and
    ``source`` is set to ``"fallback"`` so the caller can display a notice.

    The base URL defaults to ``https://ollama.com/v1`` and can be overridden
    via ``ollama_cloud_base_url`` in config.toml.

    **IMPORTANT**: The Ollama Cloud REST endpoint path and authentication
    scheme used here are inferred from the local-Ollama convention and must be
    verified by the operator against the actual Ollama Cloud documentation.
    """
    result = await run_in_threadpool(_fetch_ollama_cloud_models)
    return OllamaModelsResponse(data=result)
