#!/usr/bin/env python
"""
Root launcher for the MoneyPrinterTurbo Telegram bot.

Usage:
    python run_telegram_bot.py

Prerequisites:
    - config.toml must have [telegram] enabled = true and bot_token set,
      OR set env TELEGRAM_BOT_TOKEN=<token>
    - The FastAPI server must be running (default http://127.0.0.1:8080)
    - python-telegram-bot and httpx must be installed

The token is read from config only — it is NEVER hardcoded here and
NEVER written to any log output.
"""

import os
import sys

# Ensure project root is on the path when run directly
_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def main() -> None:
    # 1. Load config
    try:
        from app.config import config as cfg
    except Exception as exc:
        print(f"[telegram] Cannot load config: {exc}", file=sys.stderr)
        sys.exit(1)

    # 2. Check enabled flag
    telegram_section = cfg._cfg.get("telegram", {})
    enabled = telegram_section.get("enabled", False)

    # Allow override via env (useful for containers)
    env_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if env_token and not enabled:
        print(
            "[telegram] TELEGRAM_BOT_TOKEN env var is set but [telegram] enabled = false "
            "in config.toml. Set enabled = true to start the bot.",
            file=sys.stderr,
        )
        sys.exit(0)

    if not enabled:
        print(
            "[telegram] Bot is disabled.\n"
            "To enable: set [telegram] enabled = true and bot_token = '...' in config.toml\n"
            "  (or export TELEGRAM_BOT_TOKEN=... before running)",
            file=sys.stderr,
        )
        sys.exit(0)

    # 3. Resolve token (config first, env fallback)
    bot_token = telegram_section.get("bot_token", "").strip() or env_token

    if not bot_token:
        print(
            "[telegram] bot_token is not set.\n"
            "Add bot_token = '<your-token>' under [telegram] in config.toml\n"
            "or export TELEGRAM_BOT_TOKEN=<your-token> before running.",
            file=sys.stderr,
        )
        sys.exit(1)

    # 4. Build and start — import here so deps are not required at top level
    try:
        from app.telegram.bot import build_application
    except ImportError as exc:
        print(
            f"[telegram] Missing dependency: {exc}\n"
            "Run: pip install 'python-telegram-bot>=21.0' httpx",
            file=sys.stderr,
        )
        sys.exit(1)

    base_url = f"http://{cfg.listen_host}:{cfg.listen_port}"
    print(f"[telegram] Connecting to API at {base_url}")
    print("[telegram] Starting Telegram bot (polling)…  Ctrl-C to stop.")

    # Token intentionally not printed
    application = build_application(bot_token)
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
