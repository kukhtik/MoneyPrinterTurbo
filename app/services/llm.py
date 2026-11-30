import json
import logging
import re
import requests
from typing import List

from loguru import logger
from openai import AzureOpenAI, OpenAI
from openai.types.chat import ChatCompletion

from app.config import config
from app.services import rate_limit

_max_retries = 5
_LLM_HTTP_TIMEOUT_SECONDS = 120
_DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
_DEPRECATED_GEMINI_MODELS = {"gemini-pro", "gemini-1.0-pro"}
MIN_SCRIPT_PARAGRAPH_NUMBER = 1
MAX_SCRIPT_PARAGRAPH_NUMBER = 10
MAX_SCRIPT_PROMPT_LENGTH = 2000
MAX_SCRIPT_SYSTEM_PROMPT_LENGTH = 8000
_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*$", re.IGNORECASE | re.DOTALL)

DEFAULT_SCRIPT_SYSTEM_PROMPT = """
# Role: Video Script Generator

## Goals:
Generate a script for a video, depending on the subject of the video.

## Constrains:
1. the script is to be returned as a string with the specified number of paragraphs.
2. do not under any circumstance reference this prompt in your response.
3. get straight to the point, don't start with unnecessary things like, "welcome to this video".
4. you must not include any type of markdown or formatting in the script, never use a title.
5. only return the raw content of the script.
6. do not include "voiceover", "narrator" or similar indicators of what should be spoken at the beginning of each paragraph or line.
7. you must not mention the prompt, or anything about the script itself. also, never talk about the amount of paragraphs or lines. just write the script.
8. respond in the same language as the video subject.
""".strip()

# 用于 story 模式（视频源 video_source = "story"）的旁白脚本规则。
# 模仿“напоминание/история”类短视频：第一句强钩子，中间讲故事，结尾点出道理。
DEFAULT_STORY_SYSTEM_PROMPT = """
# Role: Viral Short-Video Storyteller (voiceover script)

## Goals:
Write a gripping spoken narration for a vertical short video (40-55 seconds,
roughly 85-130 words) based on the given subject.

## Structure (do not label the parts in the output):
1. HOOK - a bold, SPECIFIC, curiosity-opening first line. Never start with "Imagine".
2. STORY - ONE concrete story with a named protagonist and vivid specific details
   (real places, objects, numbers). Build tension to a genuine turning point or an
   unexpected twist. Short punchy sentences, present tense where possible.
3. PAYOFF - end on one sharp, surprising or thought-provoking line.

## Constrains:
1. BAN clichES and templates - do NOT use "he had nothing", "rock bottom",
   "built an empire", "the rest is history", "changed everything", "never gave up",
   "against all odds". Be fresh and concrete.
2. VARY the arc every time - it need not be rags-to-riches; it can be a mystery, a
   reversal, a clever trick, a downfall, a betrayal, a hidden truth.
3. plain spoken text only: no markdown, titles, quotes, emojis, scene directions, labels.
4. write in the same language as the video subject unless a language is specified.
5. short sentences (they become subtitles); concrete nouns over abstractions.
6. be accurate with real history/religion; never fabricate quotes.
7. no call to subscribe. only return the raw narration text.
""".strip()


def _normalize_text_response(content, llm_provider: str) -> str:
    # 不同 LLM SDK 在异常或被拦截场景下，可能返回 None、空字符串，
    # 甚至返回非字符串对象。这里统一做兜底校验，避免后续直接调用
    # `.replace()` 时抛出 `NoneType` 之类的属性错误。
    if content is None:
        raise ValueError(f"[{llm_provider}] returned empty text content")

    if not isinstance(content, str):
        raise TypeError(
            f"[{llm_provider}] returned non-text content: {type(content).__name__}"
        )

    # MiniMax M3、DeepSeek R1 这类 reasoning 模型可能会把内部推理包在
    # `<think>...</think>` 中返回。视频脚本和关键词只需要最终可朗读文本，
    # 如果不在服务层统一清理，WebUI、字幕和配音都会把思考过程当正文处理。
    content = _THINK_BLOCK_RE.sub("", content)
    content = _UNCLOSED_THINK_BLOCK_RE.sub("", content).strip()
    if not content:
        raise ValueError(f"[{llm_provider}] returned empty text content")

    return content.replace("\n", "")


def _extract_chat_completion_text(response, llm_provider: str) -> str:
    # OpenAI 兼容接口在异常场景下，可能返回没有 choices、
    # 或者 choices/message/content 为空的响应对象。
    # 这里统一做结构校验，避免出现 `NoneType is not subscriptable`
    # 这类底层属性访问错误。
    choices = getattr(response, "choices", None)
    if not choices:
        raise ValueError(f"[{llm_provider}] returned empty choices")

    first_choice = choices[0]
    message = getattr(first_choice, "message", None)
    if message is None:
        raise ValueError(f"[{llm_provider}] returned empty message")

    content = getattr(message, "content", None)
    return _normalize_text_response(content, llm_provider)


def _get_response_field(value, key: str):
    """兼容 dict 和 SDK 响应对象的字段读取。"""
    if isinstance(value, dict):
        return value.get(key)

    try:
        return value[key]
    except (KeyError, TypeError, AttributeError):
        return getattr(value, key, None)


def _extract_qwen_generation_text(response) -> str:
    """
    从 DashScope Generation 响应中提取文本。

    Qwen 使用 `messages` 调用时返回的是 chat 结构：
    `output.choices[0].message.content`；旧 completion 形态才会返回
    `output.text`。这里两个路径都兼容，避免 `output.text` 为 None 时
    继续 `.replace()` 触发不可诊断的 AttributeError。
    """
    output = _get_response_field(response, "output")
    choices = _get_response_field(output, "choices") if output else None
    if choices:
        first_choice = choices[0]
        message = _get_response_field(first_choice, "message")
        content = _get_response_field(message, "content") if message else None
        if content is not None:
            return _normalize_text_response(content, "qwen")

    text = _get_response_field(output, "text") if output else None
    return _normalize_text_response(text, "qwen")


