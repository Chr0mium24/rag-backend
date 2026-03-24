from __future__ import annotations

from adapters.bili.auth import validate_bili_cookie
from adapters.bili.common import (
    BiliAuthorVideoItem,
    BiliAuthorVideosData,
    BiliAuthorVideosPayload,
    BiliCookieValidationResult,
    BiliDirectLinks,
    BiliFavoriteContentData,
    BiliFavoriteContentPayload,
    BiliFavoriteFolderItem,
    BiliFavoriteFoldersData,
    BiliFavoriteFoldersPayload,
    BiliFavoriteVideoItem,
    BiliStreamItem,
    BiliSubtitleResult,
    BiliVideoPayload,
    BiliVideoPayloadData,
    SubtitleSegment,
)
from adapters.bili.favorites import (
    get_author_videos,
    get_author_videos_payload,
    get_favorite_folder_content,
    get_favorite_folder_content_payload,
    get_favorite_folders,
    get_favorite_folders_payload,
)
from adapters.bili.video import get_video_payload, get_video_subtitle, get_video_subtitle_text

__all__ = [
    "BiliAuthorVideoItem",
    "BiliAuthorVideosData",
    "BiliAuthorVideosPayload",
    "BiliCookieValidationResult",
    "BiliDirectLinks",
    "BiliFavoriteContentData",
    "BiliFavoriteContentPayload",
    "BiliFavoriteFolderItem",
    "BiliFavoriteFoldersData",
    "BiliFavoriteFoldersPayload",
    "BiliFavoriteVideoItem",
    "BiliStreamItem",
    "BiliSubtitleResult",
    "BiliVideoPayload",
    "BiliVideoPayloadData",
    "SubtitleSegment",
    "get_author_videos",
    "get_author_videos_payload",
    "get_favorite_folder_content",
    "get_favorite_folder_content_payload",
    "get_favorite_folders",
    "get_favorite_folders_payload",
    "get_video_payload",
    "get_video_subtitle",
    "get_video_subtitle_text",
    "validate_bili_cookie",
]
