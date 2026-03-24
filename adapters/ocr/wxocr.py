from __future__ import annotations

import atexit
import base64
import importlib.util
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
from typing import Any, BinaryIO
from urllib.parse import urlparse

from adapters.common import (
    AdapterInputError,
    AdapterRequestError,
    AdapterResponseError,
    get_env,
    request_with_retry,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WXOCR_MODULE_DIR_ENV = "WXOCR_MODULE_DIR"
WXOCR_WECHAT_DIR_ENV = "WXOCR_WECHAT_DIR"
WXOCR_OCR_EXE_ENV = "WXOCR_OCR_EXE"
DEFAULT_WXOCR_MODULE_DIR = REPO_ROOT / ".wxocr-build"
DEFAULT_WXOCR_WECHAT_DIR = REPO_ROOT / ".wxocr-runtime" / "opt" / "wechat"
SYSTEM_WXOCR_WECHAT_DIR = Path("/opt/wechat")
DATA_URI_PREFIX = "data:"
_BASE64_PATTERN = re.compile(r"^[A-Za-z0-9+/=_\-\s]+$")
_WCOCR_MODULE: Any | None = None
_WCOCR_INIT_KEY: tuple[str, str] | None = None
_WCOCR_LOCK = threading.Lock()


def _resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path.resolve()


def _candidate_wechat_dirs() -> list[Path]:
    candidates: list[Path] = []
    raw = (get_env(WXOCR_WECHAT_DIR_ENV, "") or "").strip()
    if raw:
        candidates.append(_resolve_path(raw))
    candidates.extend([DEFAULT_WXOCR_WECHAT_DIR, SYSTEM_WXOCR_WECHAT_DIR])
    return candidates


def _find_wechat_dir() -> Path:
    for candidate in _candidate_wechat_dirs():
        if candidate.is_dir() and (candidate / "wxocr").is_file():
            return candidate
    raise AdapterInputError(
        message="wxocr runtime directory not found.",
        provider="ocr",
        operation="config",
        details={
            "searched_dirs": [str(path) for path in _candidate_wechat_dirs()],
            "hint": "Run `make wxocr-setup` or set WXOCR_WECHAT_DIR.",
        },
    )


def _find_ocr_exe(wechat_dir: Path) -> Path:
    raw = (get_env(WXOCR_OCR_EXE_ENV, "") or "").strip()
    candidate = _resolve_path(raw) if raw else wechat_dir / "wxocr"
    if candidate.is_file():
        return candidate
    raise AdapterInputError(
        message="wxocr executable not found.",
        provider="ocr",
        operation="config",
        details={
            "ocr_exe": str(candidate),
            "wechat_dir": str(wechat_dir),
            "hint": "Run `make wxocr-setup` or set WXOCR_OCR_EXE.",
        },
    )


def _candidate_module_dirs() -> list[Path]:
    candidates: list[Path] = []
    raw = (get_env(WXOCR_MODULE_DIR_ENV, "") or "").strip()
    if raw:
        candidates.append(_resolve_path(raw))
    candidates.append(DEFAULT_WXOCR_MODULE_DIR)
    return candidates


def _load_wcocr_from_path(module_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("wcocr", module_path)
    if spec is None or spec.loader is None:
        raise AdapterRequestError(
            message="Failed to load wcocr module spec.",
            provider="ocr",
            operation="config",
            details={"module_path": str(module_path)},
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules["wcocr"] = module
    spec.loader.exec_module(module)
    return module


def _load_wcocr_module() -> Any:
    global _WCOCR_MODULE
    if _WCOCR_MODULE is not None:
        return _WCOCR_MODULE

    try:
        import wcocr as module  # type: ignore

        _WCOCR_MODULE = module
        return module
    except ImportError:
        pass

    for directory in _candidate_module_dirs():
        if not directory.exists():
            continue
        matches = sorted(directory.glob("wcocr*.so")) + sorted(directory.glob("wcocr*.pyd"))
        if matches:
            _WCOCR_MODULE = _load_wcocr_from_path(matches[0])
            return _WCOCR_MODULE

    raise AdapterInputError(
        message="wcocr Python module not found.",
        provider="ocr",
        operation="config",
        details={
            "searched_dirs": [str(path) for path in _candidate_module_dirs()],
            "hint": "Run `make wxocr-setup` or set WXOCR_MODULE_DIR.",
        },
    )


def _destroy_wcocr() -> None:
    global _WCOCR_INIT_KEY
    if _WCOCR_MODULE is None or _WCOCR_INIT_KEY is None:
        return
    destroy = getattr(_WCOCR_MODULE, "destroy", None)
    if callable(destroy):
        try:
            destroy()
        except Exception:
            pass
    _WCOCR_INIT_KEY = None


atexit.register(_destroy_wcocr)


def _ensure_wcocr_initialized() -> Any:
    global _WCOCR_INIT_KEY

    module = _load_wcocr_module()
    wechat_dir = _find_wechat_dir()
    ocr_exe = _find_ocr_exe(wechat_dir)
    init_key = (str(ocr_exe), str(wechat_dir))

    with _WCOCR_LOCK:
        if _WCOCR_INIT_KEY == init_key:
            return module
        try:
            ok = bool(module.init(str(ocr_exe), str(wechat_dir)))
        except Exception as exc:
            raise AdapterRequestError(
                message="Failed to initialize local wxocr runtime.",
                provider="ocr",
                operation="config",
                details={
                    "ocr_exe": str(ocr_exe),
                    "wechat_dir": str(wechat_dir),
                    "error": str(exc),
                },
            ) from exc
        if not ok:
            raise AdapterRequestError(
                message="wxocr init returned false.",
                provider="ocr",
                operation="config",
                details={"ocr_exe": str(ocr_exe), "wechat_dir": str(wechat_dir)},
            )
        _WCOCR_INIT_KEY = init_key
    return module


def _normalize_base64_image(image_base64: str) -> bytes:
    raw = image_base64.strip()
    if not raw:
        raise AdapterInputError(
            message="Input base64 string is empty.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )

    if raw.startswith(DATA_URI_PREFIX):
        _, _, raw = raw.partition(",")
        raw = raw.strip()
        if not raw:
            raise AdapterInputError(
                message="Data URI does not contain base64 payload.",
                provider="ocr",
                operation="ocr_text_from_base64",
            )

    raw = "".join(raw.split())
    raw = raw.replace("-", "+").replace("_", "/")
    if not _BASE64_PATTERN.match(raw):
        raise AdapterInputError(
            message="Input is not valid base64 content.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )

    padding = len(raw) % 4
    if padding:
        raw += "=" * (4 - padding)

    try:
        decoded = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise AdapterInputError(
            message="Input is not valid base64 content.",
            provider="ocr",
            operation="ocr_text_from_base64",
        ) from exc

    if not decoded:
        raise AdapterInputError(
            message="Decoded base64 image is empty.",
            provider="ocr",
            operation="ocr_text_from_base64",
        )
    return decoded


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _extract_text(data: dict[str, Any], *, operation: str) -> str:
    errcode = data.get("errcode", 0)
    if int(errcode or 0) != 0:
        raise AdapterResponseError(
            message="wxocr returned non-zero errcode",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )

    blocks = data.get("ocr_response", [])
    if not isinstance(blocks, list):
        raise AdapterResponseError(
            message="wxocr ocr_response is invalid",
            provider="ocr",
            operation=operation,
            details={"response": data},
        )

    texts = [str(item.get("text", "")).strip() for item in blocks if isinstance(item, dict) and item.get("text")]
    return "\n".join(text for text in texts if text)


def _ocr_image_path(image_path: Path, *, operation: str) -> str:
    module = _ensure_wcocr_initialized()
    with _WCOCR_LOCK:
        try:
            data = module.ocr(str(image_path))
        except Exception as exc:
            raise AdapterRequestError(
                message="Local wxocr OCR call failed.",
                provider="ocr",
                operation=operation,
                details={"path": str(image_path), "error": str(exc)},
            ) from exc

    if not isinstance(data, dict):
        raise AdapterResponseError(
            message="wxocr response is not an object",
            provider="ocr",
            operation=operation,
            details={"path": str(image_path), "response_type": type(data).__name__},
        )
    return _extract_text(data, operation=operation)


def _ocr_image_bytes(image_bytes: bytes, *, file_name: str, operation: str) -> str:
    if not image_bytes:
        raise AdapterInputError(
            message="Input image is empty.",
            provider="ocr",
            operation=operation,
        )

    suffix = Path(file_name).suffix or ".bin"
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="wxocr-", suffix=suffix, delete=False) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)
        return _ocr_image_path(temp_path, operation=operation)
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass


def _download_url_bytes(image_url: str, *, operation: str) -> bytes:
    response = request_with_retry(
        method="GET",
        url=image_url,
        provider="ocr",
        operation=operation,
        timeout=20,
        retries=2,
    )
    content = response.content
    if not content:
        raise AdapterResponseError(
            message="Downloaded image is empty.",
            provider="ocr",
            operation=operation,
            details={"url": image_url},
        )
    return content


def ocr_text_from_file(file_obj: BinaryIO) -> str:
    image_bytes = file_obj.read()
    return _ocr_image_bytes(image_bytes, file_name="upload.bin", operation="ocr_text_from_file")


def ocr_text_from_base64(image_base64: str) -> str:
    return _ocr_image_bytes(
        _normalize_base64_image(image_base64),
        file_name="upload-from-base64.bin",
        operation="ocr_text_from_base64",
    )


def ocr_text_from_url(image_url: str) -> str:
    cleaned_url = image_url.strip()
    if not cleaned_url or not _is_http_url(cleaned_url):
        raise AdapterInputError(
            message="Input URL is invalid. Expect http/https URL.",
            provider="ocr",
            operation="ocr_text_from_url",
            details={"url": image_url},
        )
    image_bytes = _download_url_bytes(cleaned_url, operation="ocr_text_from_url")
    suffix = Path(urlparse(cleaned_url).path).suffix or ".bin"
    return _ocr_image_bytes(image_bytes, file_name=f"downloaded{suffix}", operation="ocr_text_from_url")


def ocr_text_from_path(path: str) -> str:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise AdapterInputError(
            message="Input path does not exist or is not a file.",
            provider="ocr",
            operation="ocr_text_from_path",
            details={"path": path},
        )
    return _ocr_image_path(file_path, operation="ocr_text_from_path")
