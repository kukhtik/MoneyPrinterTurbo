import warnings
from enum import Enum
from typing import Any, List, Optional, Union

import pydantic
from pydantic import BaseModel, Field, model_validator

from app.config import config

# 忽略 Pydantic 的特定警告
warnings.filterwarnings(
    "ignore",
    category=UserWarning,
    message="Field name.*shadows an attribute in parent.*",
)


class VideoConcatMode(str, Enum):
    random = "random"
    sequential = "sequential"


class VideoTransitionMode(str, Enum):
    none = None
    shuffle = "Shuffle"
    fade_in = "FadeIn"
    fade_out = "FadeOut"
    slide_in = "SlideIn"
    slide_out = "SlideOut"


class VideoAspect(str, Enum):
    landscape = "16:9"
    portrait = "9:16"
    square = "1:1"

    def to_resolution(self):
        if self == VideoAspect.landscape.value:
            return 1920, 1080
        elif self == VideoAspect.portrait.value:
            return 1080, 1920
        elif self == VideoAspect.square.value:
            return 1080, 1080
        return 1080, 1920


class _Config:
    arbitrary_types_allowed = True


@pydantic.dataclasses.dataclass(config=_Config)
class MaterialInfo:
    provider: str = "pexels"
    url: str = ""
    duration: int = 0


class VideoParams(BaseModel):
    """
    {
      "video_subject": "",
      "video_aspect": "横屏 16:9（西瓜视频）",
      "voice_name": "女生-晓晓",
      "bgm_name": "random",
      "font_name": "STHeitiMedium 黑体-中",
      "text_color": "#FFFFFF",
      "font_size": 60,
      "stroke_color": "#000000",
      "stroke_width": 1.5
    }
    """

    video_subject: str
    video_script: str = ""  # Script used to generate the video
    video_terms: Optional[str | list] = None  # Keywords used to generate the video
    video_aspect: Optional[VideoAspect] = VideoAspect.portrait.value
    video_concat_mode: Optional[VideoConcatMode] = VideoConcatMode.random.value
    video_transition_mode: Optional[VideoTransitionMode] = None
    video_clip_duration: Optional[int] = 5
    video_count: Optional[int] = 1

    video_source: Optional[str] = "pexels"
    video_materials: Optional[List[MaterialInfo]] = (
        None  # Materials used to generate the video
    )

    # --- story-пайплайн (video_source = "story") ---
    # стиль рисовки: имя пресета из story.STYLE_PRESETS или свой текстовый промпт
    style_prompt: Optional[str] = ""
    # pollinations / openai / minimax / kling / auto (цепочка из config)
    image_provider: Optional[str] = "auto"
    # kling / minimax / kenburns / auto (цепочка из config, fallback Ken Burns)
    animate_provider: Optional[str] = "auto"
    # ai — сгенерировать фоновую музыку, random — из resource/songs, none — без музыки
    music_mode: Optional[str] = "ai"
    music_prompt: Optional[str] = ""
    # made-up content: skip Wikipedia grounding, use the creative story prompt
    fiction: bool = False
    # active genre/template: scopes per-genre prompt overrides during generation
    genre_id: Optional[str] = None
    
    custom_audio_file: Optional[str] = None  # Custom audio file path, will ignore video_script and disable subtitle
    video_language: Optional[str] = ""  # auto detect

    voice_name: Optional[str] = "en-AU-NatashaNeural-Female"
    voice_volume: Optional[float] = 1.0
    voice_rate: Optional[float] = 1.0
    bgm_type: Optional[str] = "random"
    bgm_file: Optional[str] = ""
    bgm_volume: Optional[float] = 0.2

    subtitle_enabled: Optional[bool] = True
    subtitle_position: Optional[str] = config.ui.get("subtitle_position", "bottom")  # top, bottom, center, custom
    custom_position: float = config.ui.get("custom_position", 70.0)
    font_name: Optional[str] = "STHeitiMedium.ttc"
    text_fore_color: Optional[str] = "#FFFFFF"
    text_background_color: Union[bool, str] = True
    rounded_subtitle_background: bool = False

    font_size: int = 60
    stroke_color: Optional[str] = "#000000"
    stroke_width: float = 1.5
    n_threads: Optional[int] = 2
    paragraph_number: int = Field(default=1, ge=1, le=10)
    video_script_prompt: str = Field(default="", max_length=2000)
    custom_system_prompt: str = Field(default="", max_length=8000)


