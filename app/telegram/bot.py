"""
Telegram bot — full-parity client of the MoneyPrinterTurbo REST API.

Commands
--------
/start, /help      — main menu
/create [subject]  — start video creation flow
/library           — browse recent tasks
/advisor [q]       — ask the AI advisor
/settings          — view / edit masked config & genres

Token is read from config [telegram].bot_token or env TELEGRAM_BOT_TOKEN.
The token is NEVER logged.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

from loguru import logger
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from app.telegram.client import APIError, MPTClient

# ------------------------------------------------------------------ #
# Conversation states
# ------------------------------------------------------------------ #
(
    STATE_SUBJECT,
    STATE_GENRE,
    STATE_LANGUAGE,
    STATE_SOURCE,
    STATE_ASPECT,
    STATE_VOICE,
    STATE_CONFIRM,
    STATE_ADVISOR_QUESTION,
    STATE_SETTINGS_CHOICE,
    STATE_SETTINGS_VALUE,
    STATE_YT_TITLE,
    STATE_YT_DESC,
    STATE_GENRE_CREATE_ID,
    STATE_GENRE_CREATE_NAME,
) = range(14)

# Callback data prefixes (keep short to fit Telegram 64-byte limit)
CB_MENU = "menu:"
CB_GENRE = "genre:"
CB_LANG = "lang:"
CB_SRC = "src:"
CB_ASPECT = "aspect:"
CB_VOICE = "voice:"
CB_TASK_ACTION = "task:"
CB_SETTINGS = "cfg:"
CB_YT = "yt:"
CB_TRANSLATE = "tr:"
CB_SHUTDOWN = "shutdown:"

TELEGRAM_FILE_SIZE_LIMIT = 50 * 1024 * 1024  # 50 MB

ASPECT_LABELS = {
    "9:16": "Portrait 9:16",
    "16:9": "Landscape 16:9",
    "1:1": "Square 1:1",
}

LANGUAGE_OPTIONS = [
    ("ru", "Русский"),
    ("en", "English"),
    ("zh", "中文"),
    ("es", "Español"),
    ("de", "Deutsch"),
    ("fr", "Français"),
    ("ja", "日本語"),
    ("ko", "한국어"),
]

SOURCE_OPTIONS = [
    ("pexels", "Pexels (stock)"),
    ("pixabay", "Pixabay (stock)"),
    ("local", "Local materials"),
]

# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _client() -> MPTClient:
    return MPTClient()


def _menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎬 Создать видео", callback_data=f"{CB_MENU}create"),
            InlineKeyboardButton("📚 Библиотека", callback_data=f"{CB_MENU}library"),
        ],
        [
            InlineKeyboardButton("⚙️ Настройки", callback_data=f"{CB_MENU}settings"),
            InlineKeyboardButton("💡 Советчик", callback_data=f"{CB_MENU}advisor"),
        ],
    ])


def _mask_value(key: str, value: object) -> str:
    """Return a masked representation for sensitive config fields."""
    sensitive_keywords = (
        "key", "secret", "token", "password", "pass", "api",
    )
    key_lower = key.lower()
    if any(kw in key_lower for kw in sensitive_keywords):
        if value and str(value).strip():
            return "задан ✓"
        return "не задан ✗"
    return str(value)


async def _api_call(update: Update, coro) -> Optional[object]:
    """Run an API coroutine, send a user-friendly error on failure."""
    try:
        return await coro
    except APIError as exc:
        msg = exc.message
        if exc.status_code == 401:
            msg = "Ошибка авторизации. Проверьте api_key в config.toml."
        await _reply(update, f"⚠️ {msg}")
        return None
    except Exception as exc:
        logger.exception("Unexpected API error")
        await _reply(update, f"⚠️ Сервер недоступен или ошибка: {exc}")
        return None


async def _reply(update: Update, text: str, reply_markup=None, parse_mode=None) -> None:
    """Send or edit a message depending on context (message vs callback)."""
    kwargs: dict = {"text": text}
    if reply_markup:
        kwargs["reply_markup"] = reply_markup
    if parse_mode:
        kwargs["parse_mode"] = parse_mode
    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(**kwargs)
        except Exception:
            await update.callback_query.message.reply_text(**kwargs)
    elif update.message:
        await update.message.reply_text(**kwargs)


def _task_state_label(state) -> str:
    # Normalise: Redis may return the state as a string (e.g. "-1", "1", "4").
    try:
        state = int(state)
    except (TypeError, ValueError):
        pass
    labels = {
        -1: "❌ Ошибка",          # TASK_STATE_FAILED
        1:  "✅ Готово",           # TASK_STATE_COMPLETE
        4:  "🔄 В обработке",     # TASK_STATE_PROCESSING
    }
    return labels.get(state, f"⏳ Состояние {state}")


# ------------------------------------------------------------------ #
# /start  /help
# ------------------------------------------------------------------ #

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "👋 *Добро пожаловать в MoneyPrinterTurbo Bot!*\n\n"
        "Я — полноценный клиент веб-интерфейса Storybeam. "
        "Вы можете создавать видео, просматривать задачи, настраивать параметры "
        "и получать советы от ИИ.\n\n"
        "Выберите действие:"
    )
    await update.message.reply_text(
        text, reply_markup=_menu_keyboard(), parse_mode=ParseMode.MARKDOWN
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "📖 *Доступные команды*\n\n"
        "/start — главное меню\n"
        "/create [тема] — создать видео\n"
        "/library — список задач\n"
        "/advisor [вопрос] — ИИ-советчик\n"
        "/settings — настройки\n"
        "/shutdown — выключить сервер\n"
        "/help — эта справка\n\n"
        "Кнопки главного меню дублируют все команды."
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ------------------------------------------------------------------ #
# Main-menu callback dispatcher
# ------------------------------------------------------------------ #

async def cb_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    action = update.callback_query.data[len(CB_MENU):]

    if action == "create":
        return await _create_start(update, context)
    if action == "library":
        await _library_show(update, context)
        return ConversationHandler.END
    if action == "settings":
        await _settings_show(update, context)
        return STATE_SETTINGS_CHOICE
    if action == "advisor":
        await _reply(
            update,
            "💡 Задайте вопрос советчику (или опишите контекст).\n"
            "Пример: *Какой жанр лучше для русской аудитории?*",
            parse_mode=ParseMode.MARKDOWN,
        )
        return STATE_ADVISOR_QUESTION
    return ConversationHandler.END


# ------------------------------------------------------------------ #
# CREATE VIDEO FLOW
# ------------------------------------------------------------------ #

async def cmd_create(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point: /create [subject]"""
    args = context.args or []
    if args:
        subject = " ".join(args)
        context.user_data["subject"] = subject
        return await _ask_genre(update, context)

    await _reply(update, "🎬 Введите тему видео (или нажмите «Придумай тему» ниже):",
                 reply_markup=InlineKeyboardMarkup([[
                     InlineKeyboardButton("💡 Придумай тему", callback_data=f"{CB_MENU}gen_topic"),
                 ]]))
    return STATE_SUBJECT


