"""Core Meta Graph API v22+ client for zero-middleware local MP4 Reels publishing."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import requests

GRAPH_API_VERSION = "v22.0"


class MetaGraphError(RuntimeError):
    """Structured error raised when Meta Graph API rejects a request."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: int | None = None,
        context: str = "",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.context = context


def _graph_base(graph_version: str = GRAPH_API_VERSION) -> str:
    return f"https://graph.facebook.com/{graph_version}"


def _parse_graph_json(resp: Any, context: str) -> dict[str, Any]:
    """Decode a Graph API response or raise MetaGraphError on HTTP/Graph failure."""
    try:
        data = resp.json()
    except Exception:
        data = {"raw": getattr(resp, "text", "")}

    status = int(getattr(resp, "status_code", 0) or 0)
    err = data.get("error") if isinstance(data, dict) else None
    if status >= 400 or err:
        code = err.get("code") if isinstance(err, dict) else None
        msg = err.get("message") if isinstance(err, dict) else str(data)
        raise MetaGraphError(
            f"Meta API error during {context} (http={status}, code={code}): {msg}",
            status_code=status or None,
            error_code=int(code) if isinstance(code, int) else None,
            context=context,
        )
    if not isinstance(data, dict):
        raise MetaGraphError(f"Unexpected non-object Meta response during {context}: {data}", context=context)
    return data


def _validate_video_file(video_path: str | Path) -> tuple[Path, int]:
    """Verify the local video file exists and is non-empty."""
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")
    size = path.stat().st_size
    if size <= 0:
        raise ValueError(f"Video file is empty: {path}")
    return path, size


def _format_caption(text: str, max_len: int = 2200) -> str:
    clean = (text or "").strip()
    return clean[:max_len] if len(clean) > max_len else clean


def _upload_rupload_binary(
    http: Any,
    upload_url: str,
    access_token: str,
    video_bytes: bytes,
    context: str,
) -> dict[str, Any]:
    """Send raw MP4 bytes directly to Meta's resumable upload endpoint."""
    resp = http.post(
        upload_url,
        headers={
            "Authorization": f"OAuth {access_token}",
            "offset": "0",
            "file_size": str(len(video_bytes)),
            "Content-Type": "application/octet-stream",
        },
        data=video_bytes,
        timeout=300,
    )
    return _parse_graph_json(resp, context)


def exchange_long_lived_token(
    short_token: str,
    app_id: str,
    app_secret: str,
    *,
    graph_version: str = GRAPH_API_VERSION,
    session: Any = None,
) -> dict[str, Any]:
    """Exchange a short-lived Meta user token for a 60-day long-lived token."""
    token = (short_token or "").strip()
    if not token:
        raise ValueError("short_token cannot be empty.")
    if not (app_id or "").strip() or not (app_secret or "").strip():
        raise ValueError("app_id and app_secret are required for token exchange.")

    http = session or requests.Session()
    resp = http.get(
        f"{_graph_base(graph_version)}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id.strip(),
            "client_secret": app_secret.strip(),
            "fb_exchange_token": token,
        },
        timeout=30,
    )
    data = _parse_graph_json(resp, "exchange_long_lived_token")
    if not data.get("access_token"):
        raise MetaGraphError(f"Token exchange response missing access_token: {data}", context="exchange_long_lived_token")
    return data


def discover_accounts(
    user_token: str,
    *,
    graph_version: str = GRAPH_API_VERSION,
    session: Any = None,
) -> list[dict[str, Any]]:
    """List managed Facebook Pages (with page tokens) and linked Instagram Business/Creator accounts."""
    token = (user_token or "").strip()
    if not token:
        raise ValueError("user_token cannot be empty.")

    http = session or requests.Session()
    resp = http.get(
        f"{_graph_base(graph_version)}/me/accounts",
        params={
            "fields": "id,name,access_token,instagram_business_account{id,username}",
            "limit": "50",
            "access_token": token,
        },
        timeout=30,
    )
    payload = _parse_graph_json(resp, "discover_accounts")
    accounts: list[dict[str, Any]] = []
    for page in payload.get("data") or []:
        ig = page.get("instagram_business_account") or {}
        accounts.append(
            {
                "page_id": page.get("id"),
                "page_name": page.get("name"),
                "page_access_token": page.get("access_token"),
                "ig_user_id": ig.get("id"),
                "ig_username": ig.get("username"),
            }
        )
    return accounts


