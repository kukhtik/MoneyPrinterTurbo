import math
import re
from os import path

from loguru import logger

from app.config import config
from app.models import const
from app.models.schema import VideoConcatMode, VideoParams
from app.services import llm, material, music_gen, story, subtitle, video, voice, upload_post
from app.services import research
from app.services import prompts as prompts_svc
from app.services import state as sm
from app.utils import utils


def generate_script(task_id, params):
    logger.info("\n\n## generating video script")
    # Scope per-genre prompt overrides for the whole task (no-op if no genre).
    prompts_svc.set_active_genre(getattr(params, "genre_id", None))
    video_script = params.video_script.strip()
    if not video_script:
        fiction = bool(getattr(params, "fiction", False))
        # Factual story: ground the narration in a Wikipedia source (documentary
        # prompt). Skipped when fiction=True, and falls back to the creative path
        # if no article is found or research fails.
        if params.video_source == "story" and not fiction:
            try:
                fact = research.research_topic(params.video_subject)
            except Exception as e:
                logger.warning(f"research failed, using creative script: {e}")
                fact = None
            if fact and fact.get("extract"):
                logger.info(f"[documentary] grounding in: {fact.get('url')}")
                video_script = llm.generate_documentary_script(
                    fact.get("title") or params.video_subject,
                    fact.get("extract", ""),
                    params.video_language or "English",
                )
        if not video_script:
            # Fiction, non-story source, or no article → creative script. The
            # story system prompt is editable via the "long_form" prompt template.
            custom_system_prompt = params.custom_system_prompt
            if params.video_source == "story" and not custom_system_prompt.strip():
                custom_system_prompt = (
                    prompts_svc.get_prompt("long_form") or llm.DEFAULT_STORY_SYSTEM_PROMPT
                )
            video_script = llm.generate_script(
                video_subject=params.video_subject,
                language=params.video_language,
                paragraph_number=params.paragraph_number,
                video_script_prompt=params.video_script_prompt,
                custom_system_prompt=custom_system_prompt,
            )
    else:
        logger.debug(f"video script: \n{video_script}")

    if not video_script:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        logger.error("failed to generate video script.")
        return None

    return video_script


def generate_terms(task_id, params, video_script):
    logger.info("\n\n## generating video terms")
    video_terms = params.video_terms
    if not video_terms:
        video_terms = llm.generate_terms(
            video_subject=params.video_subject, video_script=video_script, amount=5
        )
    else:
        if isinstance(video_terms, str):
            video_terms = [term.strip() for term in re.split(r"[,，]", video_terms)]
        elif isinstance(video_terms, list):
            video_terms = [term.strip() for term in video_terms]
        else:
            raise ValueError("video_terms must be a string or a list of strings.")

        logger.debug(f"video terms: {utils.to_json(video_terms)}")

    if not video_terms:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        logger.error("failed to generate video terms.")
        return None

    return video_terms


def save_script_data(task_id, video_script, video_terms, params):
    script_file = path.join(utils.task_dir(task_id), "script.json")
    script_data = {
        "script": video_script,
        "search_terms": video_terms,
        "params": params,
    }

    with open(script_file, "w", encoding="utf-8") as f:
        f.write(utils.to_json(script_data))


def resolve_custom_audio_file(task_id, custom_audio_file):
    """Resolve a caller-supplied audio path inside the task or upload root.

    API clients may only reference files they uploaded (storage/temp) or files
    the task itself produced. Absolute paths elsewhere on the host are refused
    so the endpoint cannot be used as an arbitrary local-file reader.
    """
    requested = (custom_audio_file or "").strip()
    if not requested:
        return ""

    project_root = path.realpath(utils.root_dir())
    allowed_roots = (
        path.realpath(utils.task_dir(task_id)),
        path.realpath(utils.storage_dir("temp", create=False)),
    )

    candidate = requested if path.isabs(requested) else path.join(project_root, requested)
    candidate = path.realpath(candidate)

    for root in allowed_roots:
        try:
            inside_root = path.commonpath([root, candidate]) == root
        except ValueError:
            inside_root = False
        if inside_root:
            if not path.isfile(candidate):
                raise ValueError(
                    "custom audio file does not exist or is not a file"
                )
            return candidate

    raise ValueError(
        "custom audio file must be stored within the task or upload directory"
    )