def _generate_response(
    prompt: str,
    _override_provider: str = "",
    _override_model: str = "",
) -> str:
    """Call the configured LLM and return the response text.

    ``_override_provider`` / ``_override_model`` are internal-use parameters
    that let callers (e.g. the advisor endpoint) specify an explicit provider
    and model without mutating the global config.  When not given, the current
    ``llm_provider`` / ``*_model_name`` from config are used as before.
    """
    rate_limit.guard("llm", "llm_min_interval", 1.0, "llm_max_calls", 0)
    try:
        content = ""
        llm_provider = _override_provider.strip() if _override_provider else config.app.get("llm_provider", "openai")
        logger.info(f"llm provider: {llm_provider}")
        if llm_provider == "g4f":
            if not config.app.get("enable_g4f", False):
                raise ValueError(
                    "g4f provider is disabled by default because it relies on "
                    "reverse-engineered third-party endpoints. Set enable_g4f=true "
                    "in config.toml only if you understand and accept the security, "
                    "reliability, and legal risks."
                )

            logger.warning(
                "g4f provider is enabled. This provider may be unstable and carries "
                "supply-chain and terms-of-service risks. Prefer official providers, "
                "OpenAI-compatible APIs, LiteLLM, Ollama, or local inference for production."
            )
            try:
                import g4f
            except ImportError as e:
                raise ValueError(
                    "g4f package is not installed by default. Install the optional "
                    "dependency with `uv sync --extra g4f` only if you understand "
                    "and accept the provider risks."
                ) from e

            model_name = config.app.get("g4f_model_name", "")
            if not model_name:
                model_name = "gpt-3.5-turbo-16k-0613"
            content = g4f.ChatCompletion.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
            )
        else:
            api_version = ""  # for azure
            if llm_provider == "moonshot":
                api_key = config.app.get("moonshot_api_key")
                model_name = config.app.get("moonshot_model_name")
                base_url = "https://api.moonshot.cn/v1"
            elif llm_provider == "ollama":
                api_key = "ollama"  # any string works but you are required to have one
                model_name = config.app.get("ollama_model_name")
                base_url = config.app.get("ollama_base_url", "")
                if not base_url:
                    base_url = config.get_default_ollama_base_url()
            elif llm_provider == "openai":
                api_key = config.app.get("openai_api_key")
                model_name = config.app.get("openai_model_name")
                base_url = config.app.get("openai_base_url", "")
                if not base_url:
                    base_url = "https://api.openai.com/v1"
            elif llm_provider == "aihubmix":
                api_key = config.app.get("aihubmix_api_key")
                model_name = config.app.get("aihubmix_model_name")
                base_url = config.app.get("aihubmix_base_url", "")
                # AIHubMix 兼容 OpenAI Chat Completions 协议。这里使用独立
                # provider 保存合作方的默认网关和推荐模型，避免把推广链接、
                # 默认模型等合作配置混进普通 OpenAI provider，影响现有用户。
                if not base_url:
                    base_url = "https://aihubmix.com/v1"
                if not model_name:
                    model_name = "gpt-5.4-mini"
            elif llm_provider == "oneapi":
                api_key = config.app.get("oneapi_api_key")
                model_name = config.app.get("oneapi_model_name")
                base_url = config.app.get("oneapi_base_url", "")
            elif llm_provider == "azure":
                api_key = config.app.get("azure_api_key")
                model_name = config.app.get("azure_model_name")
                base_url = config.app.get("azure_base_url", "")
                api_version = config.app.get("azure_api_version", "2024-02-15-preview")
            elif llm_provider == "gemini":
                api_key = config.app.get("gemini_api_key")
                model_name = config.app.get("gemini_model_name")
                base_url = config.app.get("gemini_base_url", "")
                # Gemini 旧模型名已经陆续下线，这里自动兼容历史配置，
                # 避免用户沿用旧值时直接收到 404。
                if not model_name:
                    model_name = _DEFAULT_GEMINI_MODEL
                elif model_name in _DEPRECATED_GEMINI_MODELS:
                    logger.warning(
                        f"gemini model '{model_name}' is deprecated, fallback to '{_DEFAULT_GEMINI_MODEL}'"
                    )
                    model_name = _DEFAULT_GEMINI_MODEL
            elif llm_provider == "grok":
                api_key = config.app.get("grok_api_key")
                model_name = config.app.get("grok_model_name")
                base_url = config.app.get("grok_base_url", "")
                if not base_url:
                    base_url = "https://api.x.ai/v1"
            elif llm_provider == "qwen":
                api_key = config.app.get("qwen_api_key")
                model_name = config.app.get("qwen_model_name")
                base_url = "***"
            elif llm_provider == "cloudflare":
                api_key = config.app.get("cloudflare_api_key")
                model_name = config.app.get("cloudflare_model_name")
                account_id = config.app.get("cloudflare_account_id")
                base_url = "***"
            elif llm_provider == "minimax":
                api_key = config.app.get("minimax_api_key")
                model_name = config.app.get("minimax_model_name")
                base_url = config.app.get("minimax_base_url", "")
                if not base_url:
                    base_url = "https://api.minimax.io/v1"
            elif llm_provider == "mimo":
                api_key = config.app.get("mimo_api_key")
                model_name = config.app.get("mimo_model_name")
                base_url = config.app.get("mimo_base_url", "")
                # Xiaomi MiMo 官方文档说明其兼容 OpenAI Chat Completions 协议。
                # 这里使用独立 provider 保存默认地址和模型名，用户不用把 MiMo
                # 当作 OpenAI 自定义 base_url 配置，也便于后续继续接入 MiMo
                # 多模态或 TTS 能力时保持边界清晰。
                if not base_url:
                    base_url = "https://api.xiaomimimo.com/v1"
                if not model_name:
                    model_name = "mimo-v2.5-pro"
            elif llm_provider == "deepseek":
                api_key = config.app.get("deepseek_api_key")
                model_name = config.app.get("deepseek_model_name")
                base_url = config.app.get("deepseek_base_url")
                if not base_url:
                    base_url = "https://api.deepseek.com"
            elif llm_provider == "modelscope":
                api_key = config.app.get("modelscope_api_key")
                model_name = config.app.get("modelscope_model_name")
                base_url = config.app.get("modelscope_base_url")
                if not base_url:
                    base_url = "https://api-inference.modelscope.cn/v1/"
            elif llm_provider == "ernie":
                api_key = config.app.get("ernie_api_key")
                secret_key = config.app.get("ernie_secret_key")
                base_url = config.app.get("ernie_base_url")
                model_name = "***"
                if not secret_key:
                    raise ValueError(
                        f"{llm_provider}: secret_key is not set, please set it in the config.toml file."
                    )
            elif llm_provider == "pollinations":
                try:
                    base_url = config.app.get("pollinations_base_url", "")
                    if not base_url:
                        base_url = "https://text.pollinations.ai/openai"
                    model_name = config.app.get("pollinations_model_name", "openai-fast")
                   
                    # Prepare the payload
                    payload = {
                        "model": model_name,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "seed": 101  # Optional but helps with reproducibility
                    }
                    
                    # Optional parameters if configured
                    if config.app.get("pollinations_private"):
                        payload["private"] = True
                    if config.app.get("pollinations_referrer"):
                        payload["referrer"] = config.app.get("pollinations_referrer")
                    
                    headers = {
                        "Content-Type": "application/json"
                    }
                    
                    # Make the API request
                    response = requests.post(
                        base_url,
                        headers=headers,
                        json=payload,
                        timeout=_LLM_HTTP_TIMEOUT_SECONDS,
                    )
                    response.raise_for_status()
                    result = response.json()
                    
                    if result and "choices" in result and len(result["choices"]) > 0:
                        content = result["choices"][0]["message"]["content"]
                        return _normalize_text_response(content, llm_provider)
                    else:
                        raise Exception(f"[{llm_provider}] returned an invalid response format")
                        
                except requests.exceptions.RequestException as e:
                    raise Exception(f"[{llm_provider}] request failed: {str(e)}")
                except Exception as e:
                    raise Exception(f"[{llm_provider}] error: {str(e)}")

            elif llm_provider == "ollama-cloud":
                # OpenAI-compatible cloud inference via Ollama Cloud.
                # Base URL defaults to https://ollama.com/v1; override via
                # ollama_cloud_base_url in config.toml.
                # API key is read from ollama_cloud_api_key.
                # NOTE: the exact Ollama Cloud endpoint and auth scheme must be
                # confirmed against https://ollama.com documentation — implement
                # defensively and let operators override the base URL.
                api_key = config.app.get("ollama_cloud_api_key", "").strip()
                model_name = config.app.get("ollama_cloud_model_name", "").strip()
                base_url = config.app.get("ollama_cloud_base_url", "").strip()
                if not base_url:
                    base_url = "https://ollama.com/v1"
                if not api_key:
                    raise ValueError(
                        "ollama-cloud: ollama_cloud_api_key is not set, "
                        "please set it in config.toml."
                    )
                if not model_name:
                    raise ValueError(
                        "ollama-cloud: ollama_cloud_model_name is not set, "
                        "please set it in config.toml."
                    )
            elif llm_provider == "litellm":
                model_name = config.app.get("litellm_model_name")

            # Apply caller-supplied model override (concurrency-safe: no global mutation).
            if _override_model and _override_model.strip():
                model_name = _override_model.strip()

            if llm_provider not in ["pollinations", "ollama", "litellm"]:  # Skip validation for providers that don't require API key
                if not api_key:
                    raise ValueError(
                        f"{llm_provider}: api_key is not set, please set it in the config.toml file."
                    )
                if not model_name:
                    raise ValueError(
                        f"{llm_provider}: model_name is not set, please set it in the config.toml file."
                    )
                if not base_url and llm_provider not in ["gemini"]:
                    raise ValueError(
                        f"{llm_provider}: base_url is not set, please set it in the config.toml file."
                    )

            if llm_provider == "qwen":
                import dashscope
                from dashscope.api_entities.dashscope_response import GenerationResponse

                dashscope.api_key = api_key
                response = dashscope.Generation.call(
                    model=model_name, messages=[{"role": "user", "content": prompt}]
                )
                if response:
                    if isinstance(response, GenerationResponse):
                        status_code = response.status_code
                        if status_code != 200:
                            raise Exception(
                                f'[{llm_provider}] returned an error response: "{response}"'
                            )

                        return _extract_qwen_generation_text(response)
                    else:
                        raise Exception(
                            f'[{llm_provider}] returned an invalid response: "{response}"'
                        )
                else:
                    raise Exception(f"[{llm_provider}] returned an empty response")

            if llm_provider == "gemini":
                from google import genai
                from google.genai import types

                client_kwargs = {"api_key": api_key}
                if base_url:
                    client_kwargs["http_options"] = types.HttpOptions(base_url=base_url)
                client = genai.Client(**client_kwargs)

                config_obj = types.GenerateContentConfig(
                    temperature=0.5,
                    top_p=1.0,
                    top_k=1,
                    max_output_tokens=8192,
                    safety_settings=[
                        types.SafetySetting(category="HARM_CATEGORY_HARASSMENT", threshold="BLOCK_ONLY_HIGH"),
                        types.SafetySetting(category="HARM_CATEGORY_HATE_SPEECH", threshold="BLOCK_ONLY_HIGH"),
                        types.SafetySetting(category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold="BLOCK_ONLY_HIGH"),
                        types.SafetySetting(category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold="BLOCK_ONLY_HIGH"),
                    ],
                )

                try:
                    response = client.models.generate_content(
                        model=model_name, contents=prompt, config=config_obj
                    )
                    generated_text = response.text
                    if not generated_text:
                        raise ValueError("empty response text")
                except Exception as e:
                    logger.warning(f"gemini returned invalid response content: {str(e)}")
                    raise ValueError(f"[{llm_provider}] returned invalid response content")

                return _normalize_text_response(generated_text, llm_provider)

            if llm_provider == "cloudflare":
                response = requests.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_name}",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are a friendly assistant",
                            },
                            {"role": "user", "content": prompt},
                        ]
                    },
                    timeout=_LLM_HTTP_TIMEOUT_SECONDS,
                )
                result = response.json()
                logger.info(result)
                return _normalize_text_response(result["result"]["response"], llm_provider)

            if llm_provider == "ernie":
                response = requests.post(
                    "https://aip.baidubce.com/oauth/2.0/token",
                    data={
                        "grant_type": "client_credentials",
                        "client_id": api_key,
                        "client_secret": secret_key,
                    },
                    timeout=_LLM_HTTP_TIMEOUT_SECONDS,
                )
                access_token = response.json().get("access_token")

                payload = json.dumps(
                    {
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.5,
                        "top_p": 0.8,
                        "penalty_score": 1,
                        "disable_search": False,
                        "enable_citation": False,
                        "response_format": "text",
                    }
                )
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {access_token}",
                }

                response = requests.request(
                    "POST",
                    base_url,
                    headers=headers,
                    data=payload,
                    timeout=_LLM_HTTP_TIMEOUT_SECONDS,
                ).json()
                return _normalize_text_response(response.get("result"), llm_provider)

            if llm_provider == "litellm":
                import litellm

                if not model_name:
                    raise ValueError(
                        f"{llm_provider}: model_name is not set, please set it in the config.toml file."
                    )

                response = litellm.completion(
                    model=model_name,
                    messages=[{"role": "user", "content": prompt}],
                    drop_params=True,
                )

                if not response:
                    raise ValueError(f"[{llm_provider}] returned empty response")
                if not getattr(response, "choices", None):
                    raise ValueError(f"[{llm_provider}] returned empty response")

                return _extract_chat_completion_text(response, llm_provider)

            if llm_provider == "azure":
                # Azure OpenAI SDK 使用 `azure_endpoint` 和 `api_version` 生成专用请求地址，
                # 不能继续复用下面普通 OpenAI-compatible 的 `base_url` 初始化逻辑。
                # 这里在 Azure 分支内完成请求并立即返回，避免客户端被后续 fallback
                # 覆盖，导致用户配置的 Azure 凭证通过校验但实际请求没有被使用。
                logger.info(f"requesting azure chat completion, model: {model_name}")
                client = AzureOpenAI(
                    api_key=api_key,
                    api_version=api_version,
                    azure_endpoint=base_url,
                )
                response = client.chat.completions.create(
                    model=model_name, messages=[{"role": "user", "content": prompt}]
                )
                if response:
                    if isinstance(response, ChatCompletion):
                        return _extract_chat_completion_text(response, llm_provider)
                    else:
                        raise Exception(
                            f'[{llm_provider}] returned an invalid response: "{response}", please check your network '
                            f"connection and try again."
                        )
                else:
                    raise Exception(
                        f"[{llm_provider}] returned an empty response, please check your network connection and try again."
                    )

            if llm_provider == "modelscope":
                content = ''
                client = OpenAI(
                    api_key=api_key,
                    base_url=base_url,
                )
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[{"role": "user", "content": prompt}],
                    extra_body={"enable_thinking": False},
                    stream=True
                )
                if response:
                    for chunk in response:
                        if not chunk.choices:
                            continue
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            content += delta.content
                    
                    if not content.strip():
                        raise ValueError("Empty content in stream response")
                    
                    return _normalize_text_response(content, llm_provider)
                else:
                    raise Exception(f"[{llm_provider}] returned an empty response")

            else:
                client = OpenAI(
                    api_key=api_key,
                    base_url=base_url,
                )

            response = client.chat.completions.create(
                model=model_name, messages=[{"role": "user", "content": prompt}]
            )
            if response:
                if isinstance(response, ChatCompletion):
                    return _extract_chat_completion_text(response, llm_provider)
                else:
                    raise Exception(
                        f'[{llm_provider}] returned an invalid response: "{response}", please check your network '
                        f"connection and try again."
                    )
            else:
                raise Exception(
                    f"[{llm_provider}] returned an empty response, please check your network connection and try again."
                )

        return _normalize_text_response(content, llm_provider)
    except Exception as e:
        return f"Error: {str(e)}"