async def _create_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Called from menu callback."""
    await _reply(update, "🎬 Введите тему видео (или нажмите «Придумай тему» ниже):",
                 reply_markup=InlineKeyboardMarkup([[
                     InlineKeyboardButton("💡 Придумай тему", callback_data=f"{CB_MENU}gen_topic"),
                 ]]))
    return STATE_SUBJECT


async def recv_subject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["subject"] = update.message.text.strip()
    return await _ask_genre(update, context)


async def cb_gen_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Generate a random topic suggestion."""
    await update.callback_query.answer("Генерирую тему…")
    topics = await _api_call(
        update,
        _client().generate_topics(niche="short video", count=1, language="Russian"),
    )
    if not topics:
        return STATE_SUBJECT
    subject = topics[0] if isinstance(topics, list) and topics else str(topics)
    context.user_data["subject"] = subject
    await _reply(update, f"💡 Предлагаю тему: *{subject}*\n\nОтправьте свою или продолжайте с этой:",
                 reply_markup=InlineKeyboardMarkup([[
                     InlineKeyboardButton("✅ Использовать эту", callback_data=f"{CB_GENRE}__use_suggested__"),
                 ]]),
                 parse_mode=ParseMode.MARKDOWN)
    return STATE_SUBJECT


async def _ask_genre(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    genres = await _api_call(update, _client().list_genres())
    if genres is None:
        return ConversationHandler.END

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for g in genres:
        gid = g.get("id", "")
        gname = g.get("name", gid)
        btn = InlineKeyboardButton(gname, callback_data=f"{CB_GENRE}{gid}")
        row.append(btn)
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("⏭ Пропустить (без жанра)", callback_data=f"{CB_GENRE}__none__")])

    await _reply(update, "🎭 Выберите жанр видео:", reply_markup=InlineKeyboardMarkup(buttons))
    return STATE_GENRE


async def cb_genre(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_GENRE):]

    if raw == "__use_suggested__":
        return await _ask_genre(update, context)

    if raw == "__none__":
        context.user_data["genre"] = None
        context.user_data["genre_defaults"] = {}
    else:
        # Load genre defaults
        genres = await _api_call(update, _client().list_genres())
        genre_obj = next((g for g in (genres or []) if g.get("id") == raw), None)
        context.user_data["genre"] = raw
        context.user_data["genre_defaults"] = (genre_obj or {}).get("defaults", {})
        # Apply genre aspect as default if set
        if genre_obj and genre_obj.get("aspect"):
            context.user_data.setdefault("aspect", genre_obj["aspect"])

    return await _ask_language(update, context)


