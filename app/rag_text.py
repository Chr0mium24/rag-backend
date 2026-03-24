from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document as LlamaDocument
from llama_index.readers.file import CSVReader, DocxReader, FlatReader, HTMLTagReader, MarkdownReader, PDFReader
from docx import Document as DocxDocument
from pypdf import PdfReader

from adapters.ocr import ocr_text_from_file
from app.router import process_text

BVID_PATTERN = re.compile(r"^BV[a-zA-Z0-9]{10}$")
IMAGE_SUFFIXES = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
}
TEXT_SUFFIXES = {
    ".txt",
    ".md",
    ".markdown",
    ".csv",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".xml",
    ".html",
    ".htm",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".css",
    ".sql",
    ".log",
}
TEXT_ENCODINGS = ("utf-8", "utf-8-sig", "gb18030", "gbk")
SEARCHABLE_KEYS = {
    "title",
    "name",
    "nickname",
    "author",
    "author_name",
    "summary",
    "description",
    "desc",
    "content",
    "text",
    "body",
    "transcript",
    "subtitle",
    "subtitles",
    "image_ocr_text",
    "markdown",
    "html",
}


class TextExtractionError(ValueError):
    pass


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self._parts.append(text)

    def get_text(self) -> str:
        return "\n".join(self._parts)


@dataclass(slots=True)
class ExtractedDocument:
    content: str
    source_type: str
    title: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def normalize_text_input(text: str, *, title: str | None = None) -> ExtractedDocument:
    raw = text.strip()
    if not raw:
        raise TextExtractionError("text is empty")

    if _should_route_text(raw):
        result = process_text(raw)
        if not result["ok"]:
            message = result["error"]["message"]
            raise TextExtractionError(f"failed to process text input: {message}")

        content = _render_structured_payload(result["data"])
        detected_title = title or _guess_title(result["data"]) or raw
        return ExtractedDocument(
            content=content,
            source_type="text",
            title=detected_title,
            metadata={
                "source_ref": raw,
                "provider": result["provider"],
                "route": result["route"],
                "warnings": result.get("warnings", []),
                "ingest_mode": "auto_route",
                "source_summary": _build_source_summary(
                    provider=result["provider"],
                    source_ref=raw,
                    data=result["data"],
                ),
            },
        )

    return ExtractedDocument(
        content=_normalize_text(raw),
        source_type="text",
        title=title,
        metadata={"ingest_mode": "plain_text"},
    )


def extract_text_from_file(
    *,
    file_name: str,
    file_bytes: bytes,
    content_type: str | None = None,
    title: str | None = None,
) -> ExtractedDocument:
    if not file_bytes:
        raise TextExtractionError("uploaded file is empty")

    suffix = Path(file_name).suffix.lower()
    parser = "text"

    if _is_image_file(file_name=file_name, content_type=content_type):
        parser = "ocr"
        content = ocr_text_from_file(BytesIO(file_bytes))
    elif suffix == ".pdf":
        parser = "pdf"
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix,
            reader=PDFReader(),
            fallback=_extract_pdf_text,
        )
    elif suffix == ".docx":
        parser = "docx"
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix,
            reader=DocxReader(),
            fallback=_extract_docx_text,
        )
    elif suffix in {".json", ".jsonl"}:
        parser = "json"
        content = _extract_json_text(file_bytes, suffix=suffix)
    elif suffix == ".csv":
        parser = "csv"
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix,
            reader=CSVReader(),
            fallback=_extract_csv_text,
        )
    elif suffix in {".md", ".markdown"}:
        parser = "markdown"
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix,
            reader=MarkdownReader(),
            fallback=lambda raw: _decode_text_bytes(raw),
        )
    elif suffix in {".html", ".htm"} or (content_type or "").startswith("text/html"):
        parser = "html"
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix or ".html",
            reader=HTMLTagReader(tag="body"),
            fallback=_extract_html_text,
        )
    elif suffix in TEXT_SUFFIXES or (content_type or "").startswith("text/"):
        content = _extract_llama_reader_text(
            file_bytes=file_bytes,
            suffix=suffix or ".txt",
            reader=FlatReader(),
            fallback=_decode_text_bytes,
        )
    else:
        content = _decode_text_bytes(file_bytes)
        if not content.strip():
            raise TextExtractionError(
                f"unsupported file type for '{file_name}', supported: text, pdf, docx, image"
            )

    normalized = _normalize_text(content)
    if not normalized:
        raise TextExtractionError(f"no text extracted from '{file_name}'")

    return ExtractedDocument(
        content=normalized,
        source_type="file",
        title=title or file_name,
        metadata={
            "file_name": file_name,
            "content_type": content_type or "",
            "extension": suffix,
            "ingest_mode": parser,
        },
    )


