#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CURL_BIN="${CURL_BIN:-curl}"
FORCE_CONFIRMATION="${FORCE_CONFIRMATION:-}"

load_env_value() {
  local key="$1"
  local file="$2"
  awk -F= -v k="$key" '$1 == k {print substr($0, index($0, "=") + 1); exit}' "$file"
}

if [[ -f "$ROOT_DIR/.env" ]]; then
  if [[ -z "${QDRANT_URL:-}" ]]; then
    QDRANT_URL="$(load_env_value "QDRANT_URL" "$ROOT_DIR/.env")"
  fi
  if [[ -z "${QDRANT_API_KEY:-}" ]]; then
    QDRANT_API_KEY="$(load_env_value "QDRANT_API_KEY" "$ROOT_DIR/.env")"
  fi
  if [[ -z "${QDRANT_COLLECTION:-}" ]]; then
    QDRANT_COLLECTION="$(load_env_value "QDRANT_COLLECTION" "$ROOT_DIR/.env")"
  fi
fi

QDRANT_URL="${QDRANT_URL:-http://127.0.0.1:6333}"
QDRANT_API_KEY="${QDRANT_API_KEY:-}"
QDRANT_COLLECTION="${QDRANT_COLLECTION:-}"

if [[ -z "$QDRANT_COLLECTION" ]]; then
  echo "QDRANT_COLLECTION is empty" >&2
  exit 1
fi

DELETE_URL="${QDRANT_URL%/}/collections/${QDRANT_COLLECTION}"

echo "This will permanently delete the Qdrant collection:"
echo "  URL: $QDRANT_URL"
echo "  Collection: $QDRANT_COLLECTION"
echo

if [[ -z "$FORCE_CONFIRMATION" ]]; then
  echo "Type the collection name to confirm:"
  read -r FORCE_CONFIRMATION
fi

if [[ "$FORCE_CONFIRMATION" != "$QDRANT_COLLECTION" ]]; then
  echo "Confirmation mismatch, aborting."
  exit 1
fi

echo "Deleting collection $QDRANT_COLLECTION"
if [[ -n "$QDRANT_API_KEY" ]]; then
  "$CURL_BIN" -fsS -X DELETE -H "api-key: ${QDRANT_API_KEY}" "$DELETE_URL"
else
  "$CURL_BIN" -fsS -X DELETE "$DELETE_URL"
fi
echo
echo "Done."
