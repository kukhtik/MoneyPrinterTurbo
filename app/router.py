"""Application configuration - root APIRouter.

Defines all FastAPI application endpoints.

Resources:
    1. https://fastapi.tiangolo.com/tutorial/bigger-applications

"""

from fastapi import APIRouter

from app.controllers.v1 import (
    advisor,
    batch,
    config,
    genres,
    llm,
    lookups,
    ollama,
    prompts,
    system,
    topics,
    translate,
    tts,
    uploads,
    video,
    youtube,
)

root_api_router = APIRouter()
# v1
root_api_router.include_router(video.router)
root_api_router.include_router(llm.router)
root_api_router.include_router(config.router)
root_api_router.include_router(lookups.router)
root_api_router.include_router(uploads.router)
root_api_router.include_router(tts.router)
root_api_router.include_router(youtube.router)
root_api_router.include_router(batch.router)
# M1.5 — LLM-side endpoints
root_api_router.include_router(prompts.router)
root_api_router.include_router(advisor.router)
root_api_router.include_router(ollama.router)
root_api_router.include_router(topics.router)
# M1.5b — genres, translate, full config surface
root_api_router.include_router(genres.router)
root_api_router.include_router(translate.router)
root_api_router.include_router(system.router)