async def _ask_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    buttons = [
        [InlineKeyboardButton(label, callback_data=f"{CB_LANG}{code}")]
        for code, label in LANGUAGE_OPTIONS
    ]
    buttons.append([InlineKeyboardButton("⏭ По умолчанию (авто)", callback_data=f"{CB_LANG}__auto__")])
    await _reply(update, "🌐 Язык видео:", reply_markup=InlineKeyboardMarkup(buttons))
    return STATE_LANGUAGE


async def cb_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_LANG):]
    context.user_data["language"] = "" if raw == "__auto__" else raw
    return await _ask_source(update, context)


async def _ask_source(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    buttons = [
        [InlineKeyboardButton(label, callback_data=f"{CB_SRC}{code}")]
        for code, label in SOURCE_OPTIONS
    ]
    await _reply(update, "📦 Источник видеоматериалов:", reply_markup=InlineKeyboardMarkup(buttons))
    return STATE_SOURCE


async def cb_source(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_SRC):]
    context.user_data["source"] = raw
    return await _ask_aspect(update, context)


async def _ask_aspect(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    buttons = [
        [InlineKeyboardButton(label, callback_data=f"{CB_ASPECT}{code}")]
        for code, label in ASPECT_LABELS.items()
    ]
    await _reply(update, "📐 Соотношение сторон:", reply_markup=InlineKeyboardMarkup(buttons))
    return STATE_ASPECT


async def cb_aspect(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_ASPECT):]
    context.user_data["aspect"] = raw
    return await _ask_voice(update, context)


async def _ask_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    voices = await _api_call(update, _client().list_voices())
    if voices is None:
        return ConversationHandler.END

    # Show first 16 voices to avoid oversized keyboards
    voice_list = voices[:16]
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for v in voice_list:
        name = v.get("name", "")
        display = v.get("display_name", name)
        gender_icon = "♀" if v.get("gender", "").lower() == "female" else "♂" if v.get("gender") else ""
        label = f"{gender_icon} {display}"[:32]
        btn = InlineKeyboardButton(label, callback_data=f"{CB_VOICE}{name}"[:64])
        row.append(btn)
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("⏭ По умолчанию", callback_data=f"{CB_VOICE}__default__")])

    await _reply(update, "🎤 Выберите голос TTS:", reply_markup=InlineKeyboardMarkup(buttons))
    return STATE_VOICE


async def cb_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_VOICE):]
    context.user_data["voice"] = None if raw == "__default__" else raw
    return await _confirm_create(update, context)


async def _confirm_create(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    ud = context.user_data
    subject = ud.get("subject", "")
    genre = ud.get("genre") or "нет"
    lang = ud.get("language") or "авто"
    source = ud.get("source", "pexels")
    aspect = ASPECT_LABELS.get(ud.get("aspect", "9:16"), ud.get("aspect", "9:16"))
    voice = ud.get("voice") or "по умолчанию"

    text = (
        "📋 *Параметры создания:*\n\n"
        f"• Тема: {subject}\n"
        f"• Жанр: {genre}\n"
        f"• Язык: {lang}\n"
        f"• Источник: {source}\n"
        f"• Соотношение: {aspect}\n"
        f"• Голос: {voice}\n\n"
        "Подтвердить создание?"
    )
    buttons = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Создать", callback_data=f"{CB_MENU}confirm_create"),
            InlineKeyboardButton("❌ Отмена", callback_data=f"{CB_MENU}cancel"),
        ]
    ])
    await _reply(update, text, reply_markup=buttons, parse_mode=ParseMode.MARKDOWN)
    return STATE_CONFIRM


