"""Application implementation - ASGI."""

import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from loguru import logger

from app.config import config
from app.controllers import base
from app.models.exception import HttpException
from app.router import root_api_router
from app.utils import utils


def exception_handler(request: Request, e: HttpException):
    return JSONResponse(
        status_code=e.status_code,
        content=utils.get_response(e.status_code, e.data, e.message),
    )


def validation_exception_handler(request: Request, e: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content=utils.get_response(
            status=400, data=e.errors(), message="field required"
        ),
    )


def get_application() -> FastAPI:
    """Initialize FastAPI application.

    Returns:
       FastAPI: Application object instance.

    """
    instance = FastAPI(
        title=config.project_name,
        description=config.project_description,
        version=config.project_version,
        debug=False,
    )
    instance.include_router(root_api_router)
    instance.add_exception_handler(HttpException, exception_handler)
    instance.add_exception_handler(RequestValidationError, validation_exception_handler)
    return instance


app = get_application()

# Configures the CORS middleware for the FastAPI app.
# Default is [] (deny all cross-origin) — set CORS_ALLOWED_ORIGINS to a
# comma-separated list of allowed origins for browser/UI access.
# allow_credentials=False because this app uses header-based API-key auth,
# not cookies; pairing credentials=True with a broad origin list is unsafe.
cors_allowed_origins_str = os.getenv("CORS_ALLOWED_ORIGINS", "")
origins = [o.strip() for o in cors_allowed_origins_str.split(",") if o.strip()] if cors_allowed_origins_str else []
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

task_dir = utils.task_dir()
# html=False: task dir is a media store, not an HTML app, so don't serve index.html
# follow_symlink removed: prevents symlink traversal out of the task directory


@app.middleware("http")
async def protect_generated_task_files(request: Request, call_next):
    """Require the API key for generated artifacts served under /tasks.

    StaticFiles is mounted outside APIRouter, so its routes cannot reuse the
    router dependency. Reuse the same verify_token in middleware instead.
    OPTIONS is left to CORS preflight.
    """

    request_path = request.url.path
    is_task_file = request_path == "/tasks" or request_path.startswith("/tasks/")
    if is_task_file and request.method != "OPTIONS":
        try:
            base.verify_token(request)
        except HttpException as exception:
            return exception_handler(request, exception)

    return await call_next(request)


app.mount(
    "/tasks", StaticFiles(directory=task_dir, html=False), name=""
)

public_dir = utils.public_dir()


class SPAStaticFiles(StaticFiles):
    """Serve the React shell for client-side routes.

    StaticFiles(html=True) only serves index.html for directory requests. A
    deep link such as /library resolves to a missing file and returns 404,
    which breaks refresh and direct links. Fall back to index.html for
    extension-less, non-API paths; keep real 404s for assets and unknown API
    routes.
    """

    _RAW_PREFIXES = ("api/", "docs", "redoc", "openapi.json", "tasks/")

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            leaf = path.rsplit("/", 1)[-1]
            if (
                exc.status_code == 404
                and "." not in leaf
                and not path.startswith(self._RAW_PREFIXES)
            ):
                return await super().get_response("index.html", scope)
            raise


app.mount("/", SPAStaticFiles(directory=public_dir, html=True), name="")


@app.on_event("shutdown")
def shutdown_event():
    logger.info("shutdown event")


@app.on_event("startup")
def startup_event():
    logger.info("startup event")
