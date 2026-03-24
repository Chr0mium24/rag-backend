#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMMAND="${1:-}"

usage() {
  cat <<'EOF'
Usage:
  ./run.sh start
  ./run.sh status
  ./run.sh stop
  ./run.sh restart
  ./run.sh wxocr-setup
  ./run.sh wxocr-test

Commands:
  start        Start qdrant and the local API/UI/MCP backend in background
  status       Show qdrant status, API health, and recent log lines
  stop         Stop the local API process and qdrant container
  restart      Restart the local stack
  wxocr-setup  Prepare local wxocr runtime and Python extension
  wxocr-test   Run a local OCR smoke test against the sample image
EOF
}

if [[ -z "$COMMAND" ]]; then
  usage
  exit 1
fi

cd "$ROOT_DIR"

case "$COMMAND" in
  start)
    exec bash scripts/start-local.sh
    ;;
  status)
    exec bash scripts/status-local.sh
    ;;
  stop)
    exec bash scripts/stop-local.sh
    ;;
  restart)
    bash scripts/stop-local.sh
    exec bash scripts/start-local.sh
    ;;
  wxocr-setup)
    exec bash scripts/setup-wxocr-linux.sh
    ;;
  wxocr-test)
    exec bash scripts/test-wxocr-linux.sh
    ;;
  -h|--help|help)
    usage
    ;;
  *)
    echo "Unknown command: $COMMAND" >&2
    echo >&2
    usage >&2
    exit 1
    ;;
esac