async def cb_confirm_create(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer("Создаю задачу…")
    ud = context.user_data

    params: dict = {
        "video_subject": ud.get("subject", ""),
        "video_source": ud.get("source", "pexels"),
        "video_aspect": ud.get("aspect", "9:16"),
        "video_language": ud.get("language", ""),
    }
    if ud.get("voice"):
        params["voice_name"] = ud["voice"]

    # Apply genre defaults on top
    genre_defaults = ud.get("genre_defaults", {})
    for k, v in genre_defaults.items():
        if k not in params:
            params[k] = v

    task_id = await _api_call(update, _client().create_video(params))
    if not task_id:
        return ConversationHandler.END

    status_text = f"🚀 Задача создана!\nID: `{task_id}`\n\nОжидайте прогресса…"
    status_msg = await update.callback_query.message.reply_text(
        status_text, parse_mode=ParseMode.MARKDOWN
    )

    # Store for background polling
    context.user_data["active_task_id"] = task_id
    context.user_data["status_msg_id"] = status_msg.message_id

    # Launch background polling
    asyncio.create_task(
        _poll_task(
            context,
            task_id=task_id,
            chat_id=update.callback_query.message.chat_id,
            message_id=status_msg.message_id,
            bot=context.bot,
        )
    )

    context.user_data.clear()
    return ConversationHandler.END


async def cb_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await _reply(update, "❌ Отменено.", reply_markup=_menu_keyboard())
    return ConversationHandler.END


# ------------------------------------------------------------------ #
# Task polling (background)
# ------------------------------------------------------------------ #

async def _poll_task(
    context: ContextTypes.DEFAULT_TYPE,
    task_id: str,
    chat_id: int,
    message_id: int,
    bot,
) -> None:
    client = _client()
    interval = 5  # seconds
    max_polls = 720  # 1 hour max

    for _ in range(max_polls):
        await asyncio.sleep(interval)
        try:
            task = await client.get_task(task_id)
        except APIError as exc:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"⚠️ Ошибка опроса задачи: {exc.message}",
            )
            return
        except Exception as exc:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"⚠️ Сервер недоступен: {exc}",
            )
            return

        # Normalise state: Redis may return it as a string.
        raw_state = task.get("state", -1)
        try:
            state = int(raw_state)
        except (TypeError, ValueError):
            state = raw_state
        progress = task.get("progress", 0)
        stage = task.get("stage", "")

        if state == 1:
            # TASK_STATE_COMPLETE
            videos = task.get("videos", []) or task.get("combined_videos", [])
            video_url = videos[0] if videos else None

            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"✅ Видео готово! (ID: `{task_id}`)",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton(
                            "⬇️ Скачать", callback_data=f"{CB_TASK_ACTION}dl:{task_id}"
                        ),
                        InlineKeyboardButton(
                            "🌍 Перевести", callback_data=f"{CB_TRANSLATE}start:{task_id}"
                        ),
                    ],
                    [
                        InlineKeyboardButton(
                            "▶️ YouTube", callback_data=f"{CB_YT}upload:{task_id}"
                        ),
                    ],
                ]),
            )

            # Try to send the video file
            if video_url:
                await _send_video_file(bot, chat_id, task_id, video_url)
            return

        if state == -1:
            # TASK_STATE_FAILED
            err = task.get("error", "")
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"❌ Ошибка задачи:\n{err or 'Неизвестная ошибка'}",
            )
            return

        # Still running — update progress
        stage_text = f"\nЭтап: {stage}" if stage else ""
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=f"⏳ Обработка видео…\n"
                 f"Прогресс: {progress}%{stage_text}\n"
                 f"ID: `{task_id}`",
            parse_mode=ParseMode.MARKDOWN,
        )

    # Timed out
    await bot.edit_message_text(
        chat_id=chat_id,
        message_id=message_id,
        text=f"⏰ Таймаут ожидания задачи {task_id}. Проверьте /library.",
    )


