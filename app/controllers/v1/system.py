"""System control endpoints."""

import os
import threading

from fastapi import Depends, Request

from app.controllers import base
from app.controllers.v1.base import new_router
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])


def _do_exit() -> None:
    os._exit(0)


@router.post("/shutdown", summary="Gracefully stop the server")
def shutdown(request: Request):
    """Return 200 immediately, then exit the process after 0.5 s so the
    response is delivered before the process dies."""
    threading.Timer(0.5, _do_exit).start()
    return utils.get_response(200, {"ok": True})