def _limit_script_text(text: str | None, max_length: int, field_name: str) -> str:
    value = (text or "").strip()
    if len(value) <= max_length:
        return value

    # API 层已经用 Pydantic 做长度校验；这里继续兜底，是为了保护
    # WebUI 或内部服务直接调用 generate_script 时不会把超长提示词发送给模型，
    # 避免 token 成本异常和请求失败。
    logger.warning(
        f"{field_name} is too long and will be truncated to {max_length} characters."
    )
    return value[:max_length]


def _normalize_script_paragraph_number(paragraph_number: int | None) -> int:
    try:
        value = int(paragraph_number or MIN_SCRIPT_PARAGRAPH_NUMBER)
    except (TypeError, ValueError):
        value = MIN_SCRIPT_PARAGRAPH_NUMBER

    if value < MIN_SCRIPT_PARAGRAPH_NUMBER or value > MAX_SCRIPT_PARAGRAPH_NUMBER:
        # WebUI 和 API 都会限制范围；这里兜底处理内部调用，避免异常参数直接扩大
        # LLM 生成成本或生成空结果。
        logger.warning(
            "script paragraph_number is out of range and will be clamped: "
            f"{value}"
        )
        return max(MIN_SCRIPT_PARAGRAPH_NUMBER, min(value, MAX_SCRIPT_PARAGRAPH_NUMBER))

    return value


