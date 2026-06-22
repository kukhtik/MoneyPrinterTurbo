"""
Story Pipeline (video_source = "story")
Генерация видеоряда в стиле «история-напоминание»:
    сценарий → раскадровка (LLM) → AI-картинки в едином стиле →
    оживление (image-to-video: Kling / MiniMax, fallback Ken Burns) → клипы сцен.

Клипы возвращаются по порядку сценария и дальше идут в стандартный монтаж
(combine_videos с sequential-режимом + субтитры + фоновая музыка).
"""

import base64
import math
import os
import time

import requests
from loguru import logger

from app.config import config
from app.models.schema import VideoAspect
from app.services import image_gen, llm
from app.utils import utils
from app.utils.url_guard import assert_safe_download_url

REQUEST_TIMEOUT = (30, 180)

# Единый стиль рисовки для всех сцен (как у референса: живописно-кинематографичная
# «древняя» картинка). Можно переопределить через params.style_prompt
# или config.app.story_style_prompt.
STYLE_PRESETS = {
    "cinematic_parable": (
        "cinematic digital painting, ancient middle-eastern setting, "
        "dramatic golden-hour light, volumetric god rays, dust in the air, "
        "rich earthy colors, painterly textures, epic atmosphere, "
        "shallow depth of field, 9:16 vertical composition, no text"
    ),
    "oil_painting": (
        "classical oil painting style, visible brush strokes, chiaroscuro lighting, "
        "muted warm palette, dramatic composition, 9:16 vertical, no text"
    ),
    "realistic_film": (
        "photorealistic cinematic film still, anamorphic lens, soft warm light, "
        "film grain, shallow depth of field, 9:16 vertical, no text"
    ),
    "flat_illustration": (
        "bold flat-color 2D editorial illustration, modern graphic poster style, "
        "limited muted warm palette, simplified clean shapes and strong silhouettes, "
        "minimal cel shading, subtle grain texture, dramatic cinematic composition, "
        "flat stylized lighting, vintage screen-print vibe, 9:16 vertical, no text"
    ),
    "soviet": (
        "nostalgic 1970s-80s Soviet aesthetic, faded vintage color film, warm muted "
        "ochre-brown and teal palette, grainy analog photograph look, retro Soviet "
        "apartment and street, soft hazy diffused light, dreamy melancholic mood, "
        "slight film blur and dust, 9:16 vertical, no text"
    ),
    "noir": (
        "high-contrast noir cinematic still, deep chiaroscuro shadows, cold desaturated "
        "teal and amber palette, single hard key light, rain on glass and low fog, moody "
        "psychological tension, shallow depth of field, subtle film grain, 9:16 vertical, no text"
    ),
}
DEFAULT_STYLE_PRESET = "cinematic_parable"


def resolve_style_prompt(style: str = "") -> str:
    style = (style or "").strip()
    if not style:
        style = config.app.get("story_style_prompt", "") or DEFAULT_STYLE_PRESET
    return STYLE_PRESETS.get(style, style)


def _get_tls_verify() -> bool:
    tls_verify = config.app.get("tls_verify", True)
    if isinstance(tls_verify, str):
        tls_verify = tls_verify.strip().lower() not in ("0", "false", "no", "off")
    return bool(tls_verify)


