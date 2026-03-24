#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT_DIR/.run"
PID_FILE="${PID_FILE:-$RUN_DIR/rag-backend-api.pid}"
API_CONTAINER_NAME="${API_CONTAINER_NAME:-rag-backend-api}"
QDRANT_CONTAINER_NAME="${QDRANT_CONTAINER_NAME:-rag-backend-qdrant}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"

is_running() {
  local pid="$1"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

stop_pid() {
  local pid="$1"
  if ! is_running "$pid"; then
    return 0
  fi

  kill "$pid" 2>/dev/null || true
  for _ in $(seq 1 10); do
    if ! is_running "$pid"; then
      return 0
    fi
    sleep 1
  done
  kill -9 "$pid" 2>/dev/null || true
}

cd "$ROOT_DIR"

if [[ -f "$PID_FILE" ]]; then
  api_pid="$(tr -d '[:space:]' < "$PID_FILE")"
  stop_pid "$api_pid"
  rm -f "$PID_FILE"
  echo "Stopped API PID ${api_pid}"
else
  echo "API pid file not found"
fi

pkill -f "app.server:app --host ${HOST} --port ${PORT}" >/dev/null 2>&1 || true

docker stop "$API_CONTAINER_NAME" "$QDRANT_CONTAINER_NAME" >/dev/null 2>&1 || true
echo "Stopped containers: $API_CONTAINER_NAME $QDRANT_CONTAINER_NAME"