def generate_audio(task_id, params, video_script):
    '''
    Generate audio for the video script.
    If a custom audio file is provided, it will be used directly.
    There will be no subtitle maker object returned in this case.
    Otherwise, TTS will be used to generate the audio.
    Returns:
        - audio_file: path to the generated or provided audio file
        - audio_duration: duration of the audio in seconds
        - sub_maker: subtitle maker object if TTS is used, None otherwise
    '''
    logger.info("\n\n## generating audio")
    # /audio 和 /subtitle 请求模型不包含 custom_audio_file，
    # 这里统一做兼容读取，避免直调接口时抛属性错误。
    requested_custom_audio_file = getattr(params, "custom_audio_file", None)
    try:
        custom_audio_file = resolve_custom_audio_file(
            task_id, requested_custom_audio_file
        )
    except ValueError as exc:
        logger.warning(f"ignoring custom audio file: {exc}")
        custom_audio_file = ""
    if not custom_audio_file:
        if requested_custom_audio_file:
            logger.warning(
                f"custom audio file not usable: {requested_custom_audio_file}, using TTS to generate audio."
            )
        else:
            logger.info("no custom audio file provided, using TTS to generate audio.")
        audio_file = path.join(utils.task_dir(task_id), "audio.mp3")
        sub_maker = voice.tts(
            text=video_script,
            voice_name=voice.parse_voice_name(params.voice_name),
            voice_rate=params.voice_rate,
            voice_file=audio_file,
        )
        if sub_maker is None:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error(
                """failed to generate audio:
1. check if the language of the voice matches the language of the video script.
2. check if the network is available. If you are in China, it is recommended to use a VPN and enable the global traffic mode.
            """.strip()
            )
            return None, None, None
        audio_duration = math.ceil(voice.get_audio_duration(sub_maker))
        if audio_duration == 0:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error("failed to get audio duration.")
            return None, None, None
        return audio_file, audio_duration, sub_maker
    else:
        logger.info(f"using custom audio file: {custom_audio_file}")
        audio_duration = voice.get_audio_duration(custom_audio_file)
        if audio_duration == 0:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error("failed to get audio duration from custom audio file.")
            return None, None, None
        return custom_audio_file, audio_duration, None

def generate_subtitle(task_id, params, video_script, sub_maker, audio_file):
    '''
    Generate subtitle for the video script.
    If subtitle generation is disabled or no subtitle maker is provided, it will return an empty string.
    Otherwise, it will generate the subtitle using the specified provider.
    Returns:
        - subtitle_path: path to the generated subtitle file
    '''
    logger.info("\n\n## generating subtitle")
    if not params.subtitle_enabled or sub_maker is None:
        return ""

    subtitle_path = path.join(utils.task_dir(task_id), "subtitle.srt")
    subtitle_provider = config.app.get("subtitle_provider", "edge").strip().lower()
    logger.info(f"\n\n## generating subtitle, provider: {subtitle_provider}")

    subtitle_fallback = False
    if subtitle_provider == "edge":
        voice.create_subtitle(
            text=video_script, sub_maker=sub_maker, subtitle_file=subtitle_path
        )
        if not path.exists(subtitle_path):
            subtitle_fallback = True
            logger.warning("subtitle file not found, fallback to whisper")

    if subtitle_provider == "whisper" or subtitle_fallback:
        subtitle.create(audio_file=audio_file, subtitle_file=subtitle_path)
        logger.info("\n\n## correcting subtitle")
        subtitle.correct(subtitle_file=subtitle_path, video_script=video_script)

    subtitle_lines = subtitle.file_to_subtitles(subtitle_path)
    if not subtitle_lines:
        logger.warning(f"subtitle file is invalid: {subtitle_path}")
        return ""

    return subtitle_path


def get_video_materials(task_id, params, video_terms, audio_duration, video_script=""):
    if params.video_source == "story":
        logger.info("\n\n## generating story scene clips (AI images + animation)")
        scene_clips = story.generate_story_materials(
            task_id=task_id,
            params=params,
            video_script=video_script,
            audio_duration=audio_duration,
        )
        if not scene_clips:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error(
                "failed to generate story scene clips, check image/video provider keys."
            )
            return None
        return scene_clips
    if params.video_source == "local":
        logger.info("\n\n## preprocess local materials")
        materials = video.preprocess_video(
            materials=params.video_materials, clip_duration=params.video_clip_duration
        )
        if not materials:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error(
                "no valid materials found, please check the materials and try again."
            )
            return None
        return [material_info.url for material_info in materials]
    else:
        logger.info(f"\n\n## downloading videos from {params.video_source}")
        downloaded_videos = material.download_videos(
            task_id=task_id,
            search_terms=video_terms,
            source=params.video_source,
            video_aspect=params.video_aspect,
            video_contact_mode=params.video_concat_mode,
            audio_duration=audio_duration * params.video_count,
            max_clip_duration=params.video_clip_duration,
        )
        if not downloaded_videos:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            logger.error(
                "failed to download videos, maybe the network is not available. if you are in China, please use a VPN."
            )
            return None
        return downloaded_videos