class SubtitleRequest(BaseModel):
    video_script: str
    video_language: Optional[str] = ""
    voice_name: Optional[str] = "zh-CN-XiaoxiaoNeural-Female"
    voice_volume: Optional[float] = 1.0
    voice_rate: Optional[float] = 1.2
    bgm_type: Optional[str] = "random"
    bgm_file: Optional[str] = ""
    bgm_volume: Optional[float] = 0.2
    subtitle_position: Optional[str] = config.ui.get("subtitle_position", "bottom")
    font_name: Optional[str] = "STHeitiMedium.ttc"
    text_fore_color: Optional[str] = "#FFFFFF"
    text_background_color: Union[bool, str] = True
    rounded_subtitle_background: bool = False
    font_size: int = 60
    stroke_color: Optional[str] = "#000000"
    stroke_width: float = 1.5
    video_source: Optional[str] = "local"
    subtitle_enabled: Optional[str] = "true"


class AudioRequest(BaseModel):
    video_script: str
    video_language: Optional[str] = ""
    voice_name: Optional[str] = "zh-CN-XiaoxiaoNeural-Female"
    voice_volume: Optional[float] = 1.0
    voice_rate: Optional[float] = 1.2
    bgm_type: Optional[str] = "random"
    bgm_file: Optional[str] = ""
    bgm_volume: Optional[float] = 0.2
    video_source: Optional[str] = "local"


class VideoScriptParams:
    """
    {
      "video_subject": "春天的花海",
      "video_language": "",
      "paragraph_number": 1,
      "video_script_prompt": "",
      "custom_system_prompt": ""
    }
    """

    video_subject: Optional[str] = "春天的花海"
    video_language: Optional[str] = ""
    paragraph_number: int = Field(default=1, ge=1, le=10)
    video_script_prompt: str = Field(default="", max_length=2000)
    custom_system_prompt: str = Field(default="", max_length=8000)


class VideoTermsParams:
    """
    {
      "video_subject": "",
      "video_script": "",
      "amount": 5
    }
    """

    video_subject: Optional[str] = "春天的花海"
    video_script: Optional[str] = (
        "春天的花海，如诗如画般展现在眼前。万物复苏的季节里，大地披上了一袭绚丽多彩的盛装。金黄的迎春、粉嫩的樱花、洁白的梨花、艳丽的郁金香……"
    )
    amount: Optional[int] = 5


class VideoSocialMetadataParams:
    """
    {
      "video_subject": "A day in Shanghai",
      "video_script": "",
      "language": "auto",
      "platform": "tiktok"
    }
    """

    video_subject: Optional[str] = Field(default="A day in Shanghai", max_length=500)
    video_script: Optional[str] = Field(default="", max_length=8000)
    language: Optional[str] = Field(default="auto", max_length=64)
    platform: Optional[str] = Field(default="tiktok", max_length=64)


class BaseResponse(BaseModel):
    status: int = 200
    message: Optional[str] = "success"
    data: Any = None


class TaskVideoRequest(VideoParams, BaseModel):
    pass


class TaskQueryRequest(BaseModel):
    pass


class VideoScriptRequest(VideoScriptParams, BaseModel):
    pass


class VideoTermsRequest(VideoTermsParams, BaseModel):
    pass


class VideoSocialMetadataRequest(VideoSocialMetadataParams, BaseModel):
    pass


######################################################################################################
######################################################################################################
######################################################################################################
######################################################################################################
class TaskResponse(BaseResponse):
    class TaskResponseData(BaseModel):
        task_id: str

    data: TaskResponseData

    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"task_id": "6c85c8cc-a77a-42b9-bc30-947815aa0558"},
            },
        }


class TaskQueryResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "state": 1,
                    "progress": 100,
                    "videos": [
                        "http://127.0.0.1:8080/tasks/6c85c8cc-a77a-42b9-bc30-947815aa0558/final-1.mp4"
                    ],
                    "combined_videos": [
                        "http://127.0.0.1:8080/tasks/6c85c8cc-a77a-42b9-bc30-947815aa0558/combined-1.mp4"
                    ],
                },
            },
        }


class TaskDeletionResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "state": 1,
                    "progress": 100,
                    "videos": [
                        "http://127.0.0.1:8080/tasks/6c85c8cc-a77a-42b9-bc30-947815aa0558/final-1.mp4"
                    ],
                    "combined_videos": [
                        "http://127.0.0.1:8080/tasks/6c85c8cc-a77a-42b9-bc30-947815aa0558/combined-1.mp4"
                    ],
                },
            },
        }


class VideoScriptResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "video_script": "春天的花海，是大自然的一幅美丽画卷。在这个季节里，大地复苏，万物生长，花朵争相绽放，形成了一片五彩斑斓的花海..."
                },
            },
        }


class VideoTermsResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"video_terms": ["sky", "tree"]},
            },
        }


class VideoSocialMetadataResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "title": "A Day in Shanghai You Should Not Miss",
                    "caption": "Save this quick Shanghai inspiration and follow for more short travel ideas.",
                    "hashtags": ["#shorts", "#travel", "#shanghai", "#viral", "#fyp"],
                },
            },
        }


class BgmRetrieveResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "files": [
                        {
                            "name": "output013.mp3",
                            "size": 1891269,
                            "file": "/MoneyPrinterTurbo/resource/songs/output013.mp3",
                        }
                    ]
                },
            },
        }


class BgmUploadResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"file": "/MoneyPrinterTurbo/resource/songs/example.mp3"},
            },
        }

class VideoMaterialRetrieveResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "files": [
                        {
                            "name": "example.mp4",
                            "size": 12345678,
                            "file": "/MoneyPrinterTurbo/resource/videos/example.mp4",
                        }
                    ]
                },
            },
        }

class VideoMaterialUploadResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "file": "/MoneyPrinterTurbo/resource/videos/example.mp4",
                },
            },
        }


# ---------------------------------------------------------------------------
# Config endpoints (GET /api/v1/config, PUT /api/v1/config)
# ---------------------------------------------------------------------------

