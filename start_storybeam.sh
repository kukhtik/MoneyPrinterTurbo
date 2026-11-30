#!/usr/bin/env bash
# Storybeam launcher — restores proxy routing required for Gemini (geo-blocked in BY).
# Proxy chain: WSL -> Windows portproxy (0.0.0.0:12334) -> Hiddify on Windows 127.0.0.1:12334
# The portproxy + firewall rule must exist on the Windows side (see setup notes).

set -e
cd "$(dirname "$0")"

# Hermes/CI shells may export a PYTHONPATH pointing at another interpreter's
# site-packages (e.g. python3.14), which corrupts imports inside this venv.
unset PYTHONPATH

# Optional outbound proxy. Leave unset for direct access (Pexels/Edge work
# directly); set it only when your network requires Gemini/Veo egress.
# Example: export STORYBEAM_PROXY="socks5h://127.0.0.1:1080"
if [ -n "${STORYBEAM_PROXY:-}" ]; then
  export HTTP_PROXY="$STORYBEAM_PROXY"
  export HTTPS_PROXY="$STORYBEAM_PROXY"
  export ALL_PROXY="$STORYBEAM_PROXY"
  export NO_PROXY="localhost,127.0.0.1,::1"
fi

exec .venv/bin/python -m uvicorn app.asgi:app --host 127.0.0.1 --port 8080