def publish_instagram_reel(
    ig_user_id: str,
    access_token: str,
    video_path: str | Path,
    caption: str = "",
    *,
    share_to_feed: bool = True,
    thumb_offset: int = 2000,
    trial_reel: bool = False,
    poll_interval_s: float = 5.0,
    max_poll_attempts: int = 36,
    dry_run: bool = False,
    graph_version: str = GRAPH_API_VERSION,
    session: Any = None,
) -> dict[str, Any]:
    """Upload and publish a local MP4 as an Instagram Reel (or Trial Reel) via rupload."""
    path, file_size = _validate_video_file(video_path)
    clean_caption = _format_caption(caption)

    if dry_run:
        return {
            "platform": "instagram",
            "status": "dry_run",
            "ig_user_id": str(ig_user_id),
            "trial_reel": bool(trial_reel),
            "thumb_offset": int(thumb_offset),
            "caption_len": len(clean_caption),
            "video_path": str(path),
            "size_bytes": file_size,
        }

    uid = (ig_user_id or "").strip()
    token = (access_token or "").strip()
    if not uid or not token:
        raise ValueError("ig_user_id and access_token are required.")

    http = session or requests.Session()
    base = _graph_base(graph_version)

    container_data: dict[str, str] = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": clean_caption,
        "share_to_feed": "true" if share_to_feed else "false",
        "access_token": token,
    }
    if thumb_offset >= 0:
        container_data["thumb_offset"] = str(int(thumb_offset))
    if trial_reel:
        container_data["trial_params"] = json.dumps({"graduation_strategy": "MANUAL"})

    create_resp = http.post(f"{base}/{uid}/media", data=container_data, timeout=30)
    create_json = _parse_graph_json(create_resp, "create_reels_container")
    container_id = str(create_json.get("id") or "").strip()
    if not container_id:
        raise MetaGraphError(f"Container creation returned no id: {create_json}", context="create_reels_container")

    upload_uri = str(create_json.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{graph_version}/{container_id}")
    _upload_rupload_binary(http, upload_uri, token, path.read_bytes(), "rupload_ig_binary")

    last_status = ""
    for attempt in range(max_poll_attempts):
        st_resp = http.get(
            f"{base}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=30,
        )
        st_json = _parse_graph_json(st_resp, "poll_container_status")
        last_status = str(st_json.get("status_code") or "").upper()
        if last_status == "FINISHED":
            break
        if last_status in {"ERROR", "EXPIRED"}:
            raise MetaGraphError(f"Container {container_id} failed: {st_json}", context="poll_container_status")
        if attempt + 1 < max_poll_attempts and poll_interval_s > 0:
            time.sleep(poll_interval_s)
    else:
        raise TimeoutError(f"Container {container_id} did not finish after {max_poll_attempts} checks (last={last_status}).")

    pub_resp = http.post(
        f"{base}/{uid}/media_publish",
        data={"creation_id": container_id, "access_token": token},
        timeout=30,
    )
    pub_json = _parse_graph_json(pub_resp, "media_publish")
    media_id = str(pub_json.get("id") or "").strip()
    if not media_id:
        raise MetaGraphError(f"media_publish returned no id: {pub_json}", context="media_publish")

    permalink = f"https://www.instagram.com/reel/{media_id}/"
    try:
        link_resp = http.get(
            f"{base}/{media_id}",
            params={"fields": "permalink", "access_token": token},
            timeout=20,
        )
        link_json = _parse_graph_json(link_resp, "fetch_permalink")
        if link_json.get("permalink"):
            permalink = str(link_json["permalink"])
    except Exception:
        pass

    return {
        "platform": "instagram",
        "status": "uploaded",
        "media_id": media_id,
        "container_id": container_id,
        "trial_reel": bool(trial_reel),
        "url": permalink,
    }


def publish_facebook_reel(
    page_id: str,
    page_access_token: str,
    video_path: str | Path,
    description: str = "",
    *,
    dry_run: bool = False,
    graph_version: str = GRAPH_API_VERSION,
    session: Any = None,
) -> dict[str, Any]:
    """Upload and publish a local MP4 as a Facebook Page Reel using 3-phase rupload."""
    path, file_size = _validate_video_file(video_path)
    clean_desc = _format_caption(description)

    if dry_run:
        return {
            "platform": "facebook",
            "status": "dry_run",
            "page_id": str(page_id),
            "description_len": len(clean_desc),
            "video_path": str(path),
            "size_bytes": file_size,
        }

    pid = (page_id or "").strip()
    ptok = (page_access_token or "").strip()
    if not pid or not ptok:
        raise ValueError("page_id and page_access_token are required.")

    http = session or requests.Session()
    base = _graph_base(graph_version)

    start_resp = http.post(
        f"{base}/{pid}/video_reels",
        data={"upload_phase": "start", "access_token": ptok},
        timeout=30,
    )
    start_json = _parse_graph_json(start_resp, "fb_reels_start")
    video_id = str(start_json.get("video_id") or "").strip()
    if not video_id:
        raise MetaGraphError(f"Facebook Reels start returned no video_id: {start_json}", context="fb_reels_start")

    upload_url = str(start_json.get("upload_url") or f"https://rupload.facebook.com/video-upload/{graph_version}/{video_id}")
    _upload_rupload_binary(http, upload_url, ptok, path.read_bytes(), "fb_reels_binary")

    fin_resp = http.post(
        f"{base}/{pid}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": clean_desc,
            "access_token": ptok,
        },
        timeout=30,
    )
    fin_json = _parse_graph_json(fin_resp, "fb_reels_finish")

    return {
        "platform": "facebook",
        "status": "uploaded",
        "video_id": video_id,
        "post_id": fin_json.get("post_id"),
        "url": f"https://www.facebook.com/reel/{video_id}/",
    }