def _download_to(url: str, output_path: str, headers: dict = None) -> str:
    r = requests.get(
        url,
        headers=headers,
        timeout=(60, 600),
        stream=True,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    r.raise_for_status()
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    return output_path


def _image_to_base64(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


# =============================================================================
# Image-to-Video: Kling
# =============================================================================

def _animate_kling(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    payload = {
        "model_name": config.app.get("kling_video_model", "kling-v1-6"),
        "image": _image_to_base64(image_path),
        "prompt": motion_prompt or "slow cinematic camera push-in, subtle natural motion",
        "mode": config.app.get("kling_video_mode", "std"),
        "duration": "10" if duration > 5 else "5",
        "cfg_scale": 0.5,
    }
    logger.info(f"[kling:i2v] animating image: {os.path.basename(image_path)}")
    r = requests.post(
        f"{image_gen.kling_base_url()}/v1/videos/image2video",
        headers=image_gen.kling_headers(),
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"kling i2v error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    if resp.get("code", 0) != 0:
        raise ValueError(f"kling i2v error: {resp.get('message')}")
    task_id = (resp.get("data", {}) or {}).get("task_id", "")
    if not task_id:
        raise ValueError("kling i2v returned no task_id")

    start = time.time()
    max_wait = int(config.app.get("story_animate_timeout", 600))
    while time.time() - start < max_wait:
        sr = requests.get(
            f"{image_gen.kling_base_url()}/v1/videos/image2video/{task_id}",
            headers=image_gen.kling_headers(),
            timeout=REQUEST_TIMEOUT,
            proxies=config.proxy,
            verify=_get_tls_verify(),
        )
        sr.raise_for_status()
        data = sr.json().get("data", {}) or {}
        status = data.get("task_status", "")
        if status == "succeed":
            videos = (data.get("task_result", {}) or {}).get("videos", [])
            if not videos:
                raise ValueError("kling i2v returned no videos")
            video_url = videos[0].get("url", "")
            try:
                assert_safe_download_url(video_url)
            except ValueError as guard_err:
                raise ValueError(f"kling i2v: {guard_err}") from guard_err
            return _download_to(video_url, output_path)
        if status == "failed":
            raise ValueError(f"kling i2v failed: {data.get('task_status_msg', 'unknown')}")
        time.sleep(8)
    raise TimeoutError(f"kling i2v timeout after {max_wait}s")


# =============================================================================
# Image-to-Video: MiniMax (Hailuo)
# =============================================================================

def _animate_minimax(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    api_key = config.app.get("minimax_api_key", "")
    if not api_key:
        raise ValueError("minimax_api_key is not set")
    base_url = (config.app.get("minimax_base_url", "") or "https://api.minimax.io/v1").rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    ext = os.path.splitext(image_path)[1].lstrip(".").lower() or "png"
    if ext == "jpg":
        ext = "jpeg"
    payload = {
        "model": config.app.get("minimax_i2v_model", "MiniMax-Hailuo-2.3"),
        "prompt": motion_prompt or "slow cinematic camera push-in, subtle natural motion",
        "first_frame_image": f"data:image/{ext};base64,{_image_to_base64(image_path)}",
        # Hailuo поддерживает 6 или 10 секунд
        "duration": 10 if duration > 6 else 6,
        "resolution": "768P",
    }
    logger.info(f"[minimax:i2v] animating image: {os.path.basename(image_path)}")
    r = requests.post(
        f"{base_url}/video_generation",
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"minimax i2v error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    base_resp = resp.get("base_resp", {})
    if base_resp.get("status_code", 0) != 0:
        raise ValueError(f"minimax i2v error: {base_resp.get('status_msg')}")
    task_id = resp.get("task_id", "")
    if not task_id:
        raise ValueError("minimax i2v returned no task_id")

    start = time.time()
    max_wait = int(config.app.get("story_animate_timeout", 600))
    while time.time() - start < max_wait:
        sr = requests.post(
            f"{base_url}/video_generation/query",
            headers=headers,
            json={"task_id": task_id},
            timeout=REQUEST_TIMEOUT,
            proxies=config.proxy,
            verify=_get_tls_verify(),
        )
        sr.raise_for_status()
        data = sr.json()
        status = data.get("task_status", "") or data.get("status", "")
        if status == "SUCCESS" or status == "Success":
            video_url = ""
            videos = data.get("videos", [])
            if videos:
                video_url = videos[0].get("url", "") or videos[0].get("download_url", "")
            if not video_url:
                video_url = data.get("video_url", "") or data.get("download_url", "")
            if not video_url and data.get("file_id"):
                # отдельный запрос за ссылкой на файл
                fr = requests.get(
                    f"{base_url}/files/retrieve",
                    headers=headers,
                    params={"file_id": data["file_id"]},
                    timeout=REQUEST_TIMEOUT,
                    proxies=config.proxy,
                    verify=_get_tls_verify(),
                )
                if fr.status_code == 200:
                    video_url = (fr.json().get("file", {}) or {}).get("download_url", "")
            if not video_url:
                raise ValueError("minimax i2v returned no video url")
            try:
                assert_safe_download_url(video_url)
            except ValueError as guard_err:
                raise ValueError(f"minimax i2v: {guard_err}") from guard_err
            return _download_to(video_url, output_path)
        if status in ("FAILED", "Fail", "failed"):
            raise ValueError(f"minimax i2v failed: {data.get('failed_reason', 'unknown')}")
        time.sleep(8)
    raise TimeoutError(f"minimax i2v timeout after {max_wait}s")


# =============================================================================
# Fallback: Ken Burns (локальное оживление картинки, без API)
# =============================================================================

def _ken_burns_clip(image_path: str, duration: int, width: int, height: int, output_path: str) -> str:
    """Ken Burns via ffmpeg zoompan (memory-light, no moviepy -> no OOM). Motion
    varies by scene index so neighbours differ: slow zoom-in + slight pan."""
    import subprocess as _sp
    import re as _re

    m = _re.search(r"scene-(\d+)", os.path.basename(output_path))
    variant = ((int(m.group(1)) - 1) % 4) if m else 0
    fps = 30
    frames = int(max(1, int(duration)) * fps)
    drift = ""
    if variant == 1:
        drift = "+on*0.6"   # pan right
    elif variant == 2:
        drift = "-on*0.6"   # pan left
    ydrift = "+on*0.5" if variant == 3 else ""

    bw, bh = width * 2, height * 2
    vf = (
        f"scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
        f"zoompan=z='min(zoom+0.0012,1.16)':d={frames}:"
        f"x='iw/2-(iw/zoom/2){drift}':y='ih/2-(ih/zoom/2){ydrift}':"
        f"s={width}x{height}:fps={fps},format=yuv420p"
    )
    logger.info(f"[kenburns/ffmpeg] {os.path.basename(image_path)} (motion {variant})")
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", image_path, "-vf", vf,
        "-t", str(int(duration)), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", output_path,
    ]
    r = _sp.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg kenburns failed: {(r.stderr or '')[-300:]}")
    return output_path


def _animate_hf_svd(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    """FREE real image-to-video via a public HuggingFace Space (Stable Video
    Diffusion). The SVD space outputs landscape 1024x576, so we reframe it to the
    scene's vertical aspect with a blurred-fill background.

    Quota: anonymous ZeroGPU is ~120s/day (~1 clip); set [app] hf_token (free HF
    account) for a higher daily allowance, or HF Pro for production volume.
    The underlying SVD call is verified working; reframe uses ffmpeg."""
    import subprocess

    from gradio_client import Client, handle_file
    from PIL import Image

    token = config.app.get("hf_token", "") or None
    space = config.app.get("hf_i2v_space", "multimodalart/stable-video-diffusion")
    motion = int(config.app.get("hf_i2v_motion", 180))
    width, height = Image.open(image_path).size

    logger.info(f"[hf_svd:i2v] animating {os.path.basename(image_path)} via {space}")
    if token:
        os.environ["HF_TOKEN"] = token
        os.environ["HUGGING_FACE_HUB_TOKEN"] = token
    client = Client(space, verbose=False)
    res = client.predict(handle_file(image_path), 0, True, motion, 8, api_name="/video")
    if isinstance(res, (list, tuple)):
        first = res[0]
        src = first.get("video") if isinstance(first, dict) else first
    elif isinstance(res, dict):
        src = res.get("video")
    else:
        src = res
    if not src or not os.path.exists(src):
        raise ValueError(f"hf_svd: no video returned: {str(res)[:200]}")

    # reframe landscape -> target vertical: blurred cover background + fitted foreground
    vf = (
        f"[0:v]split=2[bg][fg];"
        f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},boxblur=25[bg];"
        f"[fg]scale={width}:-2:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", src, "-vf", vf, "-an", "-c:v", "libx264", "-preset", "medium", output_path],
        check=True, capture_output=True,
    )
    return output_path


def _animate_seedance(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    """Image-to-video via Seedance (ByteDance) on fal.ai - the generator behind the
    viral Soviet AI trend (Cheremsha/Brdysch), so it matches that motion best.
    NOTE: untested until a fal.ai key is provided; schema follows fal's queue API."""
    api_key = config.app.get("seedance_api_key", "")
    if not api_key:
        raise ValueError("seedance_api_key is not set")
    model = config.app.get("seedance_model", "fal-ai/bytedance/seedance/v1/lite/image-to-video")
    ext = os.path.splitext(image_path)[1].lstrip(".").lower() or "png"
    data_uri = f"data:image/{ext};base64,{_image_to_base64(image_path)}"
    headers = {"Authorization": f"Key {api_key}", "Content-Type": "application/json"}
    payload = {
        "prompt": motion_prompt or "slow cinematic camera push-in, subtle natural motion",
        "image_url": data_uri,
        "resolution": config.app.get("seedance_resolution", "720p"),
        "duration": "10" if duration > 6 else "5",
    }
    logger.info(f"[seedance:i2v] animating image: {os.path.basename(image_path)}")
    r = requests.post(
        f"https://queue.fal.run/{model}", headers=headers, json=payload,
        timeout=REQUEST_TIMEOUT, proxies=config.proxy, verify=_get_tls_verify(),
    )
    if r.status_code not in (200, 201):
        raise ValueError(f"seedance submit error: {r.status_code} {r.text[:300]}")
    sub = r.json()
    status_url = sub.get("status_url")
    response_url = sub.get("response_url")
    if not status_url:
        raise ValueError(f"seedance: no status_url in response: {str(sub)[:200]}")
    start = time.time()
    max_wait = int(config.app.get("story_animate_timeout", 600))
    while time.time() - start < max_wait:
        sr = requests.get(status_url, headers=headers, timeout=REQUEST_TIMEOUT,
                          proxies=config.proxy, verify=_get_tls_verify())
        sr.raise_for_status()
        status = sr.json().get("status", "")
        if status == "COMPLETED":
            rr = requests.get(response_url, headers=headers, timeout=REQUEST_TIMEOUT,
                              proxies=config.proxy, verify=_get_tls_verify())
            rr.raise_for_status()
            data = rr.json()
            vurl = (data.get("video") or {}).get("url") or ""
            if not vurl:
                raise ValueError(f"seedance: no video url: {str(data)[:200]}")
            try:
                assert_safe_download_url(vurl)
            except ValueError as guard_err:
                raise ValueError(f"seedance i2v: {guard_err}") from guard_err
            return _download_to(vurl, output_path)
        if status in ("FAILED", "ERROR"):
            raise ValueError(f"seedance failed: {str(sr.json())[:200]}")
        time.sleep(6)
    raise TimeoutError(f"seedance i2v timeout after {max_wait}s")


def _find_video_uri(obj):
    """Recursively find a video download URI in a Veo operation response."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("uri", "videoUri", "fileUri") and isinstance(v, str) and v.startswith("http"):
                return v
            found = _find_video_uri(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_video_uri(item)
            if found:
                return found
    return None


def _animate_veo(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    """Image-to-video via Google Veo on the Gemini API (uses gemini_api_key, runs
    through the tunnel like the image provider). Best motion quality, expensive
    (~$2-6/clip). Async long-running operation.
    NOTE: needs a live test to confirm the Veo model name + response schema for the
    account; parsing is defensive."""
    api_key = config.app.get("gemini_api_key", "")
    if not api_key:
        raise ValueError("gemini_api_key is not set")
    base = (config.app.get("gemini_base_url", "")
            or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    model = config.app.get("veo_model", "veo-3.0-fast-generate-001")
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    ext = os.path.splitext(image_path)[1].lstrip(".").lower() or "png"
    if ext == "jpg":
        ext = "jpeg"
    payload = {
        "instances": [{
            "prompt": motion_prompt or "slow cinematic camera push-in, subtle natural motion",
            "image": {"bytesBase64Encoded": _image_to_base64(image_path), "mimeType": f"image/{ext}"},
        }],
        "parameters": {"aspectRatio": "9:16", "durationSeconds": (8 if duration >= 7 else (6 if duration >= 5 else 4))},
    }
    logger.info(f"[veo:i2v] animating image: {os.path.basename(image_path)}")
    r = requests.post(
        f"{base}/models/{model}:predictLongRunning", headers=headers, json=payload,
        timeout=REQUEST_TIMEOUT, proxies=config.proxy, verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"veo submit error: {r.status_code} {r.text[:300]}")
    op = r.json().get("name", "")
    if not op:
        raise ValueError(f"veo: no operation name: {str(r.json())[:200]}")
    start = time.time()
    max_wait = int(config.app.get("story_animate_timeout", 600))
    while time.time() - start < max_wait:
        time.sleep(8)
        sr = requests.get(
            f"{base}/{op}", headers=headers, timeout=REQUEST_TIMEOUT,
            proxies=config.proxy, verify=_get_tls_verify(),
        )
        sr.raise_for_status()
        data = sr.json()
        if data.get("done"):
            if data.get("error"):
                raise ValueError(f"veo failed: {str(data['error'])[:200]}")
            uri = _find_video_uri(data)
            if not uri:
                raise ValueError(f"veo: no video uri in response: {str(data)[:300]}")
            try:
                assert_safe_download_url(uri)
            except ValueError as guard_err:
                raise ValueError(f"veo i2v: {guard_err}") from guard_err
            # Authenticate via header only — never embed the key in the URL so it
            # doesn't leak into proxy/CDN/server access logs.
            return _download_to(uri, output_path, headers={"x-goog-api-key": api_key})
    raise TimeoutError(f"veo i2v timeout after {max_wait}s")


def _animate_ltx(image_path: str, motion_prompt: str, duration: int, output_path: str) -> str:
    """FREE, more dynamic image-to-video via LTX-Video (HF Space, ZeroGPU) - much
    stronger motion than SVD. Reframes the result to the scene's vertical aspect."""
    import subprocess

    from gradio_client import Client, handle_file
    from PIL import Image

    token = config.app.get("hf_token", "") or None
    space = config.app.get("hf_ltx_space", "Lightricks/ltx-video-distilled")
    width, height = Image.open(image_path).size
    if token:
        os.environ["HF_TOKEN"] = token
        os.environ["HUGGING_FACE_HUB_TOKEN"] = token
    logger.info(f"[ltx:i2v] animating {os.path.basename(image_path)} via {space}")
    client = Client(space, verbose=False)
    prompt = motion_prompt or "the scene comes alive, cinematic camera movement, people and details move naturally"
    dur = min(max(float(duration), 2.0), 5.0)
    res = client.predict(
        prompt,
        "worst quality, inconsistent motion, blurry, jittery, distorted",
        handle_file(image_path),
        None,
        768.0, 512.0,            # height_ui, width_ui (portrait, multiples of 32)
        "image-to-video",
        dur,                     # duration_ui
        9.0,                     # ui_frames_to_use
        42, True, 1.0, True,
        api_name="/image_to_video",
    )
    gv = res[0] if isinstance(res, (list, tuple)) else res
    src = gv.get("video") if isinstance(gv, dict) else gv
    if not src or not os.path.exists(src):
        raise ValueError(f"ltx: no video returned: {str(res)[:200]}")
    vf = (
        f"[0:v]split=2[bg][fg];"
        f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},boxblur=25[bg];"
        f"[fg]scale={width}:-2:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", src, "-vf", vf, "-an", "-c:v", "libx264", "-preset", "medium", output_path],
        check=True, capture_output=True,
    )
    return output_path


_ANIMATORS = {
    "kling": _animate_kling,
    "minimax": _animate_minimax,
    "seedance": _animate_seedance,
    "veo": _animate_veo,
    "hf_svd": _animate_hf_svd,
    "ltx": _animate_ltx,
}


def _hybrid_pref(scene_index: int) -> str:
    """'hybrid' mode: real i2v on the first `story_i2v_scenes` scenes (the hook,
    where retention is won), Ken Burns on the rest - keeps real motion within the
    free i2v quota."""
    n = int(config.app.get("story_i2v_scenes", 2))
    provider = config.app.get("story_i2v_provider", "hf_svd")
    return provider if scene_index <= n else "kenburns"


def _animate_providers(preferred: str = "auto") -> list:
    if preferred and preferred not in ("auto", ""):
        if preferred == "kenburns":
            return []
        return [preferred]
    order = config.app.get("story_animate_providers", ["kling", "minimax"])
    if isinstance(order, str):
        order = [p.strip() for p in order.split(",") if p.strip()]
    providers = []
    for name in order:
        if name == "kling" and config.app.get("kling_access_key", ""):
            providers.append(name)
        elif name == "minimax" and config.app.get("minimax_api_key", ""):
            providers.append(name)
        elif name == "seedance" and config.app.get("seedance_api_key", ""):
            providers.append(name)
        elif name == "hf_svd":
            providers.append(name)
    return providers


def _animate_scene(
    image_path: str,
    motion_prompt: str,
    duration: int,
    width: int,
    height: int,
    output_path: str,
    preferred: str = "auto",
) -> str:
    for name in _animate_providers(preferred):
        fn = _ANIMATORS.get(name)
        if fn is None:
            continue
        try:
            return fn(image_path, motion_prompt, duration, output_path)
        except Exception as e:
            logger.warning(f"[{name}] animation failed, trying next: {e}")
    # последний рубеж — локальный Ken Burns, он не зависит от внешних API
    return _ken_burns_clip(image_path, duration, width, height, output_path)


def _fallback_storyboard(video_script: str, scene_count: int, style_prompt: str) -> list:
    """Если LLM не вернул раскадровку — строим промпты из предложений сценария."""
    sentences = [s.strip() for s in video_script.replace("\n", " ").split(".") if s.strip()]
    if not sentences:
        sentences = [video_script.strip() or "an ancient story"]
    scenes = []
    for i in range(scene_count):
        sentence = sentences[min(i * len(sentences) // scene_count, len(sentences) - 1)]
        scenes.append(
            {
                "image_prompt": f"{sentence}, {style_prompt}",
                "motion_prompt": "slow cinematic camera push-in, subtle motion",
            }
        )
    return scenes


def generate_story_materials(
    task_id: str,
    params,
    video_script: str,
    audio_duration: float,
) -> list:
    """
    Возвращает упорядоченный список mp4-клипов сцен суммарной длительностью
    не меньше длительности озвучки. При сбое любой сцены пайплайн не падает:
    картинка оживляется локально (Ken Burns), а если не удалось получить даже
    картинку — сцена пропускается (недостающее время доберётся зацикливанием
    в combine_videos).
    """
    aspect = VideoAspect(params.video_aspect)
    width, height = aspect.to_resolution()
    clip_duration = max(3, int(params.video_clip_duration or 5))
    scene_count = max(2, min(int(math.ceil(audio_duration / clip_duration)) + 1, 16))

    style_prompt = resolve_style_prompt(getattr(params, "style_prompt", ""))
    logger.info(
        f"story pipeline: {scene_count} scenes x {clip_duration}s, style: {style_prompt[:60]}..."
    )

    scenes = llm.generate_storyboard(
        video_subject=params.video_subject,
        video_script=video_script,
        scene_count=scene_count,
        style_prompt=style_prompt,
    )
    if not scenes:
        logger.warning("LLM storyboard failed, using fallback storyboard")
        scenes = _fallback_storyboard(video_script, scene_count, style_prompt)

    if config.app.get("story_factcheck", True) and scenes:
        try:
            scenes = llm.review_storyboard(params.video_subject, video_script, scenes, style_prompt)
            logger.info(f"storyboard fact-checked / art-directed: {len(scenes)} scenes")
        except Exception as e:
            logger.warning(f"storyboard review skipped: {e}")

    task_dir = utils.task_dir(task_id)
    os.makedirs(task_dir, exist_ok=True)

    image_provider = getattr(params, "image_provider", "auto") or "auto"
    animate_provider = getattr(params, "animate_provider", "auto") or "auto"

    clip_paths = []
    for i, scene in enumerate(scenes, start=1):
        image_path = os.path.join(task_dir, f"scene-{i}.png")
        clip_path = os.path.join(task_dir, f"scene-{i}.mp4")

        if os.path.exists(clip_path) and os.path.getsize(clip_path) > 0:
            logger.info(f"scene {i}/{len(scenes)}: reusing existing clip")
            clip_paths.append(clip_path)
            continue

        logger.info(f"scene {i}/{len(scenes)}: {scene['image_prompt'][:90]}...")
        try:
            if not (os.path.exists(image_path) and os.path.getsize(image_path) > 0):
                image_gen.generate_image(
                    prompt=scene["image_prompt"],
                    output_path=image_path,
                    width=width,
                    height=height,
                    provider=image_provider,
                )
        except Exception as e:
            logger.error(f"scene {i}: image generation failed, skipping scene: {e}")
            continue

        try:
            _animate_scene(
                image_path=image_path,
                motion_prompt=scene.get("motion_prompt", ""),
                duration=clip_duration,
                width=width,
                height=height,
                output_path=clip_path,
                preferred=(_hybrid_pref(i) if animate_provider == "hybrid" else animate_provider),
            )
            clip_paths.append(clip_path)
        except Exception as e:
            logger.error(f"scene {i}: animation failed, skipping scene: {e}")

    logger.success(f"story materials ready: {len(clip_paths)}/{len(scenes)} scene clips")
    return clip_paths


def assemble_ffmpeg(clips, audio_file, subtitle_path, output_file, width, height,
                    transition="dissolve", trans_dur=0.7):
    """Memory-light final assembly via ffmpeg (avoids the moviepy OOM): normalize
    each scene clip, join with dissolve transitions (the dreamy steklovata feel)
    or hard cuts, burn subtitles, mux audio, trim to audio length."""
    import subprocess

    clips = [c for c in clips if c and os.path.exists(c)]
    if not clips:
        raise ValueError("assemble_ffmpeg: no clips")

    def _dur(f):
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", f],
            capture_output=True, text=True,
        ).stdout.strip()
        try:
            return float(out)
        except Exception:
            return 5.0

    cmd = ["ffmpeg", "-y"]
    for c in clips:
        cmd += ["-i", c]
    ai = len(clips)
    have_audio = bool(audio_file and os.path.exists(audio_file))
    if have_audio:
        cmd += ["-i", audio_file]

    fc = []
    for i in range(len(clips)):
        fc.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps=30,format=yuv420p,setsar=1[n{i}]"
        )
    if transition == "dissolve" and len(clips) > 1:
        durs = [_dur(c) for c in clips]
        prev, off = "n0", 0.0
        for i in range(1, len(clips)):
            off += durs[i - 1] - trans_dur
            lbl = f"vx{i}"
            fc.append(f"[{prev}][n{i}]xfade=transition=dissolve:duration={trans_dur}:offset={off:.3f}[{lbl}]")
            prev = lbl
        vlast = prev
    else:
        ins = "".join(f"[n{i}]" for i in range(len(clips)))
        fc.append(f"{ins}concat=n={len(clips)}:v=1:a=0[vc]")
        vlast = "vc"

    if subtitle_path and os.path.exists(subtitle_path):
        sp = subtitle_path.replace(":", "\\:")
        fc.append(f"[{vlast}]subtitles='{sp}'[vout]")
        vmap = "[vout]"
    else:
        vmap = f"[{vlast}]"

    cmd += ["-filter_complex", ";".join(fc), "-map", vmap]
    if have_audio:
        cmd += ["-map", f"{ai}:a", "-shortest", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", output_file]

    logger.info(f"[assemble_ffmpeg] {len(clips)} clips, transition={transition} -> {os.path.basename(output_file)}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg assemble failed: {(r.stderr or '')[-300:]}")
    return output_file
