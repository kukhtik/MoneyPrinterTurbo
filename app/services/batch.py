"""
Batch pipeline: generate N story videos for a niche and schedule them on YouTube
using native publishAt slots (one publish per interval). Headless-friendly - the
WebUI panel and the CLI below both call generate_and_schedule().

Each item is independent: a failure on one topic is logged and skipped, the rest
continue. Requires the Gemini tunnel up (generation) and a cached YouTube token
(scheduling) - see app.services.youtube_upload.
"""

import datetime
import sys

from loguru import logger

from app.models.schema import VideoAspect, VideoParams
from app.services import llm, youtube_upload
from app.services import task as tm


def _rfc3339(dt: datetime.datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_and_schedule(
    topics,
    start_utc: datetime.datetime,
    interval_hours: int = 24,
    voice_name: str = "gemini:Charon-Male",
    style_prompt: str = "",
    video_aspect: str = "portrait",
    privacy: str = "private",
    upload: bool = True,
    on_log=None,
) -> list:
    """Generate one video per topic and (optionally) schedule each on YouTube.

    Returns a list of per-item dicts: {topic, video, title, publish_at, url|error}.
    """

    def log(msg: str):
        logger.info(msg)
        if on_log:
            try:
                on_log(msg)
            except Exception:
                pass

    aspect = (
        VideoAspect.portrait.value if video_aspect == "portrait" else VideoAspect.landscape.value
    )
    results = []
    total = len(topics)
    for i, topic in enumerate(topics):
        publish_at = _rfc3339(start_utc + datetime.timedelta(hours=interval_hours * i))
        log(f"[{i + 1}/{total}] generating: {topic}")
        params = VideoParams(
            video_subject=topic,
            video_aspect=aspect,
            video_source="story",
            image_provider="auto",
            animate_provider="kenburns",
            music_mode="random",
            voice_name=voice_name,
            video_language="en",
            video_clip_duration=5,
            video_count=1,
        )
        if style_prompt:
            params.style_prompt = style_prompt

        try:
            res = tm.start(task_id=f"batch-{i + 1:02d}", params=params)
        except Exception as e:
            log(f"  generation FAILED: {e}")
            results.append({"topic": topic, "error": f"generation: {e}"})
            continue

        videos = (res or {}).get("videos") or []
        if not videos:
            log("  no video produced, skipping")
            results.append({"topic": topic, "error": "no video produced"})
            continue
        vfile = videos[0]

        try:
            md = llm.generate_social_metadata(
                topic, res.get("script", ""), language="English", platform="youtube_shorts"
            )
        except Exception:
            md = {"title": topic, "caption": "", "hashtags": []}
        title = (md.get("title") or topic)[:100]
        hashtags = [h.lstrip("#") for h in (md.get("hashtags") or [])]
        hash_line = " ".join("#" + t.replace(" ", "") for t in hashtags[:3])
        description = ((md.get("caption") or res.get("script", "")) + "\n\n" + hash_line + " #Shorts").strip()

        entry = {"topic": topic, "video": vfile, "title": title, "publish_at": publish_at}
        if upload:
            try:
                info = youtube_upload.upload_video(
                    file_path=vfile,
                    title=title,
                    description=description,
                    tags=hashtags,
                    privacy=privacy,
                    publish_at=publish_at,
                )
                entry["url"] = info.get("url")
                log(f"  scheduled for {publish_at}: {info.get('url')}")
            except Exception as e:
                entry["error"] = f"upload: {e}"
                log(f"  upload FAILED: {e}")
        else:
            log(f"  generated (upload skipped): {vfile}")
        results.append(entry)

    return results


if __name__ == "__main__":
    # usage: python -m app.services.batch "<niche>" <count> <start_utc:YYYY-MM-DDTHH:MM> [interval_hours] [voice]
    if len(sys.argv) < 4:
        print('usage: python -m app.services.batch "<niche>" <count> <YYYY-MM-DDTHH:MM utc> [interval_hours] [voice]')
        raise SystemExit(1)
    niche = sys.argv[1]
    count = int(sys.argv[2])
    start = datetime.datetime.strptime(sys.argv[3], "%Y-%m-%dT%H:%M")
    interval = int(sys.argv[4]) if len(sys.argv) > 4 else 24
    voice = sys.argv[5] if len(sys.argv) > 5 else "gemini:Charon-Male"
    topics = llm.generate_video_topics(niche, count)
    print("topics:")
    for t in topics:
        print("  -", t)
    out = generate_and_schedule(topics, start, interval, voice_name=voice, on_log=print)
    print("=== results ===")
    for r in out:
        print(r)
