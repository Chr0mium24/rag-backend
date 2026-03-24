#!/usr/bin/env bash
set -euo pipefail

CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
CONFIG_FILE="${CODEX_DIR}/config.toml"
QDRANT_URL="${QDRANT_URL:-http://localhost:6333}"
COLLECTION_NAME="${COLLECTION_NAME:-personal-agent-memory}"
EMBEDDING_MODEL="${EMBEDDING_MODEL:-sentence-transformers/all-MiniLM-L6-v2}"

mkdir -p "${CODEX_DIR}"
touch "${CONFIG_FILE}"

if grep -q '^\[mcp_servers\.qdrant\]' "${CONFIG_FILE}"; then
  echo "qdrant MCP server already exists in ${CONFIG_FILE}"
  exit 0
fi

cat >> "${CONFIG_FILE}" <<EOF

[mcp_servers.qdrant]
command = "uvx"
args = ["--from", "mcp-server-qdrant", "mcp-server-qdrant"]

[mcp_servers.qdrant.env]
QDRANT_URL = "${QDRANT_URL}"
COLLECTION_NAME = "${COLLECTION_NAME}"
EMBEDDING_MODEL = "${EMBEDDING_MODEL}"
EOF

echo "Added qdrant MCP server to ${CONFIG_FILE}"
