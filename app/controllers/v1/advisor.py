"""AI Advisor endpoint.

POST /api/v1/advisor
  Body: {context: object, question?: str}
  Returns: {suggestions: [str], warnings: [str]}

Calls the LLM via the existing _generate_response helper in llm.py, using
the advisor-step prompt template from prompts.py.  Uses advisor_provider /
advisor_model config keys when set; falls back to llm_provider.

Concurrency safety: the advisor uses the _override_provider / _override_model
parameters added to _generate_response in M1.5b.  No global config mutation.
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
# Internal helper — call LLM with explicit provider/model (no global mutation)
# ---------------------------------------------------------------------------

def _call_advisor_llm(prompt: str) -> str:
    """
    Call the LLM using advisor_provider / advisor_model from config.

    Passes them as explicit parameters to _generate_response rather than
    mutating the global config.app dict, making this concurrency-safe.

    Falls back to the main llm_provider when advisor_provider is not set.
    """
    from app.services.llm import _generate_response  # local import avoids circular

    advisor_provider = config.app.get("advisor_provider", "").strip()
    advisor_model = config.app.get("advisor_model", "").strip()

    return _generate_response(
        prompt,
        _override_provider=advisor_provider,
        _override_model=advisor_model,
    )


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
