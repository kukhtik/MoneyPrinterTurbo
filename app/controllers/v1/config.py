"""Config endpoint: GET /api/v1/config and PUT /api/v1/config.

GET returns a *safe* view of the runtime config — secret-like values are masked.
PUT accepts a partial dict of allowlisted keys only and persists them via
config.save_config().  The FastAPI api_key itself is explicitly excluded from
updates to prevent self-lockout.
"""
from fastapi import Depends, Request

from app.config import config
from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.exception import HttpException
from app.models.schema import ConfigGetResponse, ConfigUpdateRequest, ConfigUpdateResponse
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])

# ---------------------------------------------------------------------------
# Secret-masking helpers
# ---------------------------------------------------------------------------

_SECRET_KEY_FRAGMENTS = ("key", "secret", "token", "password")


def _is_secret_field(field_name: str) -> bool:
    name_lower = field_name.lower()
    return any(frag in name_lower for frag in _SECRET_KEY_FRAGMENTS)


def _mask_section(section: dict) -> dict:
    """Return a copy of *section* with secret-like values masked."""
    result = {}
    for k, v in section.items():
        if _is_secret_field(k):
            # Return a boolean flag instead of the raw value.
            result[f"{k}_set"] = bool(v)
        else:
            result[k] = v
    return result


def _safe_config_view() -> dict:
    """Build the safe (masked) config view returned to callers."""
    return {
        "app": _mask_section(
            {k: v for k, v in config.app.items() if k != "api_key"}
        ),
        "azure": _mask_section(config.azure),
        "siliconflow": _mask_section(config.siliconflow),
        "ui": dict(config.ui),
    }


# ---------------------------------------------------------------------------
# Allowlist for PUT /api/v1/config
# Keys are matched against config.app / config.azure / config.siliconflow /
# config.ui.  The FastAPI `api_key` is NEVER in this list (self-lockout guard).
# ---------------------------------------------------------------------------

_ALLOWED_KEYS = frozenset(
    {
        # LLM / generic provider keys
        "llm_provider",
        "openai_api_key",
        "openai_base_url",
        "openai_model_name",
        "aihubmix_api_key",
        "aihubmix_base_url",
        "aihubmix_model_name",
        "moonshot_api_key",
        "moonshot_base_url",
        "moonshot_model_name",
        "azure_api_key",
        "azure_base_url",
        "azure_model_name",
        "qwen_api_key",
        "qwen_base_url",
        "qwen_model_name",
        "deepseek_api_key",
        "deepseek_base_url",
        "deepseek_model_name",
        "modelscope_api_key",
        "modelscope_base_url",
        "modelscope_model_name",
        "gemini_api_key",
        "gemini_base_url",
        "gemini_model_name",
        "grok_api_key",
        "grok_base_url",
        "grok_model_name",
        "ollama_base_url",
        "ollama_model_name",
        "g4f_model_name",
        "oneapi_api_key",
        "oneapi_base_url",
        "oneapi_model_name",
        "cloudflare_api_key",
        "cloudflare_account_id",
        "cloudflare_model_name",
        "ernie_api_key",
        "ernie_secret_key",
        "ernie_model_name",
        "minimax_api_key",
        "minimax_model_name",
        "minimax_base_url",
        "mimo_api_key",
        "mimo_base_url",
        "mimo_model_name",
        "pollinations_base_url",
        "pollinations_model_name",
        "litellm_api_key",
        "litellm_base_url",
        "litellm_model_name",
        # Azure Speech (TTS / STT)
        "speech_key",
        "speech_region",
        # SiliconFlow TTS key (lives in [siliconflow] section, not [app])
        "siliconflow_api_key",
        # Video stock APIs
        "pexels_api_keys",
        "pixabay_api_keys",
        # UI settings
        "hide_log",
        "language",
        "subtitle_position",
        "custom_position",
        # Video defaults
        "video_aspect",
        "voice_name",
        "voice_volume",
        "voice_rate",
        "bgm_type",
        "bgm_volume",
        "subtitle_enabled",
        "font_name",
        "font_size",
        "text_fore_color",
        "stroke_color",
        "stroke_width",
        "video_source",
        "video_concat_mode",
        "video_clip_duration",
        "video_count",
        "n_threads",
        "paragraph_number",
    }
)

# Sections (order matters for lookup: first match wins if key exists in
# multiple sections).
_SECTION_MAP = [
    ("app", config.app),
    ("azure", config.azure),
    ("siliconflow", config.siliconflow),
    ("ui", config.ui),
]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/config", response_model=ConfigGetResponse, summary="Get safe config view")
def get_config(request: Request):
    """Return a masked view of the current runtime configuration.

    Secret-like fields (any key containing 'key', 'secret', 'token', or
    'password') are replaced with a boolean ``*_set`` flag.  The FastAPI
    ``api_key`` is omitted entirely.
    """
    return utils.get_response(200, _safe_config_view())


@router.put("/config", response_model=ConfigUpdateResponse, summary="Update config (partial)")
def update_config(request: Request, body: ConfigUpdateRequest):
    """Merge a partial config dict into the runtime config and persist it.

    Only keys in the server-side allowlist are accepted.  Unknown keys return
    HTTP 400.  The FastAPI ``api_key`` is unconditionally excluded to prevent
    self-lockout.
    """
    request_id = base.get_task_id(request)
    updates = body.updates or {}

    # Guard: reject the FastAPI auth key even if someone adds it to the body.
    if "api_key" in updates:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=(
                f"{request_id}: updating 'api_key' via this endpoint is not allowed "
                "to prevent authentication self-lockout. Edit config.toml directly."
            ),
        )

    # Validate all keys before touching any state.
    rejected = [k for k in updates if k not in _ALLOWED_KEYS]
    if rejected:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=(
                f"{request_id}: the following keys are not in the update allowlist and "
                f"were rejected: {', '.join(sorted(rejected))}"
            ),
        )

    # Key aliases: allow friendly names that map to the actual config-file key
    # in a specific section.  This avoids surfacing bare "api_key" in the API,
    # which would be ambiguous between the FastAPI auth key and siliconflow.
    _KEY_ALIASES = {
        "siliconflow_api_key": ("siliconflow", "api_key"),
    }

    # Apply updates — resolve aliases first, then write to the first section
    # that already contains the key, falling back to 'app'.
    for key, value in updates.items():
        if key in _KEY_ALIASES:
            target_section_name, target_key = _KEY_ALIASES[key]
            for sname, sdict in _SECTION_MAP:
                if sname == target_section_name:
                    sdict[target_key] = value
                    break
            continue

        written = False
        for _section_name, section_dict in _SECTION_MAP:
            if key in section_dict:
                section_dict[key] = value
                written = True
                break
        if not written:
            # Key not yet present in any section — default to 'app'.
            config.app[key] = value

    config.save_config()
    return utils.get_response(200, _safe_config_view())
