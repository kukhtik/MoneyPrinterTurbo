#!/bin/bash
# Bring up the whole Storybeam stack (idempotent). Run after a WSL restart:
#   bash /home/kukhtik/MoneyPrinterTurbo/start_all.sh
# For auto-start on Windows login, add a Task Scheduler task running:
#   wsl.exe -d Ubuntu bash -lc "bash /home/kukhtik/MoneyPrinterTurbo/start_all.sh"
cd "$(dirname "$0")" || exit 1
RUN=.run; mkdir -p "$RUN"
PROXY="socks5h://127.0.0.1:1080"
PY=.venv/bin/python

port_open() { ss -tln 2>/dev/null | grep -q ":$1 "; }
wait_port() { for _ in $(seq 1 "${2:-30}"); do port_open "$1" && return 0; sleep 1; done; return 1; }

# 1) SOCKS tunnel (US egress for Google / ElevenLabs)
if port_open 1080; then
  echo "[tunnel] already up"
else
  echo "[tunnel] starting..."
  nohup bash "$RUN/tunnel_loop.sh" >"$RUN/tunnel.log" 2>&1 &
  wait_port 1080 35 && echo "[tunnel] up" || echo "[tunnel] FAILED (see $RUN/tunnel.log) — generation will be offline"
fi

# 2) API (routes LLM/image/Veo/voice through the tunnel; localhost bypasses proxy)
if port_open 8081; then
  echo "[api] already up"
else
  echo "[api] starting..."
  HTTPS_PROXY=$PROXY HTTP_PROXY=$PROXY ALL_PROXY=$PROXY NO_PROXY=127.0.0.1,localhost,172.28.160.1 \
    nohup "$PY" main.py >"$RUN/api.log" 2>&1 &
  wait_port 8081 25 && echo "[api] up on :8081" || echo "[api] FAILED (see $RUN/api.log)"
fi

# 3) Frontend (Vite dev server)
if port_open 5173; then
  echo "[web] already up"
else
  echo "[web] starting..."
  ( cd frontend && VITE_API_TARGET=http://127.0.0.1:8081 \
      nohup npm run dev -- --host 127.0.0.1 --port 5173 >"../$RUN/web.log" 2>&1 & )
  wait_port 5173 30 && echo "[web] up on :5173" || echo "[web] FAILED (see $RUN/web.log)"
fi

# 4) Telegram bot
if pgrep -f "[r]un_telegram_bot" >/dev/null; then
  echo "[bot] already up"
else
  echo "[bot] starting..."
  nohup "$PY" run_telegram_bot.py >"$RUN/bot.log" 2>&1 &
  sleep 3
  pgrep -f "[r]un_telegram_bot" >/dev/null && echo "[bot] up" || echo "[bot] FAILED (see $RUN/bot.log)"
fi

echo "--- listening ---"
ss -tln 2>/dev/null | grep -E ":1080|:8081|:5173" || echo "  (nothing — check logs in $RUN/)"
echo "WebUI: http://127.0.0.1:5173"
