"""Genres CRUD endpoint.

GET  /api/v1/genres          – list all genres (built-ins + user overrides)
POST /api/v1/genres          – create a new user genre
PUT  /api/v1/genres/{id}     – update a genre (creates user override for built-ins)
DELETE /api/v1/genres/{id}   – delete a user genre (built-ins cannot be deleted)
"""
from typing import Any, Dict, List, Optional

from fastapi import Depends, Path, Request
from loguru import logger
from pydantic import BaseModel

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.exception import HttpException
from app.services import genres as genre_svc
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])


# ---------------------------------------------------------------------------
# Request / response models (lightweight, no schema.py dependency)
# ---------------------------------------------------------------------------

class GenreDefaults(BaseModel):
    video_source: Optional[str] = None
    voice_name: Optional[str] = None
    subtitle_enabled: Optional[bool] = None
    paragraph_number: Optional[int] = None
    video_clip_duration: Optional[int] = None

    class Config:
        extra = "allow"  # forward-compatible with new default fields


class GenreCreateRequest(BaseModel):
    id: str
    name: str
    aspect: Optional[str] = "portrait"
    style_prompt: Optional[str] = ""
    defaults: Optional[Dict[str, Any]] = None


class GenreUpdateRequest(BaseModel):
    name: Optional[str] = None
    aspect: Optional[str] = None
    style_prompt: Optional[str] = None
    defaults: Optional[Dict[str, Any]] = None


class GenreResponse(BaseModel):
    id: str
    name: str
    aspect: str
    style_prompt: str
    defaults: Dict[str, Any]
    builtin: Optional[bool] = None


class GenreListResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: List[GenreResponse]


class GenreSingleResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: GenreResponse


class GenreDeleteResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/genres", response_model=GenreListResponse, summary="List all genres")
def list_genres(request: Request):
    """Return all genres: built-in defaults merged with user-defined genres."""
    genres = genre_svc.list_genres()
    return {"code": 200, "message": "success", "data": genres}


@router.post("/genres", response_model=GenreSingleResponse, summary="Create a genre")
def create_genre(request: Request, body: GenreCreateRequest):
    """Create a new user-defined genre.  Returns 400 if the id already exists."""
    request_id = base.get_task_id(request)
    try:
        entry = genre_svc.create_genre(body.dict())
    except ValueError as exc:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=f"{request_id}: {exc}",
        )
    except Exception as exc:
        logger.error(f"create_genre failed: {exc}")
        raise HttpException(
            task_id=request_id,
            status_code=500,
            message=f"{request_id}: internal error saving genre",
        )
    return {"code": 200, "message": "success", "data": entry}


@router.put(
    "/genres/{genre_id}",
    response_model=GenreSingleResponse,
    summary="Update a genre",
)
def update_genre(
    request: Request,
    genre_id: str = Path(..., description="Genre id to update"),
    body: GenreUpdateRequest = ...,
):
    """Update fields on an existing genre.  Creating a user override for built-ins is allowed."""
    request_id = base.get_task_id(request)
    try:
        entry = genre_svc.update_genre(genre_id, body.dict(exclude_none=True))
    except ValueError as exc:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=f"{request_id}: {exc}",
        )
    except Exception as exc:
        logger.error(f"update_genre failed: {exc}")
        raise HttpException(
            task_id=request_id,
            status_code=500,
            message=f"{request_id}: internal error updating genre",
        )
    return {"code": 200, "message": "success", "data": entry}


@router.delete(
    "/genres/{genre_id}",
    response_model=GenreDeleteResponse,
    summary="Delete a user genre",
)
def delete_genre(
    request: Request,
    genre_id: str = Path(..., description="Genre id to delete"),
):
    """Delete a user-defined genre.  Built-in genres cannot be deleted."""
    request_id = base.get_task_id(request)
    try:
        genre_svc.delete_genre(genre_id)
    except ValueError as exc:
        raise HttpException(
            task_id=request_id,
            status_code=400,
            message=f"{request_id}: {exc}",
        )
    except Exception as exc:
        logger.error(f"delete_genre failed: {exc}")
        raise HttpException(
            task_id=request_id,
            status_code=500,
            message=f"{request_id}: internal error deleting genre",
        )
    return {"code": 200, "message": "success", "data": None}
