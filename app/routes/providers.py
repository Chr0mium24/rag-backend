from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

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
from app.provider_service import get_provider_service
from app.service_auth import require_service_auth

router = APIRouter(
    prefix="/v1",
    tags=["api"],
    dependencies=[Depends(require_service_auth)],
)


@router.post("/xhs/note")
def xhs_note_api(req: XHSNoteRequest) -> dict:
    return _provider_call(get_provider_service().xhs_note, note_url=req.note_url)


@router.post("/xhs/author/notes")
def xhs_author_notes_api(req: XHSUserRequest) -> dict:
    return _provider_call(get_provider_service().xhs_author_notes, user_url=req.user_url, limit=req.limit)


@router.post("/xhs/user/likes")
def xhs_user_likes_api(req: XHSUserRequest) -> dict:
    return _provider_call(get_provider_service().xhs_user_likes, user_url=req.user_url, limit=req.limit)


@router.post("/xhs/user/collects")
def xhs_user_collects_api(req: XHSUserRequest) -> dict:
    return _provider_call(get_provider_service().xhs_user_collects, user_url=req.user_url, limit=req.limit)


@router.post("/bili/video")
def bili_video_api(req: BiliVideoRequest) -> dict:
    return _provider_call(
        get_provider_service().bili_video,
        video_url_or_bvid=req.video_url_or_bvid,
        page_index=req.page_index,
        prefer_lang=req.prefer_lang,
    )


@router.post("/bili/author/videos")
def bili_author_videos_api(req: BiliAuthorVideosRequest) -> dict:
    return _provider_call(
        get_provider_service().bili_author_videos,
        mid_or_url=req.mid_or_url,
        page=req.page,
        page_size=req.page_size,
        keyword=req.keyword,
        order=req.order,
    )


@router.post("/bili/favorites/folders")
def bili_favorite_folders_api(req: BiliFavoriteFoldersRequest) -> dict:
    return _provider_call(get_provider_service().bili_favorite_folders, mid_or_url=req.mid_or_url)


@router.post("/bili/favorites/content")
def bili_favorite_content_api(req: BiliFavoriteContentRequest) -> dict:
    return _provider_call(
        get_provider_service().bili_favorite_content,
        media_id=req.media_id,
        page=req.page,
        page_size=req.page_size,
        keyword=req.keyword,
        order=req.order,
        tid=req.tid,
    )


@router.post("/wechat/article")
def wechat_article_api(req: WechatArticleRequest) -> dict:
    return _provider_call(get_provider_service().wechat_article, url=req.url, fmt=req.fmt)


@router.post("/jina/url")
def jina_url_api(req: JinaUrlRequest) -> dict:
    return _provider_call(get_provider_service().jina_url, url=req.url)


@router.post("/ocr/url")
def ocr_url_api(req: OCRUrlRequest) -> dict:
    return _provider_call(get_provider_service().ocr_url, url=req.url)


@router.post("/ocr/file")
def ocr_file_api(file: UploadFile = File(...)) -> dict:
    payload = file.file.read()
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Uploaded file is empty.", "file_name": file.filename or "upload.bin"},
        )
    return _provider_call(get_provider_service().ocr_file, file_name=file.filename or "upload.bin", file_bytes=payload)


def _provider_call(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        raise to_http_exception(exc) from exc