class ConfigGetResponse(BaseResponse):
    """Safe view of application config — secrets are masked."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "app": {"llm_provider": "openai", "openai_api_key_set": True},
                    "azure": {"speech_key_set": False, "speech_region": ""},
                    "siliconflow": {"api_key_set": False},
                    "ui": {"hide_log": False, "language": "en"},
                },
            }
        }


class ConfigUpdateRequest(BaseModel):
    """Partial config update — only allowlisted keys are accepted."""
    updates: dict = Field(
        ...,
        description="Flat dict of config key → value to merge into the relevant section.",
    )


class ConfigUpdateResponse(BaseResponse):
    """Returns the updated safe config view after writing."""
    pass


# ---------------------------------------------------------------------------
# Voice / TTS endpoints (GET /api/v1/voices)
# ---------------------------------------------------------------------------

class VoiceItem(BaseModel):
    name: str = Field(..., description="Voice identifier as passed to voice_name param.")
    display_name: str = Field(..., description="Human-readable label.")
    gender: Optional[str] = None
    tts_server: str = Field(..., description="TTS backend: azure / siliconflow / gemini / mimo.")


class VoiceListResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "voices": [
                        {
                            "name": "en-AU-NatashaNeural-Female",
                            "display_name": "en-AU-NatashaNeural",
                            "gender": "Female",
                            "tts_server": "azure",
                        }
                    ]
                },
            }
        }


# ---------------------------------------------------------------------------
# TTS preview (POST /api/v1/tts/preview) — schema defined here for reuse
# ---------------------------------------------------------------------------

class TtsPreviewRequest(BaseModel):
    voice_name: str = Field(..., description="Voice identifier.")
    text: Optional[str] = Field(default=None, max_length=500, description="Sample text to synthesize. If omitted, a default preview phrase is used.")
    voice_rate: Optional[float] = Field(1.0, ge=0.5, le=2.0)
    voice_volume: Optional[float] = Field(1.0, ge=0.0, le=2.0)


# ---------------------------------------------------------------------------
# YouTube upload (POST /api/v1/youtube/upload, GET /api/v1/youtube/status)
# ---------------------------------------------------------------------------

class YoutubeUploadRequest(BaseModel):
    task_id: str = Field(..., description="Task ID whose final video to upload.")
    title: str = Field(..., max_length=100)
    description: Optional[str] = Field("", max_length=5000)
    tags: Optional[List[str]] = Field(default_factory=list)
    privacy_status: Optional[str] = Field("private", description="public / unlisted / private")
    publish_at: Optional[str] = Field(
        default=None,
        description=(
            "RFC 3339 UTC timestamp for scheduled publishing, e.g. '2025-01-15T18:00:00Z'. "
            "When set, privacy_status is overridden to 'private' and YouTube auto-publishes "
            "the video at this time."
        ),
    )


class YoutubeUploadResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"youtube_url": "https://youtu.be/xxxxxxxxxxx", "video_id": "xxxxxxxxxxx"},
            }
        }


class YoutubeStatusResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"configured": False, "authorized": False},
            }
        }


# ---------------------------------------------------------------------------
# Batch video generation (POST /api/v1/batch, GET /api/v1/batch/{batch_id})
# ---------------------------------------------------------------------------

class BatchRequest(BaseModel):
    subjects: Optional[List[str]] = Field(
        default_factory=list,
        description=(
            "Explicit list of video subjects to generate. "
            "Either this or params.niche must be provided."
        ),
    )
    params: Optional[dict] = Field(
        default_factory=dict,
        description="Shared VideoParams overrides applied to every subject. "
        "May also contain 'niche' (str) + 'count' (int) to auto-generate topics.",
    )

    @model_validator(mode="after")
    def _require_subjects_or_niche(self) -> "BatchRequest":
        # Strip empty/whitespace-only strings from subjects
        if self.subjects is not None:
            self.subjects = [s for s in self.subjects if s and s.strip()]
        niche = (self.params or {}).get("niche", "")
        has_subjects = bool(self.subjects)
        has_niche = bool(niche and str(niche).strip())
        if not has_subjects and not has_niche:
            raise ValueError(
                "Either 'subjects' (non-empty list) or params.niche must be provided."
            )
        return self


class BatchStartResponse(BaseResponse):
    """Returned immediately when a batch run is accepted."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"batch_id": "a1b2c3d4e5f6"},
            }
        }


class BatchStatusResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "batch_id": "abc123",
                    "state": "running",
                    "progress": 50,
                    "results": [],
                    "error": None,
                },
            }
        }


# ---------------------------------------------------------------------------
# General file upload (POST /api/v1/uploads)
# ---------------------------------------------------------------------------

class UploadResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"file_path": "temp/abc123_audio.mp3"},
            }
        }


# ---------------------------------------------------------------------------
# LLM provider metadata (GET /api/v1/llm/providers)
# ---------------------------------------------------------------------------

class LlmProviderInfo(BaseModel):
    id: str = Field(..., description="Provider id string used in config.")
    display_name: str
    required_fields: List[str] = Field(
        default_factory=list,
        description="Config keys required for this provider.",
    )


class LlmProvidersResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "providers": [
                        {
                            "id": "openai",
                            "display_name": "OpenAI",
                            "required_fields": ["openai_api_key"],
                        }
                    ]
                },
            }
        }


# ---------------------------------------------------------------------------
# Font list (GET /api/v1/fonts)
# ---------------------------------------------------------------------------

