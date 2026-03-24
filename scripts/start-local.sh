#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT_DIR/.run"
LOG_DIR="$ROOT_DIR/logs"
PID_FILE="${PID_FILE:-$RUN_DIR/rag-backend-api.pid}"
LOG_FILE="${LOG_FILE:-$LOG_DIR/rag-backend-api.log}"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${PORT}/healthz}"
API_CONTAINER_NAME="${API_CONTAINER_NAME:-rag-backend-api}"
PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"

mkdir -p "$RUN_DIR" "$LOG_DIR" "$ROOT_DIR/memory"

is_running() {
  local pid="$1"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

is_port_listening() {
  ss -ltn | awk '{print $4}' | grep -Eq "(^|:)$PORT$"
}

wait_for_health() {
  local max_attempts="${1:-30}"
  local attempt=1
  while (( attempt <= max_attempts )); do
    if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
    ((attempt++))
  done
  return 1
}

cd "$ROOT_DIR"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "Preparing project virtualenv"
  uv sync --frozen >/dev/null
fi

if [[ -f "$PID_FILE" ]]; then
  existing_pid="$(tr -d '[:space:]' < "$PID_FILE")"
  if is_running "$existing_pid"; then
    echo "API already running with PID $existing_pid"
    echo "Health: $HEALTH_URL"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

if [[ ! -f "$ROOT_DIR/.wxocr-build/wcocr.cpython-311-x86_64-linux-gnu.so" || ! -f "$ROOT_DIR/.wxocr-runtime/opt/wechat/wxocr" ]]; then
  echo "Preparing local wxocr runtime"
  bash "$ROOT_DIR/scripts/setup-wxocr-linux.sh"
fi

echo "Starting Qdrant"
docker compose up -d qdrant >/dev/null

echo "Stopping compose API container if it is using port ${PORT}"
docker stop "$API_CONTAINER_NAME" >/dev/null 2>&1 || true

for _ in $(seq 1 10); do
  if ! is_port_listening; then
    break
  fi
  sleep 1
done

if is_port_listening; then
  echo "Port ${PORT} is still in use after stopping ${API_CONTAINER_NAME}" >&2
  exit 1
fi

echo "Starting API in background"
setsid "$PYTHON_BIN" -m uvicorn app.server:app --host "$HOST" --port "$PORT" >"$LOG_FILE" 2>&1 < /dev/null &
api_pid="$!"
echo "$api_pid" > "$PID_FILE"

if ! is_running "$api_pid"; then
  echo "API process exited immediately. Recent log:"
  tail -n 50 "$LOG_FILE" || true
  exit 1
fi

if ! wait_for_health 30 || ! is_running "$api_pid"; then
  echo "API did not become healthy in time. Recent log:"
  tail -n 50 "$LOG_FILE" || true
  exit 1
fi

echo "Started successfully"
echo "PID: $api_pid"
echo "API: http://127.0.0.1:${PORT}"
echo "UI: http://127.0.0.1:${PORT}/ui"
echo "MCP: http://127.0.0.1:${PORT}/mcp/"
echo "Log: $LOG_FILE"
