from __future__ import annotations

import io
from pathlib import Path
import unittest
from unittest.mock import patch

from adapters.common.errors import AdapterInputError, AdapterRequestError, AdapterResponseError
from adapters.ocr.wxocr import ocr_text_from_base64, ocr_text_from_file, ocr_text_from_url


class _FakeDownloadResponse:
    def __init__(self, *, content: bytes = b"") -> None:
        self.content = content


class _FakeWcocrModule:
    def __init__(self, *, result=None, init_ok: bool = True, error: Exception | None = None) -> None:
        self._result = result or {"errcode": 0, "ocr_response": [{"text": "hello"}, {"text": "world"}]}
        self._init_ok = init_ok
        self._error = error
        self.init_calls: list[tuple[str, str]] = []
        self.ocr_calls: list[str] = []

    def init(self, exe: str, wechat_dir: str) -> bool:
        self.init_calls.append((exe, wechat_dir))
        return self._init_ok

    def ocr(self, image_path: str):
        self.ocr_calls.append(image_path)
        if self._error is not None:
            raise self._error
        return self._result


class WxOcrAdapterTests(unittest.TestCase):
    def test_ocr_text_from_file_returns_joined_text(self) -> None:
        fake_module = _FakeWcocrModule()
        with patch("adapters.ocr.wxocr._ensure_wcocr_initialized", return_value=fake_module):
            result = ocr_text_from_file(io.BytesIO(b"fake-image"))

        self.assertEqual(result, "hello\nworld")
        self.assertEqual(len(fake_module.ocr_calls), 1)
        self.assertFalse(Path(fake_module.ocr_calls[0]).exists())

    def test_ocr_text_from_url_downloads_before_ocr(self) -> None:
        fake_module = _FakeWcocrModule(result={"errcode": 0, "ocr_response": [{"text": "downloaded"}]})
        with patch("adapters.ocr.wxocr.request_with_retry", return_value=_FakeDownloadResponse(content=b"img")) as mock_get:
            with patch("adapters.ocr.wxocr._ensure_wcocr_initialized", return_value=fake_module):
                result = ocr_text_from_url("https://example.com/a.png")

        self.assertEqual(result, "downloaded")
        mock_get.assert_called_once()

    def test_ocr_text_from_base64_rejects_invalid_content(self) -> None:
        with self.assertRaises(AdapterInputError):
            ocr_text_from_base64("not-base64%%%")

    def test_ocr_text_from_file_rejects_nonzero_errcode(self) -> None:
        fake_module = _FakeWcocrModule(result={"errcode": 1, "ocr_response": []})
        with patch("adapters.ocr.wxocr._ensure_wcocr_initialized", return_value=fake_module):
            with self.assertRaises(AdapterResponseError):
                ocr_text_from_file(io.BytesIO(b"fake-image"))

    def test_init_failure_raises_request_error(self) -> None:
        fake_module = _FakeWcocrModule(init_ok=False)
        with patch("adapters.ocr.wxocr._load_wcocr_module", return_value=fake_module):
            with patch("adapters.ocr.wxocr._find_wechat_dir", return_value=Path("/tmp/wechat")):
                with patch("adapters.ocr.wxocr._find_ocr_exe", return_value=Path("/tmp/wechat/wxocr")):
                    with self.assertRaises(AdapterRequestError):
                        from adapters.ocr.wxocr import _ensure_wcocr_initialized

                        _ensure_wcocr_initialized()


if __name__ == "__main__":
    unittest.main()
