"""Prompt-template management endpoints.

GET  /api/v1/prompts  -> all_prompts() merged view
PUT  /api/v1/prompts  -> validate + save overrides, return all_prompts()
"""

from fastapi import Depends, HTTPException
from pydantic import BaseModel

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import (
    PromptsGetResponse,
    PromptsUpdateRequest,
    PromptsUpdateResponse,
)
from app.services import prompts as ps

router = new_router(dependencies=[Depends(base.verify_token)])


@router.get("/prompts", response_model=PromptsGetResponse, summary="Get all prompt templates")
async def get_prompts():
    """Return the merged prompt-template view (defaults + any user overrides)."""
    return PromptsGetResponse(data=ps.all_prompts())


@router.put("/prompts", response_model=PromptsUpdateResponse, summary="Update prompt template overrides")
async def update_prompts(body: PromptsUpdateRequest):
    """
    Accept partial overrides keyed by step name.  Each entry may contain:
    - ``template``: new prompt string (use {variable} placeholders)
    - ``model``: model ID override for this step

    Unrecognised step names are rejected with 422.
    Existing overrides for steps NOT mentioned in the request are preserved.
    """
    invalid = [s for s in body.overrides if s not in ps.VALID_STEPS]
    if invalid:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown prompt steps: {invalid}. Valid steps: {sorted(ps.VALID_STEPS)}",
        )

    # Merge on top of existing overrides (don't blow away untouched steps)
    existing = ps.load_prompts()
    for step, patch in body.overrides.items():
        entry = existing.setdefault(step, {})
        if patch.template is not None:
            entry["template"] = patch.template
        if patch.model is not None:
            entry["model"] = patch.model

    ps.save_prompts(existing)
    return PromptsUpdateResponse(data=ps.all_prompts())


class PromptPreviewRequest(BaseModel):
    step: str
    variables: dict = {}


@router.post("/prompts/preview", summary="Run one prompt template through the LLM and return the output")
async def preview_prompt(body: PromptPreviewRequest):
    """Render the ACTIVE template for *step* with the supplied variables and run
    it once through the configured LLM. Lets the UI show exactly how a prompt
    behaves right now. Requires LLM egress (tunnel) to be up."""
    if body.step not in ps.VALID_STEPS:
        raise HTTPException(status_code=422, detail=f"Unknown step: {body.step}")
    template = ps.get_prompt(body.step) or ""
    declared = ps.PROMPT_DEFAULTS.get(body.step, {}).get("variables", [])
    filled = {k: str(body.variables.get(k, "")) for k in declared}
    try:
        prompt = template.format(**filled)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"template format error: {exc}")
    try:
        from app.services.llm import _generate_response
        output = _generate_response(prompt, _override_model=ps.get_step_model(body.step))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"LLM error: {exc}")
    return {"code": 200, "message": "success", "data": {"prompt": prompt, "output": output}}