async def _send_video_file(bot, chat_id: int, task_id: str, video_url: str) -> None:
    """Download the video and send it (or notify if too large)."""
    client = _client()
    try:
        # Derive file_path from the URL (path after /api/v1/stream/ or /api/v1/download/)
        # URL format: http://host:port/api/v1/stream/{task_id}/file.mp4
        from urllib.parse import urlparse
        parsed = urlparse(video_url)
        path = parsed.path
        for prefix in ("/api/v1/stream/", "/api/v1/download/"):
            if path.startswith(prefix):
                file_path = path[len(prefix):]
                break
        else:
            # Fallback: use task_id to guess path
            file_path = f"{task_id}/combined-1.mp4"

        video_bytes = await client.download_file(file_path)

        if len(video_bytes) > TELEGRAM_FILE_SIZE_LIMIT:
            from app.config import config as cfg
            base = f"http://{cfg.listen_host}:{cfg.listen_port}"
            download_link = f"{base}/api/v1/download/{file_path}"
            await bot.send_message(
                chat_id=chat_id,
                text=(
                    f"📦 Видео превышает 50 МБ — загрузите напрямую:\n"
                    f"`{download_link}`\n\n"
                    f"⚠️ Ссылка работает только внутри сети, где запущен сервер."
                ),
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        await bot.send_video(chat_id=chat_id, video=video_bytes, caption=f"ID: {task_id}")

    except Exception as exc:
        logger.warning(f"Could not send video file: {exc}")
        await bot.send_message(
            chat_id=chat_id,
            text=f"⚠️ Не удалось отправить файл: {exc}\nПроверьте задачу в /library.",
        )


# ------------------------------------------------------------------ #
# LIBRARY
# ------------------------------------------------------------------ #

async def cmd_library(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _library_show(update, context)


async def _library_show(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    data = await _api_call(update, _client().list_tasks(page=1, page_size=10))
    if data is None:
        return

    tasks = data.get("tasks", []) if isinstance(data, dict) else []
    total = data.get("total", 0) if isinstance(data, dict) else 0

    if not tasks:
        await _reply(update, "📚 Задач пока нет.")
        return

    lines = [f"📚 *Задачи* (всего: {total})\n"]
    buttons: list[list[InlineKeyboardButton]] = []

    for t in tasks:
        tid = t.get("task_id", "?")
        state = t.get("state", -1)
        progress = t.get("progress", 0)
        label = _task_state_label(state)
        short_id = tid[:8]
        lines.append(f"• `{short_id}…` {label} {progress}%")
        buttons.append([
            InlineKeyboardButton(
                f"⬇️ {short_id}", callback_data=f"{CB_TASK_ACTION}dl:{tid}"
            ),
            InlineKeyboardButton(
                f"🌍 Пер.", callback_data=f"{CB_TRANSLATE}start:{tid}"
            ),
            InlineKeyboardButton(
                f"🗑 Удал.", callback_data=f"{CB_TASK_ACTION}del:{tid}"
            ),
        ])

    await _reply(
        update,
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode=ParseMode.MARKDOWN,
    )


async def cb_task_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_TASK_ACTION):]
    action, task_id = raw.split(":", 1)

    if action == "dl":
        await _download_and_send(update, context, task_id)
    elif action == "del":
        result = await _api_call(update, _client().delete_task(task_id))
        if result is not None:
            await _reply(update, f"🗑 Задача `{task_id[:8]}…` удалена.", parse_mode=ParseMode.MARKDOWN)


async def _download_and_send(update: Update, context: ContextTypes.DEFAULT_TYPE, task_id: str) -> None:
    task = await _api_call(update, _client().get_task(task_id))
    if task is None:
        return

    raw_state = task.get("state", -1)
    try:
        state = int(raw_state)
    except (TypeError, ValueError):
        state = raw_state
    if state != 1:  # TASK_STATE_COMPLETE
        await _reply(update, f"⏳ Задача ещё не завершена. {_task_state_label(state)}")
        return

    videos = task.get("videos", []) or task.get("combined_videos", [])
    if not videos:
        await _reply(update, "⚠️ Видеофайлы не найдены.")
        return

    msg = await update.callback_query.message.reply_text("⬇️ Загружаю видео…")
    await _send_video_file(context.bot, update.callback_query.message.chat_id, task_id, videos[0])
    await msg.delete()


# ------------------------------------------------------------------ #
# TRANSLATE
# ------------------------------------------------------------------ #

async def cb_translate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer("Запускаю перевод…")
    raw = update.callback_query.data[len(CB_TRANSLATE):]
    action, task_id = raw.split(":", 1)

    if action == "start":
        job_id = await _api_call(
            update,
            _client().start_translate(task_id),
        )
        if not job_id:
            return

        status_msg = await update.callback_query.message.reply_text(
            f"🌍 Перевод запущен.\nJob ID: `{job_id}`\nОжидайте…",
            parse_mode=ParseMode.MARKDOWN,
        )
        asyncio.create_task(
            _poll_translate(
                job_id=job_id,
                chat_id=update.callback_query.message.chat_id,
                message_id=status_msg.message_id,
                bot=context.bot,
            )
        )


async def _poll_translate(job_id: str, chat_id: int, message_id: int, bot) -> None:
    client = _client()
    for _ in range(360):  # 30 min max
        await asyncio.sleep(5)
        try:
            status = await client.get_translate_status(job_id)
        except Exception as exc:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"⚠️ Ошибка опроса перевода: {exc}",
            )
            return

        s = status.get("status", "")
        progress = status.get("progress", 0)
        languages = status.get("languages", [])

        if s in ("done", "completed"):
            results = status.get("results", {})
            lang_list = ", ".join(languages) or "все языки"
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"✅ Перевод завершён!\nЯзыки: {lang_list}\nРезультаты: {len(results)} файлов.",
            )
            return
        if s == "error":
            err = status.get("error", "")
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"❌ Ошибка перевода:\n{err}",
            )
            return

        lang_list = ", ".join(languages[:5]) if languages else "…"
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=f"🌍 Перевод…\nПрогресс: {progress}%\nЯзыки: {lang_list}",
        )


# ------------------------------------------------------------------ #
# YOUTUBE UPLOAD
# ------------------------------------------------------------------ #