class FontListResponse(BaseResponse):
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {"fonts": ["STHeitiMedium.ttc", "Charm-Bold.ttf"]},
            }
        }


# ---------------------------------------------------------------------------
# Prompts endpoints (GET /api/v1/prompts, PUT /api/v1/prompts)
# ---------------------------------------------------------------------------

class PromptStepPatch(BaseModel):
    """Fields that can be patched for a single prompt step."""
    template: Optional[str] = Field(
        default=None,
        description="New prompt template string with {variable} placeholders.",
    )
    model: Optional[str] = Field(
        default=None,
        description="Model ID override for this step (empty string clears override).",
    )


class PromptsUpdateRequest(BaseModel):
    """Body for PUT /api/v1/prompts — partial per-step overrides."""
    overrides: dict = Field(
        ...,
        description=(
            "Dict mapping step name → {template?, model?}. "
            "Valid step names: script, long_form, terms, storyboard, review, "
            "metadata, topics, translate, advisor, image, motion, music."
        ),
    )

    def model_post_init(self, __context: Any) -> None:
        # Coerce raw dicts to PromptStepPatch so callers don't need to
        for key, value in self.overrides.items():
            if isinstance(value, dict):
                self.overrides[key] = PromptStepPatch(**value)


class PromptsGetResponse(BaseResponse):
    """GET /api/v1/prompts response — merged default + override view."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "script": {
                        "name": "Video Script",
                        "template": "...",
                        "variables": ["video_subject", "paragraph_number", "language"],
                        "default_model": "",
                        "overridden": False,
                    }
                },
            }
        }


class PromptsUpdateResponse(BaseResponse):
    """PUT /api/v1/prompts response — same shape as GET after saving."""
    pass


# ---------------------------------------------------------------------------
# Advisor endpoint (POST /api/v1/advisor)
# ---------------------------------------------------------------------------

class AdvisorRequest(BaseModel):
    """Body for POST /api/v1/advisor."""
    context: dict = Field(
        ...,
        description="Arbitrary context object passed to the advisor LLM.",
    )
    question: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Specific question for the advisor. If omitted a generic prompt is used.",
    )


class AdvisorResponse(BaseResponse):
    """Response from POST /api/v1/advisor."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "suggestions": [
                        "Open with a shocking statistic to hook viewers in the first 3 seconds.",
                        "Use b-roll of cityscapes to reinforce the urban theme.",
                    ],
                    "warnings": [
                        "Avoid discussing competitor brands by name to reduce claim risks.",
                    ],
                },
            }
        }


# ---------------------------------------------------------------------------
# Ollama Cloud models (GET /api/v1/ollama/models)
# ---------------------------------------------------------------------------

class OllamaModelItem(BaseModel):
    id: str = Field(..., description="Model identifier (e.g. 'llama3.1:8b').")
    name: str = Field(..., description="Human-readable model name.")


class OllamaModelsResponse(BaseResponse):
    """GET /api/v1/ollama/models response."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "models": [
                        {"id": "llama3.1:8b", "name": "Llama 3.1 8B"},
                        {"id": "mistral:7b", "name": "Mistral 7B"},
                    ],
                    "source": "api",
                },
            }
        }


# ---------------------------------------------------------------------------
# Topics endpoint (POST /api/v1/topics)
# ---------------------------------------------------------------------------

class TopicsRequest(BaseModel):
    """Body for POST /api/v1/topics."""
    niche: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="The niche or category for the video channel (e.g. 'history', 'finance').",
    )
    count: Optional[int] = Field(
        default=10,
        ge=1,
        le=50,
        description="Number of topic ideas to generate.",
    )
    language: Optional[str] = Field(
        default="English",
        max_length=64,
        description="Language for the generated titles.",
    )


class TopicsResponse(BaseResponse):
    """Response from POST /api/v1/topics."""
    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "message": "success",
                "data": {
                    "topics": [
                        "The Forgotten Empire That Changed Everything",
                        "Why This Ancient Trade Route Still Matters Today",
                    ]
                },
            }
        }
