"""
Entry point: python -m app.telegram

Checks config and starts polling.
"""

import sys

from app.telegram.bot import build_application, get_bot_token


def main() -> None:
    try:
        from app.config import config as cfg
        telegram_section = cfg._cfg.get("telegram", {})
        enabled = telegram_section.get("enabled", False)
    except Exception as exc:
        print(f"[telegram] Failed to read config: {exc}", file=sys.stderr)
        enabled = True  # allow env-only mode

    token = get_bot_token()

    if not enabled:
        print(
            "[telegram] Bot is disabled. Set [telegram] enabled = true in config.toml to activate.",
            file=sys.stderr,
        )
        sys.exit(0)

    if not token or not token.strip():
        print(
            "[telegram] bot_token is not set. "
            "Set [telegram] bot_token = '...' in config.toml "
            "or export TELEGRAM_BOT_TOKEN=... before running.",
            file=sys.stderr,
        )
        sys.exit(1)

    application = build_application(token)
    print("[telegram] Starting polling…  (Ctrl-C to stop)")
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
