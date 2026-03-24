#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_PATH="${1:-$ROOT_DIR/vendors/wechat-ocr/WeChatLinux_x86_64.deb}"
RUNTIME_ROOT="$ROOT_DIR/.wxocr-runtime"
BUILD_DIR="$ROOT_DIR/.wxocr-build"
BUILD_VENV="$ROOT_DIR/.wxocr-build-venv"
PYTHON_BIN="${PYTHON_BIN:-$(command -v python3.11 || command -v python3)}"

if [[ -z "${PYTHON_BIN}" ]]; then
  echo "python3.11 or python3 is required" >&2
  exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required to bootstrap cmake/ninja for wxocr build" >&2
  exit 1
fi

if ! command -v gcc >/dev/null 2>&1 || ! command -v g++ >/dev/null 2>&1; then
  echo "gcc and g++ are required to build wcocr" >&2
  exit 1
fi

if [[ -f "$SOURCE_PATH" ]]; then
  echo "Extracting WeChat Linux runtime from $SOURCE_PATH"
  mkdir -p "$RUNTIME_ROOT"
  dpkg-deb -x "$SOURCE_PATH" "$RUNTIME_ROOT"
elif [[ -d "$SOURCE_PATH" && -f "$SOURCE_PATH/wxocr" ]]; then
  echo "Copying WeChat Linux runtime from $SOURCE_PATH"
  mkdir -p "$RUNTIME_ROOT/opt/wechat"
  cp -a "$SOURCE_PATH"/. "$RUNTIME_ROOT/opt/wechat/"
elif [[ -f "$RUNTIME_ROOT/opt/wechat/wxocr" ]]; then
  echo "Using existing runtime at $RUNTIME_ROOT/opt/wechat"
else
  echo "wxocr source not found: $SOURCE_PATH" >&2
  echo "Pass a .deb path or an extracted wechat runtime directory containing wxocr." >&2
  exit 1
fi

echo "Preparing build venv at $BUILD_VENV"
uv venv "$BUILD_VENV" --python "$PYTHON_BIN" >/dev/null
uv pip install --python "$BUILD_VENV/bin/python" cmake ninja >/dev/null

echo "Building wcocr Python extension into $BUILD_DIR"
"$BUILD_VENV/bin/cmake" \
  -S "$ROOT_DIR/vendors/wechat-ocr" \
  -B "$BUILD_DIR" \
  -G Ninja \
  -DCMAKE_MAKE_PROGRAM="$BUILD_VENV/bin/ninja" \
  -DCMAKE_C_COMPILER="${CC:-$(command -v gcc)}" \
  -DCMAKE_CXX_COMPILER="${CXX:-$(command -v g++)}" \
  -DPython_EXECUTABLE="$PYTHON_BIN" \
  >/dev/null

"$BUILD_VENV/bin/cmake" --build "$BUILD_DIR" --target pywcocr -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)" >/dev/null

echo
echo "wxocr local runtime is ready."
echo "Detected runtime: $RUNTIME_ROOT/opt/wechat"
echo "Built module dir: $BUILD_DIR"
echo
echo "Optional env overrides:"
echo "  export WXOCR_WECHAT_DIR=\"$RUNTIME_ROOT/opt/wechat\""
echo "  export WXOCR_OCR_EXE=\"$RUNTIME_ROOT/opt/wechat/wxocr\""
echo "  export WXOCR_MODULE_DIR=\"$BUILD_DIR\""