async def cb_yt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    raw = update.callback_query.data[len(CB_YT):]
    action, task_id = raw.split(":", 1)

    if action == "upload":
        # Check if YT is configured first
        yt_status = await _api_call(update, _client().youtube_status())
        if yt_status is None:
            return ConversationHandler.END
        if not yt_status.get("configured"):
            await _reply(update, "⚠️ YouTube не настроен. Добавьте client_secret в /settings.")
            return ConversationHandler.END
        if not yt_status.get("authorized"):
            await _reply(update, "⚠️ YouTube не авторизован. Пройдите OAuth в веб-интерфейсе.")
            return ConversationHandler.END

        context.user_data["yt_task_id"] = task_id
        await _reply(update, "📺 Введите заголовок видео для YouTube (до 100 символов):")
        return STATE_YT_TITLE
    return ConversationHandler.END


async def recv_yt_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    title = update.message.text.strip()[:100]
    context.user_data["yt_title"] = title
    await update.message.reply_text("📝 Введите описание (или отправьте '-' для пропуска):")
    return STATE_YT_DESC


async def recv_yt_desc(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    desc = "" if text == "-" else text[:5000]
    task_id = context.user_data.get("yt_task_id", "")
    title = context.user_data.get("yt_title", "Video")

    result = await _api_call(
        update,
        _client().youtube_upload(task_id=task_id, title=title, description=desc),
    )
    if result:
        url = result.get("youtube_url", "")
        await update.message.reply_text(
            f"✅ Загружено на YouTube!\n{url}", parse_mode=ParseMode.MARKDOWN
        )
    context.user_data.pop("yt_task_id", None)
    context.user_data.pop("yt_title", None)
    return ConversationHandler.END


# ------------------------------------------------------------------ #
# ADVISOR
# ------------------------------------------------------------------ #

async def cmd_advisor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    args = context.args or []
    if args:
        question = " ".join(args)
        await _run_advisor(update, context, question)
        return ConversationHandler.END

    await _reply(
        update,
        "💡 Введите вопрос для ИИ-советчика:\n"
        "Пример: *Какой жанр лучше всего подходит для ниши кулинарии?*",
        parse_mode=ParseMode.MARKDOWN,
    )
    return STATE_ADVISOR_QUESTION


async def recv_advisor_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    question = update.message.text.strip() if update.message else ""
    await _run_advisor(update, context, question)
    return ConversationHandler.END


async def _run_advisor(update: Update, context: ContextTypes.DEFAULT_TYPE, question: str) -> None:
    thinking_msg = None
    if update.message:
        thinking_msg = await update.message.reply_text("💭 Советчик думает…")
    elif update.callback_query:
        await update.callback_query.message.reply_text("💭 Советчик думает…")

    result = await _api_call(
        update,
        _client().ask_advisor(
            context={"question": question},
            question=question if question else None,
        ),
    )
    if thinking_msg:
        await thinking_msg.delete()

    if result is None:
        return

    suggestions = result.get("suggestions", [])
    warnings = result.get("warnings", [])

    parts = []
    if suggestions:
        parts.append("💡 *Советы:*\n" + "\n".join(f"• {s}" for s in suggestions))
    if warnings:
        parts.append("⚠️ *Предупреждения:*\n" + "\n".join(f"• {w}" for w in warnings))
    if not parts:
        parts.append("Советчик не дал рекомендаций.")

    msg = update.message or update.callback_query.message
    await msg.reply_text("\n\n".join(parts), parse_mode=ParseMode.MARKDOWN)


# ------------------------------------------------------------------ #
# SETTINGS
# ------------------------------------------------------------------ #

async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await _settings_show(update, context)
    return STATE_SETTINGS_CHOICE


async def _settings_show(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cfg = await _api_call(update, _client().get_config())
    if cfg is None:
        return

    lines = ["⚙️ *Текущие настройки* (секреты скрыты)\n"]

    for section_key in ("app", "ui", "azure", "siliconflow"):
        section = cfg.get(section_key, {})
        if not section:
            continue
        lines.append(f"\n*[{section_key}]*")
        for k, v in list(section.items())[:12]:
            display = _mask_value(k, v)
            lines.append(f"  {k}: {display}")

    lines.append(
        "\n⚠️ *Никогда не отправляйте секреты (ключи API) в чат* — "
        "они остаются в истории Telegram.\n"
        "Используйте веб-интерфейс для управления секретами."
    )

    buttons = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✏️ Изменить параметр", callback_data=f"{CB_SETTINGS}edit"),
            InlineKeyboardButton("🎭 Жанры", callback_data=f"{CB_SETTINGS}genres"),
        ],
        [InlineKeyboardButton("« Назад", callback_data=f"{CB_MENU}back")],
    ])

    await _reply(update, "\n".join(lines), reply_markup=buttons, parse_mode=ParseMode.MARKDOWN)


