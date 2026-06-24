"""System control endpoints."""

import os
import threading

from fastapi import Depends, Request

from app.config import config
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


@router.get("/system/status", summary="Service + egress status for the WebUI indicator")
def system_status(request: Request):
    """Cheap snapshot the WebUI polls: API is up (it answered), whether the SOCKS
    tunnel port is open (LLM/image egress for Google/ElevenLabs), which providers
    have keys, and the active premium models. No external calls."""
    import socket

    def _has(k: str) -> bool:
        return bool(str(config.app.get(k, "")).strip())

    def _proc_running(needle: str) -> bool:
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    cl = open("/proc/%s/cmdline" % pid, "rb").read().decode("utf-8", "ignore")
                except Exception:
                    continue
                if needle in cl:
                    return True
        except Exception:
            pass
        return False

    tunnel = False
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sk.settimeout(0.4)
        tunnel = sk.connect_ex(("127.0.0.1", 1080)) == 0
        sk.close()
    except Exception:
        tunnel = False

    try:
        telegram_enabled = bool((config._cfg.get("telegram") or {}).get("enabled"))
    except Exception:
        telegram_enabled = False

    data = {
        "api": True,
        "tunnel": tunnel,
        "image_model": config.app.get("gemini_image_model", ""),
        "veo_model": config.app.get("veo_model", ""),
        "video_source": config.app.get("video_source", ""),
        "telegram_enabled": telegram_enabled,
        "telegram_running": _proc_running("run_telegram_bot"),
        "providers": {
            "gemini": _has("gemini_api_key"),
            "elevenlabs": _has("elevenlabs_api_key"),
            "openrouter": _has("openai_api_key"),
            "minimax": _has("minimax_api_key"),
            "kling": _has("kling_access_key"),
            "pollinations": True,
        },
    }
    return utils.get_response(200, data)