def generate_final_videos(
    task_id, params, downloaded_videos, audio_file, subtitle_path
):
    final_video_paths = []
    combined_video_paths = []
    video_concat_mode = (
        params.video_concat_mode if params.video_count == 1 else VideoConcatMode.random
    )
    video_transition_mode = params.video_transition_mode

    _progress = 50
    for i in range(params.video_count):
        index = i + 1
        combined_video_path = path.join(
            utils.task_dir(task_id), f"combined-{index}.mp4"
        )
        final_video_path = path.join(utils.task_dir(task_id), f"final-{index}.mp4")
        if config.app.get("assembler", "") == "ffmpeg":
            from app.services import story as _story
            from app.models.schema import VideoAspect as _VA
            _w, _h = _VA(params.video_aspect).to_resolution()
            logger.info(f"\n\n## assembling (ffmpeg) video: {index} => {final_video_path}")
            _story.assemble_ffmpeg(
                downloaded_videos, audio_file, subtitle_path, final_video_path, _w, _h,
                transition=config.app.get("story_transition", "dissolve"),
            )
            final_video_paths.append(final_video_path)
            combined_video_paths.append(final_video_path)
            _progress += 50 / params.video_count
            sm.state.update_task(task_id, progress=_progress)
            continue

        logger.info(f"\n\n## combining video: {index} => {combined_video_path}")
        video.combine_videos(
            combined_video_path=combined_video_path,
            video_paths=downloaded_videos,
            audio_file=audio_file,
            video_aspect=params.video_aspect,
            video_concat_mode=video_concat_mode,
            video_transition_mode=video_transition_mode,
            max_clip_duration=params.video_clip_duration,
            threads=params.n_threads,
        )

        _progress += 50 / params.video_count / 2
        sm.state.update_task(task_id, progress=_progress)

        logger.info(f"\n\n## generating video: {index} => {final_video_path}")
        video.generate_video(
            video_path=combined_video_path,
            audio_path=audio_file,
            subtitle_path=subtitle_path,
            output_file=final_video_path,
            params=params,
        )

        _progress += 50 / params.video_count / 2
        sm.state.update_task(task_id, progress=_progress)

        final_video_paths.append(final_video_path)
        combined_video_paths.append(combined_video_path)

    return final_video_paths, combined_video_paths


def _log(task_id: str, line: str) -> None:
    """Append a concise log line to the task's ring buffer (non-blocking)."""
    try:
        sm.state.append_task_log(task_id, line)
    except Exception:
        # Never let log emission crash the pipeline.
        pass


def start(task_id, params: VideoParams, stop_at: str = "video"):
    """Run the pipeline and make unexpected failures queryable."""
    try:
        return _run_pipeline(task_id, params, stop_at=stop_at)
    except Exception as exc:
        logger.exception(
            f"unexpected task pipeline failure, task_id: {task_id}, error: {exc}"
        )
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        _log(
            task_id,
            f"ERROR: unexpected pipeline failure: {type(exc).__name__}: {exc}",
        )
        return None


