"""
AI Background Music Generation Service
Generates an ambient/nasheed-style background track for the story pipeline.

Primary provider: MiniMax music API (reuses existing minimax_api_key).
On any failure the caller should fall back to the local BGM library
(resource/songs) — generate_bgm() returns "" instead of raising.
"""

import os
import time

import requests
from loguru import logger

from app.config import config
from app.utils import utils

REQUEST_TIMEOUT = (30, 300)

# Музыкальные модели MiniMax требуют lyrics; для фоновой инструментальной
# дорожки используем теги секций без слов.
_INSTRUMENTAL_LYRICS = "[Intro]\n\n[Verse]\n\n[Bridge]\n\n[Outro]"

DEFAULT_MUSIC_PROMPT = (
    "Emotional ambient background music for a spiritual storytelling video, "
    "soft atmospheric pads, gentle low percussion, middle-eastern mood, "
    "no vocals, calm, cinematic, meditative"
)


def _get_tls_verify() -> bool:
    tls_verify = config.app.get("tls_verify", True)
    if isinstance(tls_verify, str):
        tls_verify = tls_verify.strip().lower() not in ("0", "false", "no", "off")
    return bool(tls_verify)


def _minimax_music(prompt: str, output_path: str) -> str:
    api_key = config.app.get("minimax_api_key", "")
    if not api_key:
        raise ValueError("minimax_api_key is not set")
    base_url = (config.app.get("minimax_base_url", "") or "https://api.minimax.io/v1").rstrip("/")
    model = config.app.get("minimax_music_model", "music-1.5")

    payload = {
        "model": model,
        "prompt": prompt[:300],
        "lyrics": _INSTRUMENTAL_LYRICS,
        "audio_setting": {
            "sample_rate": 44100,
            "bitrate": 256000,
            "format": "mp3",
        },
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    logger.info(f"[minimax:{model}] generating music: {prompt[:80]}...")
    r = requests.post(
        f"{base_url}/music_generation",
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT,
        proxies=config.proxy,
        verify=_get_tls_verify(),
    )
    if r.status_code != 200:
        raise ValueError(f"minimax music error: {r.status_code} {r.text[:300]}")
    resp = r.json()
    base_resp = resp.get("base_resp", {})
    if base_resp.get("status_code", 0) != 0:
        raise ValueError(f"minimax music error: {base_resp.get('status_msg')}")

    data = resp.get("data", {}) or {}
    audio = data.get("audio", "")
    if not audio:
        raise ValueError("minimax music returned no audio")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    if audio.startswith("http"):
        ar = requests.get(
            audio, timeout=REQUEST_TIMEOUT, proxies=config.proxy, verify=_get_tls_verify()
        )
        ar.raise_for_status()
        content = ar.content
    else:
        # MiniMax возвращает аудио hex-строкой
        content = bytes.fromhex(audio)

    with open(output_path, "wb") as f:
        f.write(content)
    if os.path.getsize(output_path) < 10 * 1024:
        raise ValueError("generated music file is suspiciously small")
    return output_path


def generate_bgm(task_id: str, prompt: str = "") -> str:
    """
    Генерирует фоновую музыку и сохраняет её в resource/songs
    (get_bgm_file принимает файлы только из этой директории).

    Возвращает путь к mp3 либо "" при любой ошибке — вызывающая сторона
    в этом случае использует обычный random-BGM из локальной библиотеки.
    """
    prompt = (prompt or "").strip() or config.app.get(
        "story_music_prompt", DEFAULT_MUSIC_PROMPT
    )
    output_path = os.path.join(utils.song_dir(), f"ai-bgm-{task_id}.mp3")

    # повторно используем уже сгенерированный трек при перезапуске задачи
    if os.path.exists(output_path) and os.path.getsize(output_path) > 10 * 1024:
        logger.info(f"reusing generated bgm: {output_path}")
        return output_path

    start = time.time()
    try:
        path = _minimax_music(prompt, output_path)
        logger.success(f"bgm generated in {time.time() - start:.0f}s: {path}")
        return path
    except Exception as e:
        logger.warning(f"AI music generation failed, falling back to local BGM: {e}")
        return ""
