"""
AI Image Generation Service
Pluggable providers for generating stylized scene images (story pipeline).

Providers:
    - pollinations  (free, Flux models)
    - openai        (gpt-image-1 / dall-e-3)
    - minimax       (image-01, uses existing minimax_api_key)
    - kling         (Kolors, uses existing kling keys, JWT auth)

Usage:
    from app.services import image_gen
    path = image_gen.generate_image(
        prompt="...", output_path="scene-1.png", width=1080, height=1920
    )
"""

import base64
import hashlib
import hmac
import json
import os
import random
import time
from urllib.parse import quote

import requests
from loguru import logger

from app.config import config
from app.services import rate_limit
from app.utils.url_guard import assert_safe_download_url


REQUEST_TIMEOUT = (30, 180)


def _get_tls_verify() -> bool:
    tls_verify = config.app.get("tls_verify", True)
    if isinstance(tls_verify, str):
        tls_verify = tls_verify.strip().lower() not in ("0", "false", "no", "off")
    return bool(tls_verify)


def _save_bytes(content: bytes, output_path: str) -> str:
    if not content:
        raise ValueError("empty image content")
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(content)
    if os.path.getsize(output_path) < 1024:
        raise ValueError(f"image file too small, probably an error page: {output_path}")
    return output_path


def _download_to(url: str, output_path: str) -> str:
    assert_safe_download_url(url)
    r = requests.get(
        url, timeout=REQUEST_TIMEOUT, proxies=config.proxy, verify=_get_tls_verify()
    )
    r.raise_for_status()
    return _save_bytes(r.content, output_path)


# =============================================================================
# Pollinations (free)
# =============================================================================

