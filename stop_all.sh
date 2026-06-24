#!/bin/bash
# Stop the Storybeam stack (tunnel, API, web, bot). Bracket tricks avoid self-match.
pkill -f "[r]un_telegram_bot" && echo "[bot] stopped" || echo "[bot] not running"
pkill -f "[t]unnel_loop.sh"; pkill -f "[-]D 127.0.0.1:1080" && echo "[tunnel] stopped" || echo "[tunnel] not running"
pkill -f "[v]ite" && echo "[web] stopped" || echo "[web] not running"
for pid in $(pgrep -f "[.]venv/bin/python main.py"); do kill "$pid" 2>/dev/null; done
echo "[api] stopped"
