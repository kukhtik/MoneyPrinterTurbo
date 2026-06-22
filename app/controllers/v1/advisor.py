"""AI Advisor endpoint.

POST /api/v1/advisor
  Body: {context: object, question?: str}
  Returns: {suggestions: [str], warnings: [str]}

Calls the LLM via the existing _generate_response helper in llm.py, using
the advisor-step prompt template from prompts.py.  Uses advisor_provider /
advisor_model config keys when set; falls back to llm_provider.
"""

import json
import re

from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from loguru import logger

from app.config import config
from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import AdvisorRequest, AdvisorResponse
from app.services import prompts as ps

router = new_router(dependencies=[Depends(base.verify_token)])

# ---------------------------------------------------------------------------
# Internal helper — call LLM with a temporary provider/model override
# ---------------------------------------------------------------------------

def _call_advisor_llm(prompt: str) -> str:
    """
    Call the LLM using the advisor_provider / advisor_model config keys.

    We do this by temporarily patching config.app so that _generate_response
    picks up the right provider without touching the global pipeline config.
    The patch is local to this call and immediately restored.

    Falls back to llm_provider if advisor_provider is not configured.
    """
    from app.services.llm import _generate_response  # local import avoids circular

    advisor_provider = config.app.get("advisor_provider", "").strip()
    advisor_model = config.app.get("advisor_model", "").strip()

    if not advisor_provider:
        # No advisor-specific provider — use the main llm_provider as-is.
        return _generate_response(prompt)

    # Temporarily swap provider (and optionally model) inside config.app.
    original_provider = config.app.get("llm_provider")
    original_model_key = f"{advisor_provider}_model_name"
    original_model_value = config.app.get(original_model_key)

    try:
        config.app["llm_provider"] = advisor_provider
        if advisor_model:
            config.app[original_model_key] = advisor_model
        return _generate_response(prompt)
    finally:
        # Always restore — even on exception.
        if original_provider is not None:
            config.app["llm_provider"] = original_provider
        elif "llm_provider" in config.app:
            del config.app["llm_provider"]
        if advisor_model:
            if original_model_value is not None:
                config.app[original_model_key] = original_model_value
            elif original_model_key in config.app:
                del config.app[original_model_key]


def _build_advisor_prompt(context: dict, question: str) -> str:
    template = ps.get_prompt("advisor")
    if template:
        context_json = json.dumps(context, ensure_ascii=False)
        try:
            return template.format(context_json=context_json, question=question)
        except KeyError:
            logger.warning("advisor prompt template has unexpected placeholders; using default")

    # Fallback: use the default template from PROMPT_DEFAULTS
    from app.services.prompts import PROMPT_DEFAULTS
    default_template = PROMPT_DEFAULTS["advisor"]["template"]
    context_json = json.dumps(context, ensure_ascii=False)
    return default_template.format(context_json=context_json, question=question)


def _parse_advisor_response(raw: str) -> dict:
    """Leniently parse the LLM response into {suggestions, warnings}."""
    # Try strict JSON first
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            suggestions = data.get("suggestions") or []
            warnings = data.get("warnings") or []
            if isinstance(suggestions, list) and isinstance(warnings, list):
                return {
                    "suggestions": [str(s) for s in suggestions],
                    "warnings": [str(w) for w in warnings],
                }
    except Exception:
        pass

    # Try extracting first JSON object from the response
    match = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            if isinstance(data, dict):
                return {
                    "suggestions": [str(s) for s in (data.get("suggestions") or [])],
                    "warnings": [str(w) for w in (data.get("warnings") or [])],
                }
        except Exception:
            pass

    # Final fallback: treat the whole response as a single suggestion
    text = raw.strip() if raw else ""
    return {
        "suggestions": [text] if text else [],
        "warnings": [],
    }


@router.post("/advisor", response_model=AdvisorResponse, summary="AI content advisor")
async def advisor(body: AdvisorRequest):
    """
    Ask the configured LLM for content strategy advice.

    The advisor uses ``advisor_provider`` / ``advisor_model`` from config when
    set; otherwise falls back to the main ``llm_provider``.  The prompt
    template can be customised via ``PUT /api/v1/prompts`` (step=``advisor``).
    Stack traces are never leaked — errors are returned as warnings.
    """
    question = (body.question or "").strip() or "Give me your best suggestions and any warnings."
    prompt = _build_advisor_prompt(body.context, question)

    try:
        raw = await run_in_threadpool(_call_advisor_llm, prompt)
    except Exception as exc:
        logger.error(f"advisor LLM call failed: {exc}")
        return AdvisorResponse(
            data={
                "suggestions": [],
                "warnings": [f"LLM call failed: {type(exc).__name__}"],
            }
        )

    parsed = _parse_advisor_response(raw)
    return AdvisorResponse(data=parsed)