async def cb_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    action = update.callback_query.data[len(CB_SETTINGS):]

    if action == "edit":
        await _reply(
            update,
            "✏️ Введите параметр в формате:\n"
            "`ключ значение`\n\n"
            "Например: `language ru` или `video_aspect 16:9`\n\n"
            "⚠️ Не отправляйте API-ключи в чат!",
            parse_mode=ParseMode.MARKDOWN,
        )
        return STATE_SETTINGS_VALUE

    if action == "genres":
        await _genres_show(update, context)
        return STATE_SETTINGS_CHOICE

    # back
    await _reply(update, "Главное меню:", reply_markup=_menu_keyboard())
    return ConversationHandler.END


async def recv_settings_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text.strip()
    parts = text.split(None, 1)
    if len(parts) < 2:
        await update.message.reply_text("⚠️ Формат: `ключ значение`", parse_mode=ParseMode.MARKDOWN)
        return STATE_SETTINGS_VALUE

    key, value = parts[0], parts[1]
    sensitive_keywords = ("key", "secret", "token", "password", "api")
    if any(kw in key.lower() for kw in sensitive_keywords):
        await update.message.reply_text(
            "🔒 Вы пытаетесь установить секретное значение через чат.\n"
            "Это небезопасно — значение останется в истории Telegram.\n"
            "Пожалуйста, используйте веб-интерфейс для установки секретов."
        )
        return STATE_SETTINGS_VALUE

    result = await _api_call(update, _client().update_config({key: value}))
    if result is not None:
        await update.message.reply_text(f"✅ Параметр `{key}` обновлён.", parse_mode=ParseMode.MARKDOWN)
    return ConversationHandler.END


async def _genres_show(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    genres = await _api_call(update, _client().list_genres())
    if genres is None:
        return

    if not genres:
        text = "🎭 Жанров пока нет."
    else:
        lines = ["🎭 *Жанры:*\n"]
        for g in genres:
            builtin_mark = " (встроенный)" if g.get("builtin") else ""
            lines.append(f"• *{g['name']}* (`{g['id']}`){builtin_mark}")
        text = "\n".join(lines)

    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Создать жанр", callback_data=f"{CB_SETTINGS}genre_create")],
        [InlineKeyboardButton("« Назад", callback_data=f"{CB_SETTINGS}back_to_settings")],
    ])
    await _reply(update, text, reply_markup=buttons, parse_mode=ParseMode.MARKDOWN)


# ------------------------------------------------------------------ #
# SHUTDOWN
# ------------------------------------------------------------------ #

