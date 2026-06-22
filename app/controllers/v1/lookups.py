"""Lookup endpoints: fonts, LLM providers, voice lists.

GET /api/v1/fonts              — list available .ttf/.ttc files from resource/fonts/
GET /api/v1/llm/providers      — canonical list of supported LLM providers + metadata
GET /api/v1/voices             — voice list, filtered by ?tts_server=...
"""
import glob
import os
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import FontListResponse, LlmProvidersResponse, VoiceListResponse
from app.services import voice as voice_svc
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resource_dir() -> str:
    root = utils.root_dir()
    return os.path.join(root, "resource")


def _fonts_dir() -> str:
    return os.path.join(_resource_dir(), "fonts")


# Canonical LLM provider list, mirroring webui/Main.py `llm_provider_options`.
# `required_fields` lists the config keys a user must set for that provider.
_LLM_PROVIDERS = [
    {
        "id": "openai",
        "display_name": "OpenAI",
        "required_fields": ["openai_api_key"],
    },
    {
        "id": "aihubmix",
        "display_name": "AIHubMix",
        "required_fields": ["aihubmix_api_key"],
    },
    {
        "id": "moonshot",
        "display_name": "Moonshot",
        "required_fields": ["moonshot_api_key"],
    },
    {
        "id": "azure",
        "display_name": "Azure",
        "required_fields": ["azure_api_key", "azure_base_url"],
    },
    {
        "id": "qwen",
        "display_name": "Qwen",
        "required_fields": ["qwen_api_key"],
    },
    {
        "id": "deepseek",
        "display_name": "DeepSeek",
        "required_fields": ["deepseek_api_key"],
    },
    {
        "id": "modelscope",
        "display_name": "ModelScope",
        "required_fields": ["modelscope_api_key"],
    },
    {
        "id": "gemini",
        "display_name": "Gemini",
        "required_fields": ["gemini_api_key"],
    },
    {
        "id": "grok",
        "display_name": "Grok",
        "required_fields": ["grok_api_key"],
    },
    {
        "id": "ollama",
        "display_name": "Ollama",
        "required_fields": ["ollama_base_url"],
    },
    {
        "id": "g4f",
        "display_name": "G4f",
        "required_fields": [],
    },
    {
        "id": "oneapi",
        "display_name": "OneAPI",
        "required_fields": ["oneapi_api_key", "oneapi_base_url"],
    },
    {
        "id": "cloudflare",
        "display_name": "Cloudflare",
        "required_fields": ["cloudflare_api_key", "cloudflare_account_id"],
    },
    {
        "id": "ernie",
        "display_name": "ERNIE",
        "required_fields": ["ernie_api_key", "ernie_secret_key"],
    },
    {
        "id": "minimax",
        "display_name": "MiniMax",
        "required_fields": ["minimax_api_key"],
    },
    {
        "id": "mimo",
        "display_name": "MiMo",
        "required_fields": ["mimo_api_key"],
    },
    {
        "id": "pollinations",
        "display_name": "Pollinations",
        "required_fields": [],
    },
    {
        "id": "litellm",
        "display_name": "LiteLLM",
        "required_fields": ["litellm_base_url"],
    },
]


def _parse_voice_entry(raw: str, tts_server: str) -> dict:
    """Convert a raw voice string like 'en-AU-NatashaNeural-Female' into a
    structured VoiceItem dict."""
    # The last segment after the final '-' is always the gender label.
    parts = raw.rsplit("-", 1)
    if len(parts) == 2:
        voice_id, gender = parts
    else:
        voice_id, gender = raw, None

    # Build a readable display name: strip provider prefix for non-azure voices.
    display_name = voice_id
    for prefix in ("siliconflow:", "gemini:", "mimo:", "elevenlabs:"):
        if voice_id.startswith(prefix):
            display_name = voice_id[len(prefix):]
            break

    return {
        "name": raw,
        "display_name": display_name,
        "gender": gender,
        "tts_server": tts_server,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/fonts", response_model=FontListResponse, summary="List available fonts")
def list_fonts(request: Request):
    """Scan resource/fonts/ and return .ttf and .ttc filenames."""
    fonts_dir = _fonts_dir()
    found = []
    for pattern in ("*.ttf", "*.ttc"):
        found.extend(glob.glob(os.path.join(fonts_dir, pattern)))
    # Return only filenames, sorted for stability.
    filenames = sorted(os.path.basename(f) for f in found)
    return utils.get_response(200, {"fonts": filenames})


@router.get(
    "/llm/providers",
    response_model=LlmProvidersResponse,
    summary="List supported LLM providers",
)
def list_llm_providers(request: Request):
    """Return the canonical list of supported LLM providers with their
    required config field names."""
    return utils.get_response(200, {"providers": _LLM_PROVIDERS})


@router.get("/voices", response_model=VoiceListResponse, summary="List available voices")
def list_voices(
    request: Request,
    tts_server: Optional[str] = Query(
        None,
        description="Filter by TTS backend: azure, siliconflow, gemini, mimo. "
        "Omit to return all voices.",
    ),
):
    """Return the voice list.

    IMPORTANT — network-blocking behaviour:
      - azure: loads from a local JSON file (resource/data/azure_voices.json). Fast.
      - siliconflow: returns a hard-coded list. Fast.
      - gemini: returns a hard-coded list. Fast.
      - mimo: returns a hard-coded list. Fast.

    None of the helpers currently makes a blocking network call, so this
    endpoint is safe to call synchronously.  If a future provider requires a
    live API call, wrap it in asyncio.get_event_loop().run_in_executor().
    """
    server_filter = (tts_server or "").strip().lower()
    voices = []

    try:
        if not server_filter or server_filter == "azure":
            for raw in voice_svc.get_all_azure_voices():
                voices.append(_parse_voice_entry(raw, "azure"))

        if not server_filter or server_filter == "siliconflow":
            for raw in voice_svc.get_siliconflow_voices():
                voices.append(_parse_voice_entry(raw, "siliconflow"))

        if not server_filter or server_filter == "gemini":
            for raw in voice_svc.get_gemini_voices():
                voices.append(_parse_voice_entry(raw, "gemini"))

        if not server_filter or server_filter == "mimo":
            for raw in voice_svc.get_mimo_voices():
                voices.append(_parse_voice_entry(raw, "mimo"))

    except (OSError, IOError, FileNotFoundError) as exc:
        from loguru import logger
        logger.error(f"[list_voices] failed to load voice data: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Failed to load voice list: voice data file is missing or unreadable.",
        )
    except Exception as exc:
        from loguru import logger
        logger.error(f"[list_voices] unexpected error loading voices: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Failed to load voice list due to an unexpected error.",
        )

    return utils.get_response(200, {"voices": voices})
