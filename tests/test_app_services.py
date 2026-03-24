from __future__ import annotations

import unittest
from unittest.mock import patch

from adapters.common.errors import AdapterInputError
from app.cookie_service import CookieLoginError, CookieService
from app.json_utils import parse_json_object
from app.provider_service import ProviderService
from app.rag_app_service import RAGApplicationService


class ParseJsonObjectTests(unittest.TestCase):
    def test_returns_empty_dict_for_blank_input(self) -> None:
        self.assertEqual(parse_json_object(None, field_name="metadata_json"), {})

    def test_rejects_non_object_json(self) -> None:
        with self.assertRaisesRegex(ValueError, "metadata_json must decode to an object."):
            parse_json_object('["x"]', field_name="metadata_json")


class CookieServiceTests(unittest.TestCase):
    def test_cookie_status_masks_value(self) -> None:
        service = CookieService()
        with patch("app.cookie_service.get_env", return_value="abcdef1234567890"):
            result = service.cookie_status("bili")

        self.assertTrue(result["configured"])
        self.assertEqual(result["preview"], "abcdef...7890")

    def test_login_raises_with_validation_payload(self) -> None:
        service = CookieService()
        with patch.dict(
            "app.cookie_service.COOKIE_VALIDATORS",
            {"bili": lambda cookie=None: {"valid": False, "detail": "bad cookie"}, "xhs": lambda cookie=None: {"valid": True}},
            clear=True,
        ):
            with self.assertRaises(CookieLoginError) as ctx:
                service.login(provider="bili", cookie="bad-cookie")

        self.assertEqual(ctx.exception.validation["detail"], "bad cookie")


class RAGApplicationServiceTests(unittest.TestCase):
    def test_ingest_input_requires_exactly_one_source(self) -> None:
        service = RAGApplicationService(rag_service=object())
        with self.assertRaisesRegex(ValueError, "Provide exactly one of `text` or `file`."):
            service.ingest_input()

    def test_ingest_input_routes_text_to_rag_service(self) -> None:
        class FakeRAGService:
            def ingest(self, **kwargs):
                return kwargs

        service = RAGApplicationService(rag_service=FakeRAGService())
        fake_document = object()

        with patch("app.rag_app_service.normalize_text_input", return_value=fake_document):
            result = service.ingest_input(text="hello", title="t", source_id="s1", metadata={"a": 1})

        self.assertIs(result["document"], fake_document)
        self.assertEqual(result["source_id"], "s1")
        self.assertEqual(result["metadata"], {"a": 1})

    def test_update_source_requires_patch_payload(self) -> None:
        service = RAGApplicationService(rag_service=object())
        with self.assertRaisesRegex(ValueError, "Provide at least one of `title` or `metadata`."):
            service.update_source(source_id="s1")


class ProviderServiceTests(unittest.TestCase):
    def test_ocr_file_rejects_empty_payload(self) -> None:
        service = ProviderService()
        with self.assertRaises(AdapterInputError):
            service.ocr_file(file_name="empty.txt", file_bytes=b"")

    def test_ocr_url_returns_standard_payload(self) -> None:
        service = ProviderService()
        with patch("app.provider_service.ocr_text_from_url", return_value="hello"):
            result = service.ocr_url(url="https://example.com/a.png")

        self.assertEqual(result["provider"], "ocr")
        self.assertEqual(result["route"], "url")
        self.assertEqual(result["data"]["text"], "hello")


if __name__ == "__main__":
    unittest.main()
