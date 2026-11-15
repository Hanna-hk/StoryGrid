#!/usr/bin/env bash
# =============================================================================
# Content Hub × kleiner & bold: one command to install and start everything.
#
#   ./run.sh              install what's missing, start backend + frontend, open the browser
#   ./run.sh --test       run the backend tests instead
#   ./run.sh --reinstall  force a fresh install of all packages, then start
#   ./run.sh --no-browser start without opening the browser
#
# Works on macOS, Linux and Windows (in "Git Bash", which comes with Git for Windows).
# Needs: Python 3.10+ and Node.js 18+.
# API keys go in a file called .env next to this script (see .env.example). Optional.
# Stop everything with Ctrl+C.
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
LOGS="$ROOT/logs"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
URL="http://localhost:$FRONTEND_PORT"

MODE="run"
OPEN_BROWSER=1
for arg in "$@"; do
  case "$arg" in
    --test) MODE="test" ;;
    --reinstall) rm -rf "$BACKEND/.venv" "$FRONTEND/node_modules" ;;
    --no-browser) OPEN_BROWSER=0 ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg (try --help)"; exit 1 ;;
  esac
done

say()  { printf '\033[1;34m▸ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✓ %s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

# --- 1. Find Python 3.10+ ------------------------------------------------------
PYTHON=""
for candidate in python3 python "py -3"; do
  if $candidate -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    PYTHON="$candidate"; break
  fi
done
[ -n "$PYTHON" ] || fail "Python 3.10 or newer not found. Install it from https://www.python.org (on Windows tick 'Add python.exe to PATH')."
ok "Python: $($PYTHON --version 2>&1)"

# --- 2. Find Node.js 18+ -------------------------------------------------------
if [ "$MODE" = "run" ]; then
  command -v node >/dev/null 2>&1 || fail "Node.js not found. Install the LTS version from https://nodejs.org"
  NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
  [ "$NODE_MAJOR" -ge 18 ] || fail "Node.js $(node --version) is too old. Install version 18 or newer."
  ok "Node.js: $(node --version)"
fi

# --- 3. Load API keys from .env (optional) ------------------------------------
if [ -f "$ROOT/.env" ]; then
  set -a
  eval "$(sed -e 's/\r$//' -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' "$ROOT/.env")"
  set +a
  ok "Loaded settings from .env"
else
  say "No .env file: running in basic mode (copy .env.example to .env to add AI keys)."
fi

# --- 4. Backend: virtual environment + packages --------------------------------
VENV="$BACKEND/.venv"
if [ -x "$VENV/Scripts/python.exe" ]; then VPY="$VENV/Scripts/python.exe"; else VPY="$VENV/bin/python"; fi
if [ ! -x "$VPY" ]; then
  say "Creating Python environment (first run only)…"
  $PYTHON -m venv "$VENV" || fail "Could not create the Python environment in backend/.venv"
  if [ -x "$VENV/Scripts/python.exe" ]; then VPY="$VENV/Scripts/python.exe"; else VPY="$VENV/bin/python"; fi
fi

REQ_FILES=("$BACKEND/requirements.txt")
[ "$MODE" = "test" ] && REQ_FILES+=("$BACKEND/requirements-dev.txt")
REQ_HASH="$("$VPY" -c 'import hashlib,sys; print(hashlib.sha1(b"".join(open(f,"rb").read() for f in sys.argv[1:])).hexdigest())' "${REQ_FILES[@]}")"
STAMP="$VENV/.installed-$MODE"
if [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$REQ_HASH" ]; then
  say "Installing Python packages (a few minutes the first time)…"
  "$VPY" -m pip install --upgrade pip >/dev/null
  PIP_ARGS=()
  for f in "${REQ_FILES[@]}"; do PIP_ARGS+=(-r "$f"); done
  "$VPY" -m pip install "${PIP_ARGS[@]}" || fail "pip install failed (see the messages above)."
  echo "$REQ_HASH" > "$STAMP"
fi
ok "Python packages ready"

# --- Test mode -----------------------------------------------------------------
if [ "$MODE" = "test" ]; then
  say "Running backend tests…"
  cd "$BACKEND" && exec "$VPY" -m pytest -q
fi

# --- 5. Frontend packages ------------------------------------------------------
NPM_STAMP="$FRONTEND/node_modules/.installed-lock"
LOCK_HASH="$("$VPY" -c 'import hashlib,sys; print(hashlib.sha1(open(sys.argv[1],"rb").read()).hexdigest())' "$FRONTEND/package-lock.json")"
if [ ! -f "$FRONTEND/node_modules/vite/bin/vite.js" ] || [ ! -f "$NPM_STAMP" ] || [ "$(cat "$NPM_STAMP")" != "$LOCK_HASH" ]; then
  say "Installing frontend packages (first run only)…"
  (cd "$FRONTEND" && npm ci --no-audit --no-fund) || fail "npm install failed (see the messages above)."
  echo "$LOCK_HASH" > "$NPM_STAMP"
fi
ok "Frontend packages ready"

# --- 6. Ports free? --------------------------------------------------------------
port_busy() { "$VPY" -c 'import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(("127.0.0.1", int(sys.argv[1])))==0 else 1)' "$1"; }
port_busy "$BACKEND_PORT" && fail "Port $BACKEND_PORT is already in use (is the app already running in another window?)."
port_busy "$FRONTEND_PORT" && fail "Port $FRONTEND_PORT is already in use (is the app already running in another window?)."

# --- 7. Start both, stop both on Ctrl+C ------------------------------------------
mkdir -p "$LOGS"
PIDS=()
cleanup() {
  trap - INT TERM EXIT
  echo
  say "Stopping…"
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
  ok "Stopped. Logs are in $LOGS"
}
trap cleanup INT TERM EXIT

say "Starting backend on port $BACKEND_PORT…"
(cd "$BACKEND" && exec "$VPY" -m uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT") >"$LOGS/backend.log" 2>&1 &
PIDS+=($!)

wait_for() {  # url, seconds, name, log file
  "$VPY" - "$1" "$2" <<'PY' || { tail -n 30 "$4" >&2; fail "$3 did not start. Last lines of $4 are shown above."; }
import sys, time, urllib.request
url, seconds = sys.argv[1], int(sys.argv[2])
end = time.time() + seconds
while time.time() < end:
    try:
        urllib.request.urlopen(url, timeout=2)
        sys.exit(0)
    except Exception:
        time.sleep(1)
sys.exit(1)
PY
}
wait_for "http://127.0.0.1:$BACKEND_PORT/api/health" 90 "The backend" "$LOGS/backend.log"
ok "Backend running"

say "Starting frontend on port $FRONTEND_PORT…"
(cd "$FRONTEND" && VITE_BACKEND_URL="http://127.0.0.1:$BACKEND_PORT" exec node node_modules/vite/bin/vite.js --host --port "$FRONTEND_PORT" --strictPort) >"$LOGS/frontend.log" 2>&1 &
PIDS+=($!)
wait_for "http://127.0.0.1:$FRONTEND_PORT" 60 "The frontend" "$LOGS/frontend.log"
ok "Frontend running"

AI_STATUS="$("$VPY" - "http://127.0.0.1:$BACKEND_PORT/api/ai/status" <<'PY' 2>/dev/null || true
import json, sys, urllib.request
s = json.load(urllib.request.urlopen(sys.argv[1]))
ai = "AI: %s (%s)" % (s["provider"], s["model"]) if s["enabled"] else "AI: off (basic mode)"
print(ai, "| Pictures:", s["media"]["images"], "| Video:", s["media"]["video"], "| Translation:", " -> ".join(s["translation"]["order"]))
PY
)"

echo
printf '\033[1;32m  Content Hub is running:  %s\033[0m\n' "$URL"
[ -n "$AI_STATUS" ] && echo "  $AI_STATUS"
echo "  Logs: $LOGS   ·   Stop: Ctrl+C"
echo

if [ "$OPEN_BROWSER" = 1 ]; then
  case "${OSTYPE:-}" in
    darwin*) open "$URL" ;;
    msys*|cygwin*|win32*) cmd.exe //c start "" "$URL" >/dev/null 2>&1 || true ;;
    *) command -v xdg-open >/dev/null 2>&1 && xdg-open "$URL" >/dev/null 2>&1 || true ;;
  esac
fi

# Keep running until Ctrl+C or until one of the two servers stops.
while true; do
  for pid in "${PIDS[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      say "A server stopped unexpectedly. Last log lines:"
      tail -n 20 "$LOGS/backend.log" "$LOGS/frontend.log" >&2 || true
      exit 1
    fi
  done
  sleep 2
done