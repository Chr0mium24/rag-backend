#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$ROOT_DIR/.wxocr-build${PYTHONPATH:+:$PYTHONPATH}"

cd "$ROOT_DIR"
uv run python - <<'PY'
from adapters.ocr.wxocr import ocr_text_from_path

print(ocr_text_from_path("vendors/wechat-ocr/java/test.png"))
PY
