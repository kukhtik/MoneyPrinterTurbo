#!/usr/bin/env bash
# MPT / Storybeam launcher — restores proxy routing required for Gemini (geo-blocked in BY).
# Proxy chain: WSL -> Windows portproxy (0.0.0.0:12334) -> Hiddify on Windows 127.0.0.1:12334
# The portproxy + firewall rule must exist on the Windows side (see setup notes).

set -e
cd /home/kukhtik/MoneyPrinterTurbo

# Hermes/CI shells may export a PYTHONPATH pointing at another interpreter's
# site-packages (e.g. python3.14), which corrupts imports inside this venv.
unset PYTHONPATH

export HTTP_PROXY="socks5h://192.168.240.1:12334"
export HTTPS_PROXY="socks5h://192.168.240.1:12334"
export ALL_PROXY="socks5h://192.168.240.1:12334"
export NO_PROXY="localhost,127.0.0.1,::1,192.168.240.1"

exec .venv/bin/python -m uvicorn app.asgi:app --host 127.0.0.1 --port 8080
