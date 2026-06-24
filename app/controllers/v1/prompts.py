"""Prompt-template management endpoints.

GET  /api/v1/prompts[?genre_id=]   -> merged view (global, or scoped to a genre)
PUT  /api/v1/prompts[?genre_id=]   -> save overrides (global, or onto a genre)
POST /api/v1/prompts/preview       -> run one template through the LLM
"""

from typing import Optional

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
async def get_prompts(genre_id: Optional[str] = None):
    """Merged prompt view. With ``genre_id`` the per-genre overrides are layered
    on top of the global overrides and built-in defaults."""
    return PromptsGetResponse(data=ps.all_prompts(genre_id))


@router.put("/prompts", response_model=PromptsUpdateResponse, summary="Update prompt template overrides")
async def update_prompts(body: PromptsUpdateRequest, genre_id: Optional[str] = None):
    """Accept partial overrides keyed by step name. Each entry may carry a
    ``template`` and/or a ``model``. With ``genre_id`` the overrides are written
    onto that genre (per-template prompts); otherwise they are global. Steps not
    mentioned are preserved; unknown steps are rejected with 422."""
    invalid = [s for s in body.overrides if s not in ps.VALID_STEPS]
    if invalid:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown prompt steps: {invalid}. Valid steps: {sorted(ps.VALID_STEPS)}",
        )

    if genre_id:
        from app.services import genres

        genre = genres.get_genre(genre_id)
        if genre is None:
            raise HTTPException(status_code=404, detail=f"genre '{genre_id}' not found")
        gprompts = dict(genre.get("prompts") or {})
        for step, patch in body.overrides.items():
            entry = gprompts.setdefault(step, {})
            if patch.template is not None:
                entry["template"] = patch.template
            if patch.model is not None:
                entry["model"] = patch.model
            # An empty template with no model clears the per-genre override.
            if not entry.get("template") and not entry.get("model"):
                gprompts.pop(step, None)
        genres.update_genre(genre_id, {"prompts": gprompts})
        return PromptsUpdateResponse(data=ps.all_prompts(genre_id))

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
    genre_id: Optional[str] = None


@router.post("/prompts/preview", summary="Run one prompt template through the LLM and return the output")
async def preview_prompt(body: PromptPreviewRequest):
    """Render the ACTIVE template for *step* (optionally scoped to ``genre_id``)
    with the supplied variables and run it once through the configured LLM.
    Requires LLM egress (tunnel) to be up."""
    if body.step not in ps.VALID_STEPS:
        raise HTTPException(status_code=422, detail=f"Unknown step: {body.step}")
    ps.set_active_genre(body.genre_id)
    try:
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
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"LLM error: {exc}")
    finally:
        ps.set_active_genre(None)
    return {"code": 200, "message": "success", "data": {"prompt": prompt, "output": output}}