def _generate_pollinations(prompt: str, output_path: str, width: int, height: int) -> str:
    model = config.app.get("pollinations_image_model", "flux")
    seed = random.randint(1, 2**31)
    url = (
        f"https://image.pollinations.ai/prompt/{quote(prompt[:1500])}"
        f"?width={width}&height={height}&model={model}&nologo=true&seed={seed}"
    )
    headers = {}
    api_key = config.app.get("pollinations_api_key", "")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    logger.info(f"[pollinations] generating image: {prompt[:80]}...")
    r = requests.get(
        url,
        headers=headers,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    r.raise_for_status()
    if "image" not in r.headers.get("Content-Type", ""):
        raise ValueError(f"pollinations returned non-image: {r.text[:200]}")
    return _save_bytes(r.content, output_path)


# =============================================================================
# OpenAI (gpt-image-1 / dall-e-3)
# =============================================================================

def _openai_size(width: int, height: int, model: str) -> str:
    portrait = height >= width
    if model.startswith("dall-e"):
        return "1024x1792" if portrait else "1792x1024"
    # gpt-image-1
    return "1024x1536" if portrait else "1536x1024"


def _generate_openai(prompt: str, output_path: str, width: int, height: int) -> str:
    api_key = config.app.get("openai_api_key", "")
    if not api_key:
        raise ValueError("openai_api_key is not set")
    base_url = (config.app.get("openai_base_url", "") or "https://api.openai.com/v1").rstrip("/")
    model = config.app.get("openai_image_model", "gpt-image-1")
    payload = {
        "model": model,
        "prompt": prompt[:4000],
        "n": 1,
        "size": _openai_size(width, height, model),
    }
    logger.info(f"[openai:{model}] generating image: {prompt[:80]}...")
    r = requests.post(
        f"{base_url}/images/generations",
        headers={"Authorization": f"Bearer {api_key}"},
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"openai image error: {r.status_code} {r.text[:300]}")
    data = r.json().get("data", [])
    if not data:
        raise ValueError("openai returned no image data")
    item = data[0]
    if item.get("b64_json"):
        return _save_bytes(base64.b64decode(item["b64_json"]), output_path)
    if item.get("url"):
        return _download_to(item["url"], output_path)
    raise ValueError("openai response has neither b64_json nor url")


# =============================================================================
# MiniMax image-01 (reuses existing minimax_api_key)
# =============================================================================

def _minimax_aspect(width: int, height: int) -> str:
    if height > width:
        return "9:16"
    if width > height:
        return "16:9"
    return "1:1"


def _generate_minimax(prompt: str, output_path: str, width: int, height: int) -> str:
    api_key = config.app.get("minimax_api_key", "")
    if not api_key:
        raise ValueError("minimax_api_key is not set")
    base_url = (config.app.get("minimax_base_url", "") or "https://api.minimax.io/v1").rstrip("/")
    payload = {
        "model": config.app.get("minimax_image_model", "image-01"),
        "prompt": prompt[:1500],
        "aspect_ratio": _minimax_aspect(width, height),
        "response_format": "url",
        "n": 1,
        "prompt_optimizer": True,
    }
    logger.info(f"[minimax:image-01] generating image: {prompt[:80]}...")
    r = requests.post(
        f"{base_url}/image_generation",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"minimax image error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    base_resp = resp.get("base_resp", {})
    if base_resp.get("status_code", 0) != 0:
        raise ValueError(f"minimax image error: {base_resp.get('status_msg')}")
    data = resp.get("data", {}) or {}
    urls = data.get("image_urls") or []
    if urls:
        return _download_to(urls[0], output_path)
    b64_list = data.get("image_base64") or []
    if b64_list:
        return _save_bytes(base64.b64decode(b64_list[0]), output_path)
    raise ValueError("minimax returned no image url/base64")


# =============================================================================
# Kling (Kolors) — JWT auth, reuses existing kling keys
# =============================================================================

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def kling_jwt_token() -> str:
    """Build the HS256 JWT required by the Kling open API (no extra deps)."""
    access_key = config.app.get("kling_access_key", "")
    secret_key = config.app.get("kling_secret_key", "")
    if not access_key or not secret_key:
        raise ValueError("kling keys are not set")
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url(
        json.dumps({"iss": access_key, "exp": now + 1800, "nbf": now - 5}).encode()
    )
    signing_input = f"{header}.{payload}".encode()
    signature = _b64url(hmac.new(secret_key.encode(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


def kling_headers() -> dict:
    return {
        "Authorization": f"Bearer {kling_jwt_token()}",
        "Content-Type": "application/json",
    }


def kling_base_url() -> str:
    return (config.app.get("kling_base_url", "") or "https://api-singapore.klingai.com").rstrip("/")


def _kling_poll(url: str, max_wait: int = 300, poll_interval: int = 5) -> dict:
    start = time.time()
    while time.time() - start < max_wait:
        r = requests.get(
            url,
            headers=kling_headers(),
            timeout=REQUEST_TIMEOUT,
            proxies=config.proxy,
            verify=_get_tls_verify(),
        )
        r.raise_for_status()
        data = r.json().get("data", {}) or {}
        status = data.get("task_status", "")
        if status == "succeed":
            return data
        if status == "failed":
            raise ValueError(f"kling task failed: {data.get('task_status_msg', 'unknown')}")
        time.sleep(poll_interval)
    raise TimeoutError(f"kling task timeout after {max_wait}s")


def _generate_kling(prompt: str, output_path: str, width: int, height: int) -> str:
    payload = {
        "model_name": config.app.get("kling_image_model", "kling-v1-5"),
        "prompt": prompt[:2500],
        "n": 1,
        "aspect_ratio": _minimax_aspect(width, height),
    }
    logger.info(f"[kling:image] generating image: {prompt[:80]}...")
    r = requests.post(
        f"{kling_base_url()}/v1/images/generations",
        headers=kling_headers(),
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"kling image error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    if resp.get("code", 0) != 0:
        raise ValueError(f"kling image error: {resp.get('message')}")
    task_id = (resp.get("data", {}) or {}).get("task_id", "")
    if not task_id:
        raise ValueError("kling returned no task_id")
    data = _kling_poll(f"{kling_base_url()}/v1/images/generations/{task_id}")
    images = (data.get("task_result", {}) or {}).get("images", [])
    if not images:
        raise ValueError("kling returned no images")
    return _download_to(images[0].get("url", ""), output_path)


# =============================================================================
# Nano Banana (Google Gemini gemini-2.5-flash-image) - REST, no SDK dependency
# =============================================================================

def _gemini_image_base_url() -> str:
    return (
        config.app.get("gemini_base_url", "")
        or "https://generativelanguage.googleapis.com/v1beta"
    ).rstrip("/")


def _generate_nano_banana(prompt: str, output_path: str, width: int, height: int) -> str:
    api_key = config.app.get("gemini_api_key", "")
    if not api_key:
        raise ValueError("gemini_api_key is not set")
    model = config.app.get("gemini_image_model", "gemini-2.5-flash-image")
    url = f"{_gemini_image_base_url()}/models/{model}:generateContent"
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt[:4000]}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": _minimax_aspect(width, height)},
        },
    }
    logger.info(f"[nano_banana:{model}] generating image: {prompt[:80]}...")

    def _post(body):
        return requests.post(
            url, headers=headers, json=body,
            timeout=REQUEST_TIMEOUT, proxies=config.proxy, verify=_get_tls_verify(),
        )

    r = _post(payload)
    if r.status_code == 400 and "imageConfig" in r.text:
        payload["generationConfig"].pop("imageConfig", None)
        r = _post(payload)
    if r.status_code != 200:
        raise ValueError(f"nano_banana image error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    candidates = resp.get("candidates", []) or []
    if not candidates:
        raise ValueError(f"nano_banana returned no candidates: {str(resp)[:300]}")
    parts = (candidates[0].get("content", {}) or {}).get("parts", []) or []
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            return _save_bytes(base64.b64decode(inline["data"]), output_path)
    raise ValueError(f"nano_banana returned no image data: {str(resp)[:300]}")


# =============================================================================
# Public API
# =============================================================================

def _generate_flux(prompt: str, output_path: str, width: int, height: int) -> str:
    """FLUX 1.1 Pro via fal.ai — Midjourney-tier aesthetics over an official API."""
    api_key = config.app.get("fal_api_key", "")
    if not api_key:
        raise ValueError("fal_api_key not configured")
    model = config.app.get("fal_image_model", "fal-ai/flux-pro/v1.1")
    image_size = "portrait_16_9" if height >= width else "landscape_16_9"
    logger.info(f"[flux] generating image: {prompt[:80]}...")
    r = requests.post(
        f"https://fal.run/{model}",
        headers={"Authorization": f"Key {api_key}", "Content-Type": "application/json"},
        json={
            "prompt": prompt[:5000],
            "image_size": image_size,
            "num_images": 1,
            "output_format": "png",
        },
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    r.raise_for_status()
    data = r.json()
    imgs = data.get("images") or []
    if not imgs or not imgs[0].get("url"):
        raise ValueError(f"flux returned no image: {str(data)[:200]}")
    return _download_to(imgs[0]["url"], output_path)


_PROVIDERS = {
    "nano_banana": _generate_nano_banana,
    "flux": _generate_flux,
    "pollinations": _generate_pollinations,
    "openai": _generate_openai,
    "minimax": _generate_minimax,
    "kling": _generate_kling,
}


def _provider_configured(name: str) -> bool:
    if name == "pollinations":
        return True  # works without a key
    if name == "openai":
        return bool(config.app.get("openai_api_key", ""))
    if name == "minimax":
        return bool(config.app.get("minimax_api_key", ""))
    if name == "kling":
        return bool(config.app.get("kling_access_key", "")) and bool(
            config.app.get("kling_secret_key", "")
        )
    if name == "nano_banana":
        return bool(config.app.get("gemini_api_key", ""))
    return False


def available_providers() -> list:
    order = config.app.get(
        "story_image_providers", ["nano_banana", "pollinations", "minimax", "openai", "kling"]
    )
    if isinstance(order, str):
        order = [p.strip() for p in order.split(",") if p.strip()]
    return [p for p in order if p in _PROVIDERS and _provider_configured(p)]


def generate_image(
    prompt: str,
    output_path: str,
    width: int = 1080,
    height: int = 1920,
    provider: str = "auto",
) -> str:
    """
    Generate one image. With provider="auto", tries configured providers in
    the order of config.app.story_image_providers and falls through on errors.

    Returns local file path, or raises if every provider failed.
    """
    rate_limit.guard("image", "image_gen_min_interval", 2.0, "image_gen_max_images", 60)
    if provider and provider != "auto":
        providers = [provider]
    else:
        providers = available_providers()
    if not providers:
        raise ValueError("no image generation providers configured")

    last_error = None
    for name in providers:
        fn = _PROVIDERS.get(name)
        if fn is None:
            logger.warning(f"unknown image provider: {name}")
            continue
        for attempt in (1, 2):
            try:
                path = fn(prompt, output_path, width, height)
                logger.success(f"[{name}] image saved: {path}")
                return path
            except Exception as e:
                last_error = e
                logger.warning(f"[{name}] image generation failed (attempt {attempt}): {e}")
    raise ValueError(f"all image providers failed, last error: {last_error}")
