"""
Client-side rate limiting / throttling for model API calls.

Two independent, config-driven guards (per-process, reset on restart):
  * a minimum interval between consecutive calls in a bucket (spacing / RPM control)
  * a hard cap on the number of calls in a bucket (burn protection)

This is a bot-side safety net, independent of any quota/billing limit on the
provider side. Buckets currently used: "image" and "llm".
"""

import threading
import time

from loguru import logger

from app.config import config

_lock = threading.Lock()
_next_slot = {}  # bucket -> earliest epoch time the next call may start
_counts = {}     # bucket -> number of calls so far this run


def _num(key: str, default):
    try:
        v = config.app.get(key, default)
        return float(v if v is not None else default)
    except (TypeError, ValueError):
        return float(default)


def guard(bucket: str, interval_key: str, interval_default, cap_key: str, cap_default) -> None:
    """
    Enforce the call-count cap, then space the call out by the configured
    interval. Raises RuntimeError when the cap is reached; sleeps as needed
    for spacing. interval/cap of 0 disables that guard.
    """
    cap = int(_num(cap_key, cap_default))
    interval = _num(interval_key, interval_default)
    with _lock:
        n = _counts.get(bucket, 0)
        if cap and n >= cap:
            raise RuntimeError(
                f"[rate_limit] {bucket!r} call cap reached ({cap} this run); "
                f"raise [app] {cap_key} in config.toml to continue"
            )
        _counts[bucket] = n + 1
        now = time.time()
        slot = max(now, _next_slot.get(bucket, 0.0))
        _next_slot[bucket] = slot + max(interval, 0.0)
        wait = slot - now
    if wait > 0:
        logger.debug(f"[rate_limit] {bucket!r}: throttling {wait:.1f}s before call")
        time.sleep(wait)


def status() -> dict:
    return {b: _counts.get(b, 0) for b in set(_counts) | set(_next_slot)}
