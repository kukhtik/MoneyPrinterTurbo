#!/usr/bin/env bash
# ===========================================================================
# MoneyPrinterTurbo autostart
#   1) brings up an SSH SOCKS5 tunnel through a supported-region VM (US/EU)
#      so the Gemini API (image + LLM) is reachable from a non-blocked IP,
#   2) verifies the exit country,
#   3) launches the WebUI with the proxy wired into its environment.
#
# Both the AI image calls (requests) and the Gemini LLM (genai REST transport)
# honor HTTPS_PROXY, so routing egress through the tunnel unblocks the whole
# pipeline. Local UI traffic bypasses the proxy via NO_PROXY.
#
# Usage:
#   ./run.sh          # start tunnel (if needed) + WebUI
#   ./run.sh --stop   # tear down the tunnel this script manages
# ===========================================================================
set -euo pipefail
DIR="$(cd -- "$(dirname -- "$0")" && pwd)"; cd "$DIR"

# ----------------------------- CONFIG (edit) -------------------------------
SOCKS_PORT="${SOCKS_PORT:-1080}"
# Option A - gcloud (preferred for a GCE VM). Leave GCE_INSTANCE empty to use B.
GCE_INSTANCE="${GCE_INSTANCE:-moneyprinterturbo}"     # e.g. tradingbot-vm
GCE_ZONE="${GCE_ZONE:-us-central1-c}"             # e.g. europe-west1-b
# Option B - plain ssh (used when GCE_INSTANCE is empty)
SSH_TARGET="${SSH_TARGET:-}"         # e.g. user@34.12.34.56
SSH_KEY="${SSH_KEY:-}"               # e.g. ~/.ssh/gce_key (optional)
# ---------------------------------------------------------------------------

RUN_DIR="$DIR/.run"; mkdir -p "$RUN_DIR"
PIDFILE="$RUN_DIR/tunnel.pid"; LOGFILE="$RUN_DIR/tunnel.log"
PY="$DIR/.venv/bin/python"; [ -x "$PY" ] || PY="python3"
MANAGED=0

port_open() {
  "$PY" -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(('127.0.0.1',int(sys.argv[1])))==0 else 1)" "$1" 2>/dev/null
}

build_ssh_cmd() {
  local opts="-N -D 127.0.0.1:$SOCKS_PORT -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=accept-new"
  if [ -n "$GCE_INSTANCE" ]; then
    echo "gcloud compute ssh $GCE_INSTANCE ${GCE_ZONE:+--zone $GCE_ZONE} -- $opts"
  elif [ -n "$SSH_TARGET" ]; then
    echo "ssh ${SSH_KEY:+-i $SSH_KEY} $opts $SSH_TARGET"
  else
    echo "ERROR: set GCE_INSTANCE (+GCE_ZONE) or SSH_TARGET at the top of run.sh" >&2
    exit 1
  fi
}

start_tunnel() {
  if port_open "$SOCKS_PORT"; then
    echo "[tunnel] port $SOCKS_PORT already open - reusing existing tunnel"
    MANAGED=0; return
  fi
  local cmd; cmd="$(build_ssh_cmd)"
  echo "[tunnel] starting: $cmd"
  ( while true; do
      eval "$cmd" >>"$LOGFILE" 2>&1 || true
      echo "[tunnel] link dropped, reconnecting in 5s" >>"$LOGFILE"
      sleep 5
    done ) &
  echo "$!" > "$PIDFILE"; MANAGED=1
  local i
  for i in $(seq 1 30); do port_open "$SOCKS_PORT" && break; sleep 1; done
  if ! port_open "$SOCKS_PORT"; then
    echo "[tunnel] FAILED to open SOCKS port. Last log lines:"
    tail -n 15 "$LOGFILE" 2>/dev/null || true
    exit 1
  fi
  echo "[tunnel] up on 127.0.0.1:$SOCKS_PORT"
}

check_egress() {
  local c
  c="$(curl -s --max-time 15 --socks5-hostname "127.0.0.1:$SOCKS_PORT" https://ipinfo.io/country 2>/dev/null | tr -d '\r\n ' || true)"
  if [ -z "$c" ]; then
    echo "[egress] WARN: could not detect exit country (continuing)"
    return
  fi
  echo "[egress] traffic exits from country: $c"
  case "$c" in
    RU|BY) echo "[egress] *** $c is NOT supported by Gemini API - turn OFF the VPN on the VM! ***" ;;
  esac
}

stop_tunnel() {
  if [ -f "$PIDFILE" ]; then
    local pid; pid="$(cat "$PIDFILE")"
    pkill -P "$pid" 2>/dev/null || true
    kill "$pid" 2>/dev/null || true
    rm -f "$PIDFILE"
    echo "[tunnel] stopped"
  fi
  pkill -f "D 127.0.0.1:$SOCKS_PORT" 2>/dev/null || true
}

if [ "${1:-}" = "--stop" ]; then
  stop_tunnel; exit 0
fi

start_tunnel
check_egress

export HTTPS_PROXY="socks5h://127.0.0.1:$SOCKS_PORT"
export HTTP_PROXY="socks5h://127.0.0.1:$SOCKS_PORT"
export ALL_PROXY="socks5h://127.0.0.1:$SOCKS_PORT"
export NO_PROXY="localhost,127.0.0.1,::1"
export https_proxy="$HTTPS_PROXY" http_proxy="$HTTP_PROXY" all_proxy="$ALL_PROXY" no_proxy="$NO_PROXY"

cleanup() { if [ "$MANAGED" = "1" ]; then stop_tunnel; fi; }
trap cleanup EXIT INT TERM

echo "[webui] launching WebUI via proxy $HTTPS_PROXY (Ctrl+C stops both)"
./webui.sh