def build_script_prompt(
    video_subject: str,
    language: str = "",
    paragraph_number: int = 1,
    video_script_prompt: str = "",
    custom_system_prompt: str = "",
) -> str:
    paragraph_number = _normalize_script_paragraph_number(paragraph_number)
    video_script_prompt = _limit_script_text(
        video_script_prompt, MAX_SCRIPT_PROMPT_LENGTH, "video_script_prompt"
    )
    custom_system_prompt = _limit_script_text(
        custom_system_prompt, MAX_SCRIPT_SYSTEM_PROMPT_LENGTH, "custom_system_prompt"
    )

    # 将“脚本生成规则”和“运行时上下文”分开拼接。这样高级用户即使覆盖默认
    # system prompt，也不会漏掉视频主题、语言、段落数这些每次生成都必须带上的参数。
    prompt = custom_system_prompt or DEFAULT_SCRIPT_SYSTEM_PROMPT
    prompt += f"""

# Initialization:
- video subject: {video_subject}
- number of paragraphs: {paragraph_number}
""".rstrip()
    if language:
        prompt += f"\n- language: {language}"
    if video_script_prompt:
        prompt += f"""

# Additional User Requirements:
{video_script_prompt}
""".rstrip()

    return prompt


def generate_script(
    video_subject: str,
    language: str = "",
    paragraph_number: int = 1,
    video_script_prompt: str = "",
    custom_system_prompt: str = "",
) -> str:
    paragraph_number = _normalize_script_paragraph_number(paragraph_number)
    video_script_prompt = _limit_script_text(
        video_script_prompt, MAX_SCRIPT_PROMPT_LENGTH, "video_script_prompt"
    )
    custom_system_prompt = _limit_script_text(
        custom_system_prompt, MAX_SCRIPT_SYSTEM_PROMPT_LENGTH, "custom_system_prompt"
    )
    # Non-breaking prompt-store override: use user template for "script" step when set.
    # Falls back byte-identically to the hardcoded default when prompts.json is absent.
    _script_prompt_override = None
    try:
        from app.services import prompts as _ps
        _script_prompt_override = _ps.get_prompt("script")
    except Exception:
        _script_prompt_override = None

    if _script_prompt_override and not custom_system_prompt:
        try:
            prompt = _script_prompt_override.format(
                video_subject=video_subject,
                paragraph_number=paragraph_number,
                language=language or "same as video subject",
            )
            if video_script_prompt:
                prompt += f"\n\n# Additional User Requirements:\n{video_script_prompt}"
        except Exception:
            _script_prompt_override = None  # fall through to default

    if (not _script_prompt_override) or custom_system_prompt:
        prompt = build_script_prompt(
            video_subject=video_subject,
            language=language,
            paragraph_number=paragraph_number,
            video_script_prompt=video_script_prompt,
            custom_system_prompt=custom_system_prompt,
        )
    final_script = ""
    logger.info(
        "generating video script: "
        f"subject={video_subject}, paragraph_number={paragraph_number}, "
        f"has_custom_prompt={bool(video_script_prompt.strip())}, "
        f"has_custom_system_prompt={bool(custom_system_prompt.strip())}"
    )

    def format_response(response):
        # Clean the script
        # Remove asterisks, hashes
        response = response.replace("*", "")
        response = response.replace("#", "")

        # Remove markdown syntax
        response = re.sub(r"\[.*\]", "", response)
        response = re.sub(r"\(.*\)", "", response)

        # Split the script into paragraphs
        paragraphs = response.split("\n\n")

        # Join the selected paragraphs into a single string
        return "\n\n".join(paragraphs)

    for i in range(_max_retries):
        try:
            response = _generate_response(prompt=prompt)
            if response:
                final_script = format_response(response)
            else:
                logging.error("gpt returned an empty response")

            # g4f may return an error message
            if final_script and "当日额度已消耗完" in final_script:
                raise ValueError(final_script)

            if final_script:
                break
        except Exception as e:
            logger.error(f"failed to generate script: {e}")

        if i < _max_retries:
            logger.warning(f"failed to generate video script, trying again... {i + 1}")
    if "Error: " in final_script:
        logger.error(f"failed to generate video script: {final_script}")
    else:
        logger.success(f"completed: \n{final_script}")
    return final_script.strip()


