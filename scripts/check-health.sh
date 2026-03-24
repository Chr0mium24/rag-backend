#!/usr/bin/env bash
set -euo pipefail

if [[ -f ".env" ]]; then
  if [[ -z "${QDRANT_URL:-}" ]]; then
    QDRANT_URL="$(awk -F= '/^QDRANT_URL=/{print substr($0, index($0, "=") + 1); exit}' .env)"
  fi
  if [[ -z "${QDRANT_API_KEY:-}" ]]; then
    QDRANT_API_KEY="$(awk -F= '/^QDRANT_API_KEY=/{print substr($0, index($0, "=") + 1); exit}' .env)"
  fi
fi

QDRANT_URL="${QDRANT_URL:-http://127.0.0.1:6333}"
HEALTH_URL="${QDRANT_URL%/}/healthz"
QDRANT_API_KEY="${QDRANT_API_KEY:-}"

echo "Checking Qdrant health: ${HEALTH_URL}"
if [[ -n "${QDRANT_API_KEY}" ]]; then
  curl -fsS -H "api-key: ${QDRANT_API_KEY}" "${HEALTH_URL}"
else
  curl -fsS "${HEALTH_URL}"
fi
echo
