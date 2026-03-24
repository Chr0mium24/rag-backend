from __future__ import annotations

import io
import unittest
from unittest.mock import patch

from adapters.common.errors import AdapterInputError, AdapterResponseError
from adapters.ocr.wxocr import ocr_text_from_base64, ocr_text_from_file, ocr_text_from_url


class _FakeResponse:
    def __init__(self, *, status_code: int = 200, json_data=None, text: str = "", content: bytes = b"") -> None:
        self.status_code = status_code
        self._json_data = json_data
        self.text = text
        self.content = content

    def json(self):
        if isinstance(self._json_data, Exception):
            raise self._json_data
        return self._json_data


class WxOcrAdapterTests(unittest.TestCase):
    def test_ocr_text_from_file_returns_joined_text(self) -> None:
        with patch("adapters.ocr.wxocr.requests.post") as mock_post:
            mock_post.return_value = _FakeResponse(
                json_data={
                    "errcode": 0,
                    "ocr_response": [
                        {"text": "hello"},
                        {"text": "world"},
                    ],
                }
            )
            result = ocr_text_from_file(io.BytesIO(b"fake-image"))

        self.assertEqual(result, "hello\nworld")

    def test_ocr_text_from_url_downloads_before_post(self) -> None:
        with patch("adapters.ocr.wxocr.request_with_retry", return_value=_FakeResponse(content=b"img")) as mock_get:
            with patch("adapters.ocr.wxocr.requests.post") as mock_post:
                mock_post.return_value = _FakeResponse(
                    json_data={"errcode": 0, "ocr_response": [{"text": "downloaded"}]}
                )
                result = ocr_text_from_url("https://example.com/a.png")

        self.assertEqual(result, "downloaded")
        mock_get.assert_called_once()

    def test_ocr_text_from_base64_rejects_invalid_content(self) -> None:
        with self.assertRaises(AdapterInputError):
            ocr_text_from_base64("not-base64%%%")

    def test_ocr_text_from_file_rejects_nonzero_errcode(self) -> None:
        with patch("adapters.ocr.wxocr.requests.post") as mock_post:
            mock_post.return_value = _FakeResponse(
                json_data={"errcode": 1, "ocr_response": []}
            )
            with self.assertRaises(AdapterResponseError):
                ocr_text_from_file(io.BytesIO(b"fake-image"))


if __name__ == "__main__":
    unittest.main()