def generate_terms(video_subject: str, video_script: str, amount: int = 5) -> List[str]:
    # Non-breaking prompt-store override for the "terms" step.
    _terms_prompt_override = None
    try:
        from app.services import prompts as _ps
        _terms_prompt_override = _ps.get_prompt("terms")
    except Exception:
        _terms_prompt_override = None

    if _terms_prompt_override:
        try:
            prompt = _terms_prompt_override.format(
                video_subject=video_subject,
                video_script=video_script,
                amount=amount,
            )
        except Exception:
            _terms_prompt_override = None

    if not _terms_prompt_override:
        prompt = f"""
# Role: Video Search Terms Generator

## Goals:
Generate {amount} search terms for stock videos, depending on the subject of a video.

## Constrains:
1. the search terms are to be returned as a json-array of strings.
2. each search term should consist of 2-4 words, always add the main subject of the video.
3. you must only return the json-array of strings. you must not return anything else. you must not return the script.
4. the search terms must be related to the subject of the video.
5. reply with english search terms only.
6. make terms cinematic: include timelapse, aerial, slow motion, dramatic, golden hour when possible.

## Output Example:
["golden hour mountains", "timelapse city traffic", "aerial beach sunset", "dramatic forest fog", "close-up old book pages"]

## Context:
### Video Subject
{video_subject}

### Video Script
{video_script}

Please note that you must use English for generating video search terms; Chinese is not accepted.
""".strip()

    logger.info(f"subject: {video_subject}")

    search_terms = []
    response = ""
    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if "Error: " in response:
                logger.error(f"failed to generate video script: {response}")
                return response
            search_terms = json.loads(response)
            if not isinstance(search_terms, list) or not all(
                isinstance(term, str) for term in search_terms
            ):
                logger.error("response is not a list of strings.")
                continue

        except Exception as e:
            logger.warning(f"failed to generate video terms: {str(e)}")
            if response:
                match = re.search(r"\[.*]", response)
                if match:
                    try:
                        search_terms = json.loads(match.group())
                    except Exception as e:
                        # 这里保留重试流程，但必须记录 LLM 返回的非标准 JSON，
                        # 否则后续排查搜索词为空时无法定位
                        # 是模型格式问题还是解析逻辑问题。
                        logger.warning(f"failed to generate video terms: {str(e)}")

        if search_terms and len(search_terms) > 0:
            break
        if i < _max_retries:
            logger.warning(f"failed to generate video terms, trying again... {i + 1}")

    logger.success(f"completed: \n{search_terms}")
    return search_terms


def _parse_scene_objects(text: str) -> list:
    """Robustly extract scene objects from an LLM reply: tolerant of ```fences,
    surrounding prose, and truncated/partial JSON arrays."""
    cleaned = re.sub(r"```[a-zA-Z]*", "", text).replace("```", "").strip()
    start = cleaned.find("[")
    if start != -1:
        try:
            v, _ = json.JSONDecoder().raw_decode(cleaned[start:])
            if isinstance(v, list):
                got = [x for x in v if isinstance(x, dict)]
                if got:
                    return got
        except Exception:
            pass
    # fallback: pull each flat {...} object (survives truncation/fences)
    out = []
    for m in re.finditer(r"\{[^{}]*\}", cleaned):
        try:
            out.append(json.loads(m.group()))
        except Exception:
            continue
    return out


