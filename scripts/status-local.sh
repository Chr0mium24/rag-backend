#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT_DIR/.run"
LOG_DIR="$ROOT_DIR/logs"
PID_FILE="${PID_FILE:-$RUN_DIR/rag-backend-api.pid}"
LOG_FILE="${LOG_FILE:-$LOG_DIR/rag-backend-api.log}"
PORT="${PORT:-8000}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${PORT}/healthz}"

is_running() {
  local pid="$1"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

cd "$ROOT_DIR"

echo "Qdrant:"
docker compose ps qdrant || true
echo

echo "API:"
if [[ -f "$PID_FILE" ]]; then
  api_pid="$(tr -d '[:space:]' < "$PID_FILE")"
  if is_running "$api_pid"; then
    echo "running (PID $api_pid)"
  else
    echo "stale pid file (PID $api_pid)"
  fi
else
  echo "not running"
fi

echo
echo "Health:"
curl -fsS "$HEALTH_URL" || true
echo

if [[ -f "$LOG_FILE" ]]; then
  echo
  echo "Recent log:"
  tail -n 20 "$LOG_FILE" || true
fi