async def cmd_shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Ask for inline confirmation before shutting down."""
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Да, выключить", callback_data=f"{CB_SHUTDOWN}yes"),
            InlineKeyboardButton("❌ Отмена", callback_data=f"{CB_SHUTDOWN}no"),
        ]
    ])
    await _reply(update, "⚠️ Выключить сервер?\n\nСервер остановится, бот тоже завершит работу.", reply_markup=keyboard)


async def cb_shutdown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    action = update.callback_query.data[len(CB_SHUTDOWN):]

    if action == "no":
        await _reply(update, "❌ Отменено.")
        return

    # action == "yes"
    await _reply(update, "🛑 Останавливаю сервер…")
    result = await _api_call(update, _client().shutdown())
    if result is not None:
        await _reply(update, "✅ Сервер остановлен.")
    # Stop the bot's own updater so the process exits cleanly
    asyncio.create_task(_stop_application(context.application))


async def _stop_application(application) -> None:
    """Stop polling after a short delay to let the reply be sent."""
    await asyncio.sleep(1.0)
    await application.stop()


async def cb_settings_extra(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.callback_query.answer()
    action = update.callback_query.data[len(CB_SETTINGS):]

    if action == "genre_create":
        await _reply(update, "🎭 Введите ID нового жанра (латиница, без пробелов):")
        return STATE_GENRE_CREATE_ID

    if action == "back_to_settings":
        await _settings_show(update, context)
        return STATE_SETTINGS_CHOICE

    return ConversationHandler.END


async def recv_genre_create_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    gid = update.message.text.strip().replace(" ", "_").lower()
    context.user_data["new_genre_id"] = gid
    await update.message.reply_text(f"OK. ID: `{gid}`\nТеперь введите название жанра:", parse_mode=ParseMode.MARKDOWN)
    return STATE_GENRE_CREATE_NAME


async def recv_genre_create_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = update.message.text.strip()
    gid = context.user_data.pop("new_genre_id", "custom")
    result = await _api_call(update, _client().create_genre(id=gid, name=name))
    if result:
        await update.message.reply_text(f"✅ Жанр *{name}* создан!", parse_mode=ParseMode.MARKDOWN)
    return ConversationHandler.END


# ------------------------------------------------------------------ #
# Application factory
# ------------------------------------------------------------------ #

def get_bot_token() -> str:
    """Read token from config.toml [telegram] or env. NEVER log it."""
    env_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if env_token:
        return env_token
    try:
        from app.config import config as cfg
        telegram_section = cfg._cfg.get("telegram", {})
        return telegram_section.get("bot_token", "")
    except Exception:
        return ""


def build_application(token: str) -> Application:
    """Build and configure the telegram Application."""
    app = Application.builder().token(token).build()

    # ---- Conversation: create video ----
    create_conv = ConversationHandler(
        entry_points=[
            CommandHandler("create", cmd_create),
            CallbackQueryHandler(cb_menu, pattern=f"^{CB_MENU}create$"),
            CallbackQueryHandler(cb_menu, pattern=f"^{CB_MENU}gen_topic$"),
        ],
        states={
            STATE_SUBJECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_subject),
                CallbackQueryHandler(cb_gen_topic, pattern=f"^{CB_MENU}gen_topic$"),
                CallbackQueryHandler(cb_genre, pattern=f"^{CB_GENRE}"),
            ],
            STATE_GENRE: [
                CallbackQueryHandler(cb_genre, pattern=f"^{CB_GENRE}"),
            ],
            STATE_LANGUAGE: [
                CallbackQueryHandler(cb_language, pattern=f"^{CB_LANG}"),
            ],
            STATE_SOURCE: [
                CallbackQueryHandler(cb_source, pattern=f"^{CB_SRC}"),
            ],
            STATE_ASPECT: [
                CallbackQueryHandler(cb_aspect, pattern=f"^{CB_ASPECT}"),
            ],
            STATE_VOICE: [
                CallbackQueryHandler(cb_voice, pattern=f"^{CB_VOICE}"),
            ],
            STATE_CONFIRM: [
                CallbackQueryHandler(cb_confirm_create, pattern=f"^{CB_MENU}confirm_create$"),
                CallbackQueryHandler(cb_cancel, pattern=f"^{CB_MENU}cancel$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cb_cancel),
            CallbackQueryHandler(cb_cancel, pattern=f"^{CB_MENU}cancel$"),
        ],
        allow_reentry=True,
    )

    # ---- Conversation: advisor ----
    advisor_conv = ConversationHandler(
        entry_points=[
            CommandHandler("advisor", cmd_advisor),
            CallbackQueryHandler(cb_menu, pattern=f"^{CB_MENU}advisor$"),
        ],
        states={
            STATE_ADVISOR_QUESTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_advisor_question),
            ],
        },
        fallbacks=[CommandHandler("cancel", cb_cancel)],
        allow_reentry=True,
    )

    # ---- Conversation: settings ----
    settings_conv = ConversationHandler(
        entry_points=[
            CommandHandler("settings", cmd_settings),
            CallbackQueryHandler(cb_menu, pattern=f"^{CB_MENU}settings$"),
        ],
        states={
            STATE_SETTINGS_CHOICE: [
                CallbackQueryHandler(cb_settings, pattern=f"^{CB_SETTINGS}(edit|genres|back)$"),
                CallbackQueryHandler(cb_settings_extra, pattern=f"^{CB_SETTINGS}(genre_create|back_to_settings)$"),
            ],
            STATE_SETTINGS_VALUE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_settings_value),
            ],
            STATE_GENRE_CREATE_ID: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_genre_create_id),
            ],
            STATE_GENRE_CREATE_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_genre_create_name),
            ],
        },
        fallbacks=[CommandHandler("cancel", cb_cancel)],
        allow_reentry=True,
    )

    # ---- Conversation: YouTube upload ----
    yt_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_yt, pattern=f"^{CB_YT}upload:"),
        ],
        states={
            STATE_YT_TITLE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_yt_title),
            ],
            STATE_YT_DESC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recv_yt_desc),
            ],
        },
        fallbacks=[CommandHandler("cancel", cb_cancel)],
        allow_reentry=True,
    )

    # Register handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("library", cmd_library))
    app.add_handler(create_conv)
    app.add_handler(advisor_conv)
    app.add_handler(settings_conv)
    app.add_handler(yt_conv)

    # Standalone callbacks (outside conversations)
    app.add_handler(CallbackQueryHandler(cb_task_action, pattern=f"^{CB_TASK_ACTION}"))
    app.add_handler(CallbackQueryHandler(cb_translate, pattern=f"^{CB_TRANSLATE}"))
    app.add_handler(CommandHandler("shutdown", cmd_shutdown))
    app.add_handler(CallbackQueryHandler(cb_shutdown, pattern=f"^{CB_SHUTDOWN}"))

    return app