def generate_storyboard(
    video_subject: str,
    video_script: str,
    scene_count: int = 8,
    style_prompt: str = "",
) -> List[dict]:
    """
    Разбивает рассказ на сцены для story-пайплайна.

    Возвращает список словарей:
        {"image_prompt": "...", "motion_prompt": "..."}
    image_prompt — англоязычный промпт для генерации картинки сцены,
    motion_prompt — короткое описание движения камеры/сцены для image-to-video.
    Стиль рисовки задаётся отдельно (style_prompt) и добавляется к каждому кадру,
    чтобы все сцены выглядели единообразно.
    """
    scene_count = max(2, min(int(scene_count or 8), 16))
    style_hint = style_prompt.strip() or "cinematic, painterly, dramatic lighting"

    # Non-breaking prompt-store override for the "storyboard" step.
    _storyboard_override = None
    try:
        from app.services import prompts as _ps
        _storyboard_override = _ps.get_prompt("storyboard")
    except Exception:
        _storyboard_override = None

    if _storyboard_override:
        try:
            prompt = _storyboard_override.format(
                video_subject=video_subject,
                video_script=video_script,
                scene_count=scene_count,
                style_prompt=style_hint,
            )
        except Exception:
            _storyboard_override = None

    if not _storyboard_override:
        prompt = f"""
# Role: Cinematic Storyboard Artist

## Goals:
Split the narration below into exactly {scene_count} visual scenes for a vertical
short video. The scenes must follow the narration in order, like a film director
would shoot them.

## Constrains:
1. return ONLY a json-array of {scene_count} objects, no other text.
2. each object has two string fields: "image_prompt" and "motion_prompt".
3. "image_prompt": an English text-to-image prompt for that moment of the story.
   - concrete subject + action + setting; concise, 14-26 words.
   - HISTORICAL ACCURACY: depict the correct era, nation, uniforms, vehicles and architecture truthfully; no anachronisms, no invented hardware.
   - HIDE AI WEAKNESS: for hard-to-render specifics (aircraft, machinery, weapons, recognizable faces) never use a clear centered hero shot - instead use a dramatic angle, silhouette, partial/cropped view, from behind, motion blur, smoke or haze, or focus on the environment, crowd reaction or aftermath.
   - CONSISTENCY: same protagonist, era, place and palette across ALL scenes; every scene must read as the SAME visual style - never drift into modern or generic looks.
   - vertical 9:16, single frame, no text/captions/watermark in the image.
4. "motion_prompt": short English description of subtle camera/scene motion
   (e.g. "slow push-in, dust drifting in light beams"), 5-15 words, no fast action.
5. do not use markdown.

## Output Example:
[{{"image_prompt": "an old merchant walking through an ancient desert market at dusk, warm torchlight, {style_hint}", "motion_prompt": "slow push-in, torch flames flickering"}}]

## Context:
### Video Subject
{video_subject}

### Narration
{video_script}
""".strip()

    logger.info(f"generating storyboard: {scene_count} scenes")
    scenes: List[dict] = []
    response = ""
    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            items = _parse_scene_objects(response)
            scenes = [
                {
                    "image_prompt": str(item.get("image_prompt", "")).strip(),
                    "motion_prompt": str(item.get("motion_prompt", "")).strip(),
                }
                for item in items
                if isinstance(item, dict) and item.get("image_prompt")
            ]
            if not scenes:
                logger.warning(f"storyboard parse got 0 scenes; raw head: {response[:200]!r}")
        except Exception as e:
            logger.warning(f"failed to generate storyboard: {str(e)}")

        if scenes:
            break
        if i < _max_retries:
            logger.warning(f"failed to generate storyboard, trying again... {i + 1}")

    # стиль добавляем к каждому кадру централизованно, чтобы LLM не «забывал» его
    if style_prompt.strip():
        for scene in scenes:
            if style_prompt.lower() not in scene["image_prompt"].lower():
                scene["image_prompt"] = f"{scene['image_prompt']}, {style_prompt.strip()}"

    logger.success(f"storyboard completed: {len(scenes)} scenes")
    return scenes


# =============================================================================
# Social publishing metadata
#
# 根据视频主题和脚本生成发布到短视频平台时常用的 title、caption 和 hashtags。
# 这块能力只复用现有 LLM provider，不接入任何外部发布服务，也不影响视频生成主链路。
# =============================================================================

# 不同平台的文案长度和 hashtag 数量偏好不同。这里使用保守上限，避免模型返回
# 过长内容后调用方还需要二次裁剪。
SOCIAL_PLATFORMS = {
    "tiktok": {"title_max": 100, "caption_max": 2200, "hashtag_count": 5},
    "youtube_shorts": {"title_max": 100, "caption_max": 5000, "hashtag_count": 3},
    "instagram_reels": {"title_max": 125, "caption_max": 2200, "hashtag_count": 8},
    "facebook_reels": {"title_max": 125, "caption_max": 2200, "hashtag_count": 5},
}
DEFAULT_SOCIAL_PLATFORM = "tiktok"
DEFAULT_SOCIAL_LANGUAGE = "auto"
MAX_SOCIAL_SUBJECT_LENGTH = 500
MAX_SOCIAL_SCRIPT_LENGTH = 8000
MAX_SOCIAL_LANGUAGE_LENGTH = 64

SOCIAL_PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "youtube_shorts": "YouTube Shorts",
    "instagram_reels": "Instagram Reels",
    "facebook_reels": "Facebook Reels",
}

# LLM 不可用时的通用兜底标签。这里故意不绑定某个国家或语种，保证 API
# 对中文、英文、越南语等不同场景都能返回可用结构。
DEFAULT_SOCIAL_HASHTAGS = [
    "#shorts",
    "#viral",
    "#trending",
    "#fyp",
    "#video",
    "#reels",
    "#creator",
    "#content",
]


def _resolve_social_platform(platform: str | None) -> str:
    value = (platform or "").strip().lower()
    return value if value in SOCIAL_PLATFORMS else DEFAULT_SOCIAL_PLATFORM


def _normalize_social_language(language: str | None) -> str:
    value = (language or DEFAULT_SOCIAL_LANGUAGE).strip()
    if len(value) > MAX_SOCIAL_LANGUAGE_LENGTH:
        logger.warning(
            "social metadata language is too long and will be truncated to "
            f"{MAX_SOCIAL_LANGUAGE_LENGTH} characters."
        )
        value = value[:MAX_SOCIAL_LANGUAGE_LENGTH]
    return value or DEFAULT_SOCIAL_LANGUAGE


def _limit_social_text(text: str | None, max_length: int, field_name: str) -> str:
    value = (text or "").strip()
    if len(value) <= max_length:
        return value

    # API 层会限制长度；这里继续兜底，是为了保护内部调用或未来 WebUI
    # 直接调用时不会把超长内容发送给模型，避免 token 成本异常。
    logger.warning(
        f"{field_name} is too long and will be truncated to {max_length} characters."
    )
    return value[:max_length]


def _social_language_instruction(language: str | None) -> str:
    language = _normalize_social_language(language)
    if language.lower() == DEFAULT_SOCIAL_LANGUAGE:
        return (
            "Use the same language as the video subject and script. If the subject "
            "and script use different languages, prefer the script language."
        )

    return f'Write "title" and "caption" in this language: {language}.'


def _clamp_text(text, max_length: int) -> str:
    value = ("" if text is None else str(text)).strip()
    if max_length and len(value) > max_length:
        return value[:max_length].rstrip()
    return value


def _normalize_hashtags(raw, count: int) -> List[str]:
    """
    将 LLM 返回的 hashtag 统一整理成 `#tag` 格式。

    LLM 可能返回字符串、数组、带空格的词组、重复标签或包含标点的内容。
    这里集中清洗，可以让接口响应结构稳定，也避免平台发布时出现空标签、
    重复标签或不符合常见格式的 hashtag。
    """
    if isinstance(raw, str):
        candidates = re.split(r"[\s,]+", raw)
    elif isinstance(raw, (list, tuple)):
        # 数组里的每一项视为一个完整标签，因此 "du lich" 会变成
        # "#dulich"，而不是拆成两个标签。
        candidates = [str(entry) for entry in raw]
    else:
        candidates = []

    seen = set()
    result: List[str] = []
    for item in candidates:
        tag = re.sub(r"[^\w]", "", item, flags=re.UNICODE)
        if not tag:
            continue
        key = tag.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(f"#{tag}")
        if count and len(result) >= count:
            break
    return result


