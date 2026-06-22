# MoneyPrinterTurbo — Cloud-API Cost Analysis: Shorts vs Long-Form

> **Generated:** 2026-06-22 · automated Phase 1 analysis.
> Pure cloud-API cost model. Pricing researched & cited as of 2026-06-22; some
> third-party figures had source variance (esp. Azure Neural HD $22 vs $30 — note
> edge-tts is the free default, so TTS rarely drives cost). All assumptions are
> spelled out so the math is auditable.

---

## Part 1 — Per-Video API Call Profile (from source)

- **LLM** (`llm.py`, `task.py`): script gen, search-terms, storyboard (story mode), optional storyboard review, optional social metadata. **Critical:** `DEFAULT_STORY_SYSTEM_PROMPT` hardcodes "40-55 seconds, ~85-130 words"; `generate_script()` has **no duration parameter** → long-form is architecturally absent.
- **TTS** (`voice.py`): edge-tts = **free**; Azure Neural = per-char; OpenAI TTS = per-char.
- **Subtitles** (`subtitle.py`): edge cues = free; faster-whisper = **local compute, no API cost**.
- **Stock footage** (`material.py`): Pexels/Pixabay = **free** (rate-limited).
- **Story-mode AI images** (`image_gen.py`): Pollinations = free (Flux); OpenAI/MiniMax/Kling/Nano-Banana = paid per image.
- **Story-mode i2v** (`story.py`): Veo (`veo-3.0-fast-generate-001`, durations 4/6/8s), Kling (`kling-v1-6`, 5/10s), MiniMax (`MiniMax-Hailuo-2.3`, 6/10s). **Ken Burns** (`_ken_burns_clip`) = free/local. `_hybrid_pref` reserves real i2v for the first `story_i2v_scenes` (default 2) scenes, Ken Burns for the rest.
- **Music** (`music_gen.py`): local BGM = free; MiniMax Music = $0.15/track.

**Scene-count formula** (`story.py:583-586`):
```python
clip_duration = max(3, int(params.video_clip_duration or 5))   # default 5s
scene_count = max(2, min(ceil(audio_duration / clip_duration) + 1, 16))  # HARD CAP 16
```

## Part 2 — Assumptions

| # | Parameter | Shorts (45s) | Long (12.5 min / 750s) |
|---|---|---|---|
| A1 | Audio duration | 45s | 750s |
| A3 | scene_count | ceil(45/5)+1 = 10 | ceil(750/5)+1 = 151 → **clamped to 16** |
| A4 | Narration chars | ~450 | ~7,500 |
| A9 | LLM tokens (story+review) | ~4,000 in / ~1,900 out | ~22,000 in / ~28,800 out |
| A10 | Images (1/scene) | 10 | 16 (ceiling) |
| A11 | i2v clips — Premium | 10 | 16 |
| A12 | i2v clips — Hybrid | 2 | 2 |
| A14 | Veo clip seconds | 6s | 6s |

## Part 3 — Current Pricing (2026-06-22, cited)

| Service | Price | Source |
|---|---|---|
| Veo 3.1 Fast (720p) | $0.10/sec | ai.google.dev/gemini-api/docs/pricing (2026-06-18) |
| Veo 3.1 Standard | $0.40/sec | same |
| Kling 3.0 Std (5s) | ~$0.42/clip | Kling docs (June 2026) |
| MiniMax Hailuo-2.3-Fast (6s) | $0.19/clip | platform.minimax.io (2026-06-22) |
| MiniMax Hailuo-2.3 (6s) | $0.28/clip | same |
| MiniMax Music-2.6 | $0.15/track | same |
| OpenAI GPT-4o | $2.50 in / $10.00 out per 1M tok | costgoat.com (2026-06-14) |
| OpenAI GPT-4o-mini | $0.15 in / $0.60 out per 1M tok | same |
| Gemini 2.5 Flash-Lite | $0.10 in / $0.40 out per 1M tok | ai.google.dev (2026-06-18) |
| OpenAI TTS tts-1 | $15.00/1M chars | costgoat.com (May 2026) |
| Azure Neural TTS | ~$15-16/1M chars | MS Learn quotas (2026-06-18) |
| Azure Neural HD | $22/1M chars (↓ from $30, Mar 2026) | MS TechCommunity (2026-03-31) |
| edge-tts | **Free** | open-source |
| Pexels / Pixabay | **Free** (200/hr · 100/60s) | official docs |
| Pollinations (Flux) | **Free** (anon, watermark; $1≈1 Pollen for premium) | POLLEN_FAQ.md |
| OpenAI gpt-image-1 (1024×1536) | ~$0.040/image | OpenAI (June 2026) |
| faster-whisper | **Free** (local) | — |

