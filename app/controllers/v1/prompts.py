"""Prompt-template management endpoints.

GET  /api/v1/prompts  -> all_prompts() merged view
PUT  /api/v1/prompts  -> validate + save overrides, return all_prompts()
"""

from fastapi import Depends, HTTPException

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