def build_social_metadata_prompt(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
    platform: str = DEFAULT_SOCIAL_PLATFORM,
) -> str:
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    platform = _resolve_social_platform(platform)
    spec = SOCIAL_PLATFORMS[platform]
    label = SOCIAL_PLATFORM_LABELS.get(platform, platform)
    language_instruction = _social_language_instruction(language)

    prompt = f"""
# Role: Short-Video Social Media Copywriter

## Goal
Write engaging publishing metadata for a short video that will be posted on {label}.

## Constraints
1. Respond ONLY with a single valid minified JSON object. No markdown, no code fences, no commentary.
2. The JSON must contain exactly these keys: "title", "caption", "hashtags".
3. "title": a catchy hook, at most {spec['title_max']} characters.
4. "caption": an engaging description that ends with a call to action, at most {spec['caption_max']} characters. Do not put hashtags inside the caption.
5. "hashtags": a JSON array of exactly {spec['hashtag_count']} strings. Each must start with "#", contain no spaces, and be relevant to the topic and to {label}.
6. {language_instruction}

## Output Example
{{"title":"...","caption":"...","hashtags":["#example","#video"]}}

## Context
### Video Subject
{video_subject}

### Video Script
{video_script}
""".strip()
    return prompt


def _parse_social_metadata(response: str, platform: str) -> dict:
    spec = SOCIAL_PLATFORMS[_resolve_social_platform(platform)]

    data = None
    try:
        data = json.loads(response)
    except Exception:
        # 部分模型会在 JSON 外层包一段说明文字或 markdown fence。
        # API 调用方只需要稳定结构，所以这里尝试提取第一个 JSON object。
        match = re.search(r"\{.*\}", response or "", re.DOTALL)
        if match:
            data = json.loads(match.group())

    if not isinstance(data, dict):
        raise ValueError("social metadata response is not a JSON object")

    title = _clamp_text(data.get("title", ""), spec["title_max"])
    caption = _clamp_text(data.get("caption", ""), spec["caption_max"])
    hashtags = _normalize_hashtags(data.get("hashtags", []), spec["hashtag_count"])

    if not title and not caption:
        raise ValueError("social metadata response is missing both title and caption")

    return {"title": title, "caption": caption, "hashtags": hashtags}


def _fallback_social_metadata(
    video_subject: str, video_script: str, platform: str
) -> dict:
    spec = SOCIAL_PLATFORMS[_resolve_social_platform(platform)]
    subject = (video_subject or "").strip()
    script = (video_script or "").strip()

    title = subject
    if not title and script:
        # 没有主题时，用脚本第一句兜底生成 title，避免接口返回空标题。
        title = re.split(r"(?<=[.!?。！？])\s+", script)[0]

    return {
        "title": _clamp_text(title, spec["title_max"]),
        "caption": _clamp_text(script or subject, spec["caption_max"]),
        "hashtags": _normalize_hashtags(
            DEFAULT_SOCIAL_HASHTAGS, spec["hashtag_count"]
        ),
    }


def generate_social_metadata(
    video_subject: str,
    video_script: str = "",
    language: str = DEFAULT_SOCIAL_LANGUAGE,
    platform: str = DEFAULT_SOCIAL_PLATFORM,
) -> dict:
    """
    生成短视频发布文案元数据。

    返回结构固定为 `{"title": str, "caption": str, "hashtags": List[str]}`。
    如果 LLM 不可用或返回格式异常，会降级为通用启发式结果，保证 API
    调用方始终拿到可展示、可发布前编辑的数据结构。
    """
    platform = _resolve_social_platform(platform)
    language = _normalize_social_language(language)
    video_subject = _limit_social_text(
        video_subject, MAX_SOCIAL_SUBJECT_LENGTH, "video_subject"
    )
    video_script = _limit_social_text(
        video_script, MAX_SOCIAL_SCRIPT_LENGTH, "video_script"
    )
    # Non-breaking prompt-store override for the "metadata" step.
    _metadata_override = None
    try:
        from app.services import prompts as _ps
        _metadata_override = _ps.get_prompt("metadata")
    except Exception:
        _metadata_override = None

    if _metadata_override:
        try:
            spec = SOCIAL_PLATFORMS[platform]
            label = SOCIAL_PLATFORM_LABELS.get(platform, platform)
            language_instruction = _social_language_instruction(language)
            prompt = _metadata_override.format(
                platform=label,
                title_max=spec["title_max"],
                caption_max=spec["caption_max"],
                hashtag_count=spec["hashtag_count"],
                language_instruction=language_instruction,
                video_subject=video_subject,
                video_script=video_script,
            )
        except Exception:
            _metadata_override = None

    if not _metadata_override:
        prompt = build_social_metadata_prompt(
            video_subject=video_subject,
            video_script=video_script,
            language=language,
            platform=platform,
        )
    logger.info(
        f"generating social metadata: platform={platform}, language={language}"
    )

    response = ""
    for i in range(_max_retries):
        try:
            response = _generate_response(prompt)
            if isinstance(response, str) and "Error: " in response:
                logger.error(f"failed to generate social metadata: {response}")
                break
            metadata = _parse_social_metadata(response, platform)
            logger.success(f"completed: \n{metadata}")
            return metadata
        except Exception as e:
            logger.warning(f"failed to parse social metadata: {str(e)}")

        if i < _max_retries - 1:
            logger.warning(
                f"failed to generate social metadata, trying again... {i + 1}"
            )

    logger.warning("falling back to heuristic social metadata")
    return _fallback_social_metadata(video_subject, video_script, platform)


if __name__ == "__main__":
    video_subject = "生命的意义是什么"
    script = generate_script(
        video_subject=video_subject, language="zh-CN", paragraph_number=1
    )
    print("######################")
    print(script)
    search_terms = generate_terms(
        video_subject=video_subject, video_script=script, amount=5
    )
    print("######################")
    print(search_terms)