def _run_pipeline(task_id, params: VideoParams, stop_at: str = "video"):
    logger.info(f"start task: {task_id}, stop_at: {stop_at}")
    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=5)
    _log(task_id, "Task started")

    # 1. Generate script
    _log(task_id, "Generating video script...")
    video_script = generate_script(task_id, params)
    if not video_script or "Error: " in video_script:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        _log(task_id, "ERROR: failed to generate video script")
        return

    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=10)
    _log(task_id, "Script generated")

    if stop_at == "script":
        sm.state.update_task(
            task_id, state=const.TASK_STATE_COMPLETE, progress=100, script=video_script
        )
        _log(task_id, "Done (stop_at=script)")
        return {"script": video_script}

    # 2. Generate terms
    # story-режим не ищет сток-видео — поисковые термины ему не нужны.
    video_terms = ""
    if params.video_source not in ("local", "story"):
        _log(task_id, "Generating search terms...")
        video_terms = generate_terms(task_id, params, video_script)
        if not video_terms:
            sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
            _log(task_id, "ERROR: failed to generate search terms")
            return
        _log(task_id, f"Search terms generated: {len(video_terms)} terms")

    save_script_data(task_id, video_script, video_terms, params)

    if stop_at == "terms":
        sm.state.update_task(
            task_id, state=const.TASK_STATE_COMPLETE, progress=100, terms=video_terms
        )
        _log(task_id, "Done (stop_at=terms)")
        return {"script": video_script, "terms": video_terms}

    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=20)

    # 3. Generate audio
    _log(task_id, "Generating audio...")
    audio_file, audio_duration, sub_maker = generate_audio(
        task_id, params, video_script
    )
    if not audio_file:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        _log(task_id, "ERROR: failed to generate audio")
        return

    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=30)
    _log(task_id, f"Audio generated ({audio_duration}s)")

    if stop_at == "audio":
        sm.state.update_task(
            task_id,
            state=const.TASK_STATE_COMPLETE,
            progress=100,
            audio_file=audio_file,
        )
        _log(task_id, "Done (stop_at=audio)")
        return {"audio_file": audio_file, "audio_duration": audio_duration}

    # 4. Generate subtitle
    _log(task_id, "Generating subtitle...")
    subtitle_path = generate_subtitle(
        task_id, params, video_script, sub_maker, audio_file
    )
    if subtitle_path:
        _log(task_id, "Subtitle generated")
    else:
        _log(task_id, "Subtitle skipped or unavailable")

    if stop_at == "subtitle":
        sm.state.update_task(
            task_id,
            state=const.TASK_STATE_COMPLETE,
            progress=100,
            subtitle_path=subtitle_path,
        )
        _log(task_id, "Done (stop_at=subtitle)")
        return {"subtitle_path": subtitle_path}

    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=40)

    # 5. Get video materials
    _log(task_id, f"Fetching video materials (source={params.video_source})...")
    downloaded_videos = get_video_materials(
        task_id, params, video_terms, audio_duration, video_script=video_script
    )
    if not downloaded_videos:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        _log(task_id, "ERROR: failed to fetch video materials")
        return

    _log(task_id, f"Materials ready: {len(downloaded_videos)} clips")

    if stop_at == "materials":
        sm.state.update_task(
            task_id,
            state=const.TASK_STATE_COMPLETE,
            progress=100,
            materials=downloaded_videos,
        )
        _log(task_id, "Done (stop_at=materials)")
        return {"materials": downloaded_videos}

    sm.state.update_task(task_id, state=const.TASK_STATE_PROCESSING, progress=50)

    # 仅完整视频生成流程才需要处理视频拼接模式；
    # 这样可以避免 /subtitle 和 /audio 这类请求访问不存在的字段。
    if type(params.video_concat_mode) is str:
        params.video_concat_mode = VideoConcatMode(params.video_concat_mode)

    if params.video_source == "story":
        # сцены должны идти строго по сценарию
        params.video_concat_mode = VideoConcatMode.sequential

        # фоновая музыка: ai / random / none
        music_mode = (getattr(params, "music_mode", "ai") or "ai").strip().lower()
        if music_mode == "none":
            params.bgm_type = ""
        elif music_mode == "ai":
            _log(task_id, "Generating background music (AI)...")
            bgm_path = music_gen.generate_bgm(
                task_id=task_id, prompt=getattr(params, "music_prompt", "")
            )
            if bgm_path:
                params.bgm_file = bgm_path
                _log(task_id, "Background music generated")
            # при сбое генерации остаётся стандартный random из resource/songs

    # 6. Generate final videos
    _log(task_id, "Assembling final video(s)...")
    final_video_paths, combined_video_paths = generate_final_videos(
        task_id, params, downloaded_videos, audio_file, subtitle_path
    )

    if not final_video_paths:
        sm.state.update_task(task_id, state=const.TASK_STATE_FAILED)
        _log(task_id, "ERROR: failed to generate final videos")
        return

    logger.success(
        f"task {task_id} finished, generated {len(final_video_paths)} videos."
    )
    _log(task_id, f"Video(s) generated: {len(final_video_paths)} file(s)")

    # 6b. Write a YouTube metadata sidecar next to each final video so manual
    #     upload is copy-paste: title / description / tags + a Studio checklist.
    try:
        _meta = llm.generate_social_metadata(
            video_subject=params.video_subject,
            video_script=video_script or "",
            language=params.video_language or "English",
            platform="youtube_shorts",
        )
        _title = (_meta.get("title") or params.video_subject or "")[:100]
        _caption = _meta.get("caption") or ""
        _tags_list = _meta.get("hashtags") or []
        _tags = ", ".join(h.lstrip("#") for h in _tags_list)
        _desc = _caption.strip()
        _hash_line = " ".join(_tags_list)
        if "#Shorts" not in _hash_line and "#shorts" not in _hash_line:
            _hash_line = (_hash_line + " #Shorts").strip()
        if _hash_line:
            _desc = (_desc + "\n\n" + _hash_line).strip()
        _sidecar = (
            "=== YouTube: \u0432\u0441\u0442\u0430\u0432\u044c \u0432 Studio \u043f\u0440\u0438 \u0440\u0443\u0447\u043d\u043e\u0439 \u0437\u0430\u0433\u0440\u0443\u0437\u043a\u0435 ===\n\n"
            f"TITLE ({len(_title)}/100):\n{_title}\n\n"
            f"DESCRIPTION:\n{_desc}\n\n"
            f"TAGS (\u0447\u0435\u0440\u0435\u0437 \u0437\u0430\u043f\u044f\u0442\u0443\u044e):\n{_tags}\n\n"
            "--- Studio ---\n"
            "\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f: People & Blogs / Education\n"
            "\u0410\u0443\u0434\u0438\u0442\u043e\u0440\u0438\u044f: No, it's not made for kids\n"
            "\u0412\u0438\u0434\u0438\u043c\u043e\u0441\u0442\u044c: Public / Unlisted / Schedule\n"
            "\u0412\u0435\u0440\u0442\u0438\u043a\u0430\u043b\u044c\u043d\u043e\u0435 <60\u0441 -> Short \u0430\u0432\u0442\u043e\u043c\u0430\u0442\u0438\u0447\u0435\u0441\u043a\u0438\n"
        )
        for _vp in final_video_paths:
            _scp = path.splitext(_vp)[0] + ".youtube.txt"
            with open(_scp, "w", encoding="utf-8") as _fh:
                _fh.write(_sidecar)
        _log(task_id, "YouTube metadata sidecar written (.youtube.txt)")
    except Exception as _e:
        logger.warning(f"metadata sidecar failed: {_e}")

    # 7. Cross-post to TikTok/Instagram (if enabled)
    cross_post_results = []
    if upload_post.upload_post_service.is_configured() and upload_post.upload_post_service.auto_upload:
        logger.info("\n\n## cross-posting videos to TikTok/Instagram")
        _log(task_id, "Cross-posting to social media...")
        for video_path in final_video_paths:
            result = upload_post.cross_post_video(
                video_path=video_path,
                title=params.video_subject or "Check out this video! #shorts #viral"
            )
            cross_post_results.append(result)
            if result.get('success'):
                logger.info(f"✅ Cross-posted: {video_path}")
                _log(task_id, f"Cross-posted: {path.basename(video_path)}")
            else:
                logger.warning(f"⚠️ Failed to cross-post: {video_path} - {result.get('error', 'Unknown error')}")
                _log(task_id, f"Cross-post failed: {result.get('error', 'unknown error')}")

    kwargs = {
        "video_subject": params.video_subject,
        "videos": final_video_paths,
        "combined_videos": combined_video_paths,
        "script": video_script,
        "terms": video_terms,
        "audio_file": audio_file,
        "audio_duration": audio_duration,
        "subtitle_path": subtitle_path,
        "materials": downloaded_videos,
        "cross_post_results": cross_post_results if cross_post_results else None,
    }
    sm.state.update_task(
        task_id, state=const.TASK_STATE_COMPLETE, progress=100, **kwargs
    )
    _log(task_id, "Task complete")
    return kwargs


if __name__ == "__main__":
    task_id = "task_id"
    params = VideoParams(
        video_subject="金钱的作用",
        voice_name="zh-CN-XiaoyiNeural-Female",
        voice_rate=1.0,
    )
    start(task_id, params, stop_at="video")
