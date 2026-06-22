"""Video topic generation endpoint.

POST /api/v1/topics
  Body: {niche: str, count?: int, language?: str}
  Returns: {topics: [str]}
"""

from fastapi import Depends
from fastapi.concurrency import run_in_threadpool

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.schema import TopicsRequest, TopicsResponse
from app.services.llm import generate_video_topics

router = new_router(dependencies=[Depends(base.verify_token)])


@router.post("/topics", response_model=TopicsResponse, summary="Generate video topic ideas")
async def generate_topics(body: TopicsRequest):
    """
    Generate evergreen, high-curiosity video title ideas for a niche channel.

    Uses the configured LLM (``llm_provider`` in config).  No external trends
    API — titles are evergreen and intended to remain useful for months.
    """
    topics = await run_in_threadpool(
        generate_video_topics,
        body.niche,
        body.count,
        body.language,
    )
    return TopicsResponse(data={"topics": topics})