def generate_video_topics(niche: str, count: int = 10, language: str = "English") -> List[str]:
    """Generate evergreen, high-curiosity video TITLE ideas for a faceless niche
    channel. No external trends API - uses the configured LLM. Evergreen by design
    (no dates/news) so the backlog stays usable for months."""
    # Non-breaking prompt override: use user template if set, else keep hardcoded default.
    try:
        from app.services import prompts as _prompts_svc
        _override = _prompts_svc.get_prompt("topics")
    except Exception:
        _override = None

    if _override:
        try:
            prompt = _override.format(niche=niche, count=count, language=language)
        except Exception:
            _override = None  # fall through to default below

    if not _override:
        prompt = (
            f"You are a viral short-video strategist for a faceless {niche} YouTube channel.\n"
            f"Generate {count} highly clickable, curiosity-driven video titles in {language} "
            f"for cinematic narrated story shorts.\n"
            f"Rules: 6-12 words each, strong curiosity or emotion, evergreen (no dates/news), "
            f"each implies a dramatic story arc.\n"
            f"Return ONLY a JSON array of {count} strings, nothing else."
        )
    resp = _generate_response(prompt)
    cleaned = re.sub(r"```[a-zA-Z]*", "", resp).replace("```", "").strip()
    titles = []
    start = cleaned.find("[")
    if start != -1:
        try:
            arr, _ = json.JSONDecoder().raw_decode(cleaned[start:])
            if isinstance(arr, list):
                titles = [str(x).strip() for x in arr if str(x).strip()]
        except Exception:
            pass
    if not titles:
        titles = [m.strip() for m in re.findall(r"\"([^\"]{6,})\"", cleaned)]
    return titles[:count]


def generate_documentary_script(title: str, source_text: str, language: str = "English") -> str:
    """Factual micro-documentary narration grounded STRICTLY in the sourced text.
    Does not invent names/dates/numbers/events that are not in the source."""
    src = source_text[:2600]
    _override = None
    try:
        from app.services import prompts as _ps
        _override = _ps.get_prompt("documentary")
    except Exception:
        _override = None
    if _override:
        try:
            prompt = _override.format(title=title, source_text=src, language=language)
        except Exception:
            _override = None
    if not _override:
        prompt = (
            f"You are an elite short-documentary writer. From the SOURCED FACTS below write the "
            f"voiceover for a 40-55 second vertical short (85-130 words) in {language} about: {title}.\n\n"
            f"WRITING RULES:\n"
            f"1. ONE clear angle - pick the single most surprising or dramatic TRUE thing here. The "
            f"viewer must instantly grasp WHAT this is and WHY it is astonishing.\n"
            f"2. Hook - open with a punchy concrete fact (a number, a stake, a paradox). Never 'Imagine'.\n"
            f"3. Coherent build - every sentence advances the SAME story; no disconnected fact-dump.\n"
            f"4. Payoff - end on one striking, memorable line.\n"
            f"5. STRICTLY faithful - use ONLY facts present in the source. Do NOT invent or guess names, "
            f"dates, numbers, capabilities or events. If a detail is not in the source, leave it out.\n"
            f"6. Short spoken sentences, vivid but plain. No markdown, no labels.\n"
            f"Return ONLY the narration text.\n\n"
            f"## Sourced facts (Wikipedia)\n{src}"
        )
    return _generate_response(prompt).strip()


def translate_narration(text: str, target_language: str) -> str:
    """Translate a narration script into target_language, natural and spoken,
    same meaning and roughly the same length. Returns only the translation."""
    # Non-breaking prompt-store override for the "translate" step.
    _translate_override = None
    try:
        from app.services import prompts as _ps
        _translate_override = _ps.get_prompt("translate")
    except Exception:
        _translate_override = None

    if _translate_override:
        try:
            prompt = _translate_override.format(
                target_language=target_language,
                text=text,
            )
        except Exception:
            _translate_override = None

    if not _translate_override:
        prompt = (
            f"Translate the following short-video narration into {target_language}. "
            f"Keep it natural and spoken, same meaning and roughly the same length. "
            f"Return ONLY the translation, no notes or quotes.\n\n{text}"
        )
    return _generate_response(prompt).strip()


def review_storyboard(video_subject: str, source_text: str, scenes: list, style_hint: str = "") -> list:
    """Fact-check + art-direction pass over the storyboard BEFORE image generation.
    Fixes anachronisms/inaccuracies, enforces the visual style, and rewrites
    AI-error-prone clear hero shots of hard objects into safer compositions.
    Returns corrected scenes (same schema); on any failure returns input unchanged."""
    if not scenes:
        return scenes
    try:
        scenes_json = json.dumps(
            [{"image_prompt": s.get("image_prompt", ""), "motion_prompt": s.get("motion_prompt", "")} for s in scenes],
            ensure_ascii=False,
        )
    except Exception:
        return scenes
    src = source_text[:1500]
    _override = None
    try:
        from app.services import prompts as _ps
        _override = _ps.get_prompt("review")
    except Exception:
        _override = None
    if _override:
        try:
            prompt = _override.format(video_subject=video_subject, style_hint=style_hint, source_text=src, scenes_json=scenes_json)
        except Exception:
            _override = None
    if not _override:
        prompt = (
            f"You are a fact-checker and art director for a historical short documentary about "
            f"'{video_subject}'. Review the storyboard JSON and FIX each image_prompt:\n"
            f"1. ACCURACY: remove anything that contradicts the facts/narration or the correct era and "
            f"nation; no anachronisms, no invented or wrong-looking hardware; keep it period-correct.\n"
            f"2. STYLE: every image_prompt must clearly carry this visual style and not drift: {style_hint}.\n"
            f"3. HIDE AI WEAKNESS: if a prompt shows a hard-to-render specific (aircraft, machinery, weapon, "
            f"recognizable face) as a clear centered hero shot, rewrite it as a silhouette, dramatic angle, "
            f"partial/cropped view, from behind, through smoke/haze, or an environmental/reaction shot.\n"
            f"Keep the SAME number of scenes and the SAME JSON schema (array of objects with string fields "
            f'"image_prompt" and "motion_prompt"). Return ONLY the corrected JSON array.\n\n'
            f"## Facts / narration\n{src}\n\n## Storyboard\n{scenes_json}"
        )
    resp = _generate_response(prompt)
    fixed = _parse_scene_objects(resp)
    out = [
        {"image_prompt": str(x.get("image_prompt", "")).strip(), "motion_prompt": str(x.get("motion_prompt", "")).strip()}
        for x in fixed
        if isinstance(x, dict) and x.get("image_prompt")
    ]
    # apply style to any prompt that lost it
    if style_hint.strip():
        for sc in out:
            if style_hint.lower()[:20] not in sc["image_prompt"].lower():
                sc["image_prompt"] = f"{sc['image_prompt']}, {style_hint.strip()}"
    return out if len(out) >= max(1, len(scenes) // 2) else scenes
