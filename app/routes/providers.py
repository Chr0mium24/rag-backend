from __future__ import annotations

from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from adapters.bili import (
    get_author_videos_payload,
    get_favorite_folder_content_payload,
    get_favorite_folders_payload,
    get_video_payload,
)
from adapters.jina import get_jina_url_payload
from adapters.ocr import ocr_text_from_file, ocr_text_from_url
from adapters.wechat import get_wechat_article_payload
from adapters.xhs import (
    get_xhs_note_payload,
    get_xhs_user_collects_payload,
    get_xhs_user_likes_payload,
    get_xhs_user_notes_payload,
)
from app.api_models import (
    BiliAuthorVideosRequest,
    BiliFavoriteContentRequest,
    BiliFavoriteFoldersRequest,
    BiliVideoRequest,
    JinaUrlRequest,
    OCRUrlRequest,
    WechatArticleRequest,
    XHSNoteRequest,
    XHSUserRequest,
)
from app.http_errors import to_http_exception
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1",
    tags=["api"],
    dependencies=[Depends(require_service_auth)],
)


@router.post("/xhs/note")
def xhs_note_api(req: XHSNoteRequest) -> dict:
    return _execute(get_xhs_note_payload, req.note_url)


@router.post("/xhs/author/notes")
def xhs_author_notes_api(req: XHSUserRequest) -> dict:
    return _execute(get_xhs_user_notes_payload, req.user_url, limit=req.limit)


@router.post("/xhs/user/likes")
def xhs_user_likes_api(req: XHSUserRequest) -> dict:
    return _execute(get_xhs_user_likes_payload, req.user_url, limit=req.limit)


@router.post("/xhs/user/collects")
def xhs_user_collects_api(req: XHSUserRequest) -> dict:
    return _execute(get_xhs_user_collects_payload, req.user_url, limit=req.limit)


@router.post("/bili/video")
def bili_video_api(req: BiliVideoRequest) -> dict:
    return _execute(
        get_video_payload,
        req.video_url_or_bvid,
        page_index=req.page_index,
        prefer_lang=req.prefer_lang,
    )


@router.post("/bili/author/videos")
def bili_author_videos_api(req: BiliAuthorVideosRequest) -> dict:
    return _execute(
        get_author_videos_payload,
        mid_or_url=req.mid_or_url,
        page=req.page,
        page_size=req.page_size,
        keyword=req.keyword,
        order=req.order,
    )


@router.post("/bili/favorites/folders")
def bili_favorite_folders_api(req: BiliFavoriteFoldersRequest) -> dict:
    return _execute(get_favorite_folders_payload, req.mid_or_url)


@router.post("/bili/favorites/content")
def bili_favorite_content_api(req: BiliFavoriteContentRequest) -> dict:
    return _execute(
        get_favorite_folder_content_payload,
        media_id=req.media_id,
        page=req.page,
        page_size=req.page_size,
        keyword=req.keyword,
        order=req.order,
        tid=req.tid,
    )


@router.post("/wechat/article")
def wechat_article_api(req: WechatArticleRequest) -> dict:
    return _execute(get_wechat_article_payload, req.url, fmt=req.fmt)


@router.post("/jina/url")
def jina_url_api(req: JinaUrlRequest) -> dict:
    return _execute(get_jina_url_payload, req.url)


@router.post("/ocr/url")
def ocr_url_api(req: OCRUrlRequest) -> dict:
    text = _execute(ocr_text_from_url, req.url)
    return _ocr_payload(input_text=req.url, route="url", text=text)


@router.post("/ocr/file")
def ocr_file_api(file: UploadFile = File(...)) -> dict:
    payload = file.file.read()
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Uploaded file is empty.", "file_name": file.filename or "upload.bin"},
        )
    name = file.filename or "upload.bin"
    text = _execute(ocr_text_from_file, BytesIO(payload))
    return _ocr_payload(input_text=name, route="file", text=text, file_name=name)


def _execute(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        raise to_http_exception(exc) from exc


def _ocr_payload(*, input_text: str, route: str, text: str, file_name: str | None = None) -> dict:
    data = {"text": text}
    if file_name is not None:
        data["file_name"] = file_name
    return {
        "provider": "ocr",
        "input": input_text,
        "route": route,
        "warnings": [],
        "data": data,
    }