def chunk_text(text: str, *, chunk_size: int, chunk_overlap: int) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    safe_chunk_size = max(1, chunk_size)
    if len(normalized) <= safe_chunk_size:
        return [normalized]

    splitter = SentenceSplitter(
        chunk_size=safe_chunk_size,
        chunk_overlap=max(0, min(chunk_overlap, safe_chunk_size - 1)),
        tokenizer=list,
        chunking_tokenizer_fn=list,
        include_metadata=False,
        include_prev_next_rel=False,
    )
    return [_normalize_text(chunk) for chunk in splitter.split_text(normalized) if chunk.strip()]


def _should_route_text(value: str) -> bool:
    return value.startswith(("http://", "https://")) or bool(BVID_PATTERN.fullmatch(value))


def _is_image_file(*, file_name: str, content_type: str | None) -> bool:
    if (content_type or "").startswith("image/"):
        return True
    return Path(file_name).suffix.lower() in IMAGE_SUFFIXES


def _extract_pdf_text(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _extract_docx_text(file_bytes: bytes) -> str:
    doc = DocxDocument(BytesIO(file_bytes))
    parts = [paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip()]
    return "\n\n".join(parts)


def _extract_llama_reader_text(
    *,
    file_bytes: bytes,
    suffix: str,
    reader: Any,
    fallback: Any,
) -> str:
    temp_path: Path | None = None
    try:
        with NamedTemporaryFile(suffix=suffix or ".tmp", delete=False) as temp_file:
            temp_file.write(file_bytes)
            temp_path = Path(temp_file.name)

        documents = reader.load_data(temp_path)
        content = _join_llama_documents(documents)
        if content.strip():
            return content
    except Exception:
        pass
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    return fallback(file_bytes)


def _join_llama_documents(documents: list[LlamaDocument]) -> str:
    parts: list[str] = []
    for document in documents:
        text = getattr(document, "text", "") or document.get_content()
        text = text.strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _extract_json_text(file_bytes: bytes, *, suffix: str) -> str:
    raw = _decode_text_bytes(file_bytes)
    if suffix == ".jsonl":
        items = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                items.append(line)
        return json.dumps(items, ensure_ascii=False, indent=2)

    parsed = json.loads(raw)
    return json.dumps(parsed, ensure_ascii=False, indent=2)


def _extract_csv_text(file_bytes: bytes) -> str:
    raw = _decode_text_bytes(file_bytes)
    reader = csv.reader(StringIO(raw))
    rows = []
    for row in reader:
        cleaned = [cell.strip() for cell in row if cell.strip()]
        if cleaned:
            rows.append(" | ".join(cleaned))
    return "\n".join(rows)


def _extract_html_text(file_bytes: bytes) -> str:
    raw = _decode_text_bytes(file_bytes)
    parser = _HTMLTextExtractor()
    parser.feed(raw)
    return unescape(parser.get_text())


def _decode_text_bytes(file_bytes: bytes) -> str:
    for encoding in TEXT_ENCODINGS:
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return file_bytes.decode("utf-8", errors="ignore")


def _normalize_text(text: str) -> str:
    value = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    value = re.sub(r"[ \t]+", " ", value)
    lines = [line.strip() for line in value.split("\n")]
    compact: list[str] = []
    last_blank = False
    for line in lines:
        is_blank = not line
        if is_blank and last_blank:
            continue
        compact.append(line)
        last_blank = is_blank
    return "\n".join(compact).strip()


def _guess_title(data: dict[str, Any]) -> str | None:
    for key in ("title", "name", "desc", "description"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _render_structured_payload(data: dict[str, Any]) -> str:
    title = _guess_title(data)
    parts: list[str] = []
    if title:
        parts.append(title)

    extracted = _collect_searchable_strings(data)
    for item in extracted:
        if item != title:
            parts.append(item)

    if not parts:
        parts.append(json.dumps(data, ensure_ascii=False, indent=2))

    return _normalize_text("\n\n".join(parts))


def _build_source_summary(*, provider: str, source_ref: str, data: dict[str, Any]) -> dict[str, Any]:
    if provider == "bili":
        subtitle = data.get("subtitle") if isinstance(data.get("subtitle"), dict) else {}
        return _strip_none(
            {
                "provider": "bili",
                "source_ref": source_ref,
                "title": data.get("title"),
                "video_page_url": data.get("video_page_url"),
                "bvid": data.get("bvid"),
                "aid": data.get("aid"),
                "cid": data.get("cid"),
                "page_index": data.get("page_index"),
                "page_part": data.get("page_part"),
                "description": data.get("description"),
                "duration_seconds": data.get("duration_seconds"),
                "pubdate": data.get("pubdate"),
                "up_mid": data.get("up_mid"),
                "up_name": data.get("up_name"),
                "up_homepage": data.get("up_homepage"),
                "subtitle_language": subtitle.get("language"),
                "subtitle_language_doc": subtitle.get("language_doc"),
                "subtitle_text": subtitle.get("text"),
            }
        )

    if provider == "xhs":
        return _strip_none(
            {
                "provider": "xhs",
                "source_ref": source_ref,
                "note_id": data.get("note_id"),
                "note_url": data.get("note_url") or source_ref,
                "title": data.get("title"),
                "description": data.get("desc") or data.get("description"),
                "note_type": data.get("type"),
                "user_id": data.get("user_id"),
                "nickname": data.get("nickname"),
                "liked_count": data.get("liked_count"),
                "collected_count": data.get("collected_count"),
                "comment_count": data.get("comment_count"),
                "share_count": data.get("share_count"),
                "image_urls": data.get("image_urls"),
                "video_url": data.get("video_url"),
                "image_ocr_text": data.get("image_ocr_text"),
            }
        )

    if provider == "wechat":
        return _strip_none(
            {
                "provider": "wechat",
                "source_ref": source_ref,
                "url": data.get("url") or source_ref,
                "title": data.get("title"),
                "author": data.get("author"),
                "content": data.get("content") or data.get("text") or data.get("markdown"),
            }
        )

    if provider == "jina":
        return _strip_none(
            {
                "provider": "jina",
                "source_ref": source_ref,
                "url": data.get("url") or source_ref,
                "content": data.get("text") or data.get("content"),
            }
        )

    if provider == "ocr":
        return _strip_none(
            {
                "provider": "ocr",
                "source_ref": source_ref,
                "text": data.get("text"),
            }
        )

    return _strip_none(
        {
            "provider": provider,
            "source_ref": source_ref,
            "title": _guess_title(data),
        }
    )


def _collect_searchable_strings(value: Any, *, key_path: tuple[str, ...] = ()) -> list[str]:
    parts: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            parts.extend(_collect_searchable_strings(child, key_path=key_path + (str(key).lower(),)))
        return parts

    if isinstance(value, list):
        for child in value:
            parts.extend(_collect_searchable_strings(child, key_path=key_path))
        return parts

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return parts
        if key_path and any(key in SEARCHABLE_KEYS for key in key_path):
            parts.append(text)
        return parts

    return parts


def _strip_none(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if item is not None and item != "" and item != []
    }