> **⚠ Migration note:** `veo-3.0-fast-generate-001` (hardcoded `story.py:401`) is slated for shutdown ~2026-06-30. Migrate to `veo-3.1-fast-generate-preview` (same $0.10/sec) and move the model name to config.

## Part 4 — Cost Tables

**Tiers:** Budget = edge-tts + stock/Ken Burns + GPT-4o-mini + local BGM. Mid (Hybrid) = edge-tts + Pollinations + Veo Fast on 2 hook scenes + Ken Burns rest. Premium = Azure Neural + gpt-image-1 + Veo Fast on ALL scenes + GPT-4o + AI music.

### $/video
| Tier | Shorts (45s) | Long (12.5 min) |
|---|---|---|
| **Budget** | ~$0.002 | ~$0.021 |
| **Mid — Veo hybrid (2 clips)** | ~$1.20 | ~$1.22 |
| **Mid — MiniMax hybrid (2 clips)** | ~$0.38 | ~$0.40 |
| **Premium — Veo all scenes** | ~$6.59 | ~$10.85 |
| **Premium — MiniMax all scenes** | ~$2.49 | ~$3.76 |

### $/month
| Tier | 1/day Shorts | 5/day Shorts | 20/day Shorts | 5/day Long |
|---|---|---|---|---|
| Budget | $0.06 | $0.30 | $1.20 | $3.15 |
| Mid — Veo hybrid | $36 | $180 | $720 | $183 |
| Mid — MiniMax hybrid | $11.40 | $57 | $228 | $60 |
| Premium — Veo all | $198 | $989 | $3,954 | $1,628 |
| Premium — MiniMax all | $75 | $374 | $1,494 | $564 |

**Key insight:** the 16-scene cap *accidentally* contains long-form i2v cost (Premium long ≈ only $1 more than Premium short) — but it does so by covering only ~80s of a 750s video. **True** long-form (cap removed → ~150 scenes) at full Veo = **~$90/video in i2v alone**.

## Part 5 — What Long-Form Needs (prioritized)

1. **(BLOCKING) Duration-driven script.** Add `target_duration_seconds` to `generate_script()`/`generate_storyboard()`; create a `LONG_FORM_SCRIPT_PROMPT` (~150 wpm, intro/acts/outro); chunk generation into ~2-min segments to stay under output-token limits.
2. **(BLOCKING) Remove/raise the 16-scene cap** (`story.py:584`). Add per-product `max_scene_count`, or use longer clips (15-25s) for long-form (~30-50 scenes for 12.5 min).
3. **(COST) Full-Veo at length is prohibitive.** Levers: longer clips → fewer scenes; extended hybrid (Veo on hook + chapter headers, Ken Burns body); per-task `max_i2v_spend` cap with Ken Burns fallback; MiniMax (3.2× cheaper) for body; stock footage (free) for non-story long-form.
4. **(THROUGHPUT) Parallel i2v.** Current `_animate_scene()` polling is serial — 16 Veo clips = 8-32 min wall-clock, 150 = hours. Submit/poll concurrently (ThreadPoolExecutor / asyncio.gather), ~16× speedup.
5. **(RELIABILITY) Idempotency/resume.** Save per-scene artifacts; skip completed scenes on restart. A crash at scene 12/16 at full Veo wastes ~$7.
6. **(MEMORY) ffmpeg segment-stitch.** Make `assemble_ffmpeg()` the default for `audio_duration > 120s`; render in 2-min segments + concat to avoid moviepy OOM.
7. **(ACCURACY) Subtitle sync.** For >120s use faster-whisper (`word_timestamps=True`); apply `correct()` per 2-min window to bound drift.
8. **(CONTEXT) Chunked storyboard.** Split script into ~2-min chunks; ~7 storyboard calls; pass prior chunk's last scene for continuity.
9. **(RETENTION) Long-form pacing.** Dedicated structure (hook 30s, problem, 3 acts, conclusion/CTA); chapter markers for YouTube timestamps; longer contemplative clips.

**Bottom line:** Budget tier is essentially free and scales fine. The two blocking gaps (hardcoded ~45s script + 16-scene cap) make long-form impossible today; everything else is tuning. Cost is governed almost entirely by how much paid i2v you run — for long-form, hybrid/MiniMax/stock is mandatory; full-Veo is not viable.
