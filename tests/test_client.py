"""Unit tests for meta_reels_direct."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

from meta_reels_direct import (
    MetaGraphError,
    cli,
    discover_accounts,
    exchange_long_lived_token,
    publish_facebook_reel,
    publish_instagram_reel,
)


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeSession:
    def __init__(self, handler: Any) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self._handler = handler

    def get(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append(("GET", url, kwargs))
        return self._handler("GET", url, kwargs)

    def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append(("POST", url, kwargs))
        return self._handler("POST", url, kwargs)


class TestMetaReelsDirect(unittest.TestCase):
    def test_exchange_long_lived_token(self) -> None:
        session = _FakeSession(
            lambda m, u, kw: _FakeResponse(200, {"access_token": "long_tok", "expires_in": 5184000})
        )
        res = exchange_long_lived_token("short_tok", "123", "sec", session=session)
        self.assertEqual(res["access_token"], "long_tok")
        self.assertEqual(session.calls[0][2]["params"]["grant_type"], "fb_exchange_token")

    def test_discover_accounts_maps_page_and_ig(self) -> None:
        session = _FakeSession(
            lambda m, u, kw: _FakeResponse(
                200,
                {
                    "data": [
                        {
                            "id": "page_1",
                            "name": "Demo Page",
                            "access_token": "ptok_1",
                            "instagram_business_account": {"id": "ig_1", "username": "demo_ig"},
                        },
                        {"id": "page_2", "name": "FB Only", "access_token": "ptok_2"},
                    ]
                },
            )
        )
        rows = discover_accounts("user_tok", session=session)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["ig_user_id"], "ig_1")
        self.assertEqual(rows[0]["page_access_token"], "ptok_1")
        self.assertIsNone(rows[1]["ig_user_id"])

    def test_publish_instagram_reel_full_flow_with_trial(self) -> None:
        polls = {"n": 0}

        def handler(method: str, url: str, kwargs: dict[str, Any]) -> _FakeResponse:
            if method == "POST" and url.endswith("/ig_1/media"):
                return _FakeResponse(200, {"id": "cont_9", "uri": "https://rupload.facebook.com/ig-api-upload/v22.0/cont_9"})
            if method == "POST" and "rupload.facebook.com" in url:
                return _FakeResponse(200, {"success": True})
            if method == "GET" and url.endswith("/cont_9"):
                polls["n"] += 1
                code = "IN_PROGRESS" if polls["n"] == 1 else "FINISHED"
                return _FakeResponse(200, {"status_code": code})
            if method == "POST" and url.endswith("/ig_1/media_publish"):
                return _FakeResponse(200, {"id": "media_77"})
            if method == "GET" and url.endswith("/media_77"):
                return _FakeResponse(200, {"permalink": "https://www.instagram.com/reel/Cxyz123/"})
            raise AssertionError(f"Unexpected call: {method} {url}")

        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "clip.mp4"
            mp4.write_bytes(b"\x00\x00\x00\x20ftypisom")
            session = _FakeSession(handler)
            res = publish_instagram_reel(
                "ig_1",
                "tok_1",
                mp4,
                "Hello Trial",
                trial_reel=True,
                poll_interval_s=0.0,
                session=session,
            )

        self.assertEqual(res["status"], "uploaded")
        self.assertTrue(res["trial_reel"])
        self.assertEqual(res["url"], "https://www.instagram.com/reel/Cxyz123/")
        create_data = session.calls[0][2]["data"]
        self.assertEqual(json.loads(create_data["trial_params"]), {"graduation_strategy": "MANUAL"})
        self.assertEqual(session.calls[1][2]["headers"]["Authorization"], "OAuth tok_1")

    def test_publish_facebook_reel_three_phase(self) -> None:
        def handler(method: str, url: str, kwargs: dict[str, Any]) -> _FakeResponse:
            if method == "POST" and url.endswith("/page_1/video_reels"):
                phase = kwargs["data"]["upload_phase"]
                if phase == "start":
                    return _FakeResponse(200, {"video_id": "fbvid_1", "upload_url": "https://rupload.facebook.com/video-upload/v22.0/fbvid_1"})
                if phase == "finish":
                    return _FakeResponse(200, {"success": True, "post_id": "fbpost_1"})
            if method == "POST" and "rupload.facebook.com/video-upload" in url:
                return _FakeResponse(200, {"success": True})
            raise AssertionError(f"Unexpected call: {method} {url}")

        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "fb.mp4"
            mp4.write_bytes(b"mp4bytes")
            session = _FakeSession(handler)
            res = publish_facebook_reel("page_1", "ptok_1", mp4, "FB desc", session=session)

        self.assertEqual(res["status"], "uploaded")
        self.assertEqual(res["video_id"], "fbvid_1")
        self.assertEqual(res["post_id"], "fbpost_1")
        self.assertEqual(res["url"], "https://www.facebook.com/reel/fbvid_1/")

    def test_meta_graph_error_raised_with_codes(self) -> None:
        session = _FakeSession(
            lambda m, u, kw: _FakeResponse(400, {"error": {"message": "Invalid token", "code": 190}})
        )
        with self.assertRaises(MetaGraphError) as ctx:
            discover_accounts("bad_tok", session=session)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.error_code, 190)

    def test_missing_file_and_cli_dry_run(self) -> None:
        with self.assertRaises(FileNotFoundError):
            publish_instagram_reel("ig_1", "tok", "/nonexistent/clip.mp4", dry_run=True)

        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "demo.mp4"
            mp4.write_bytes(b"123456")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["ig", "--ig-user-id", "ig_1", "--video", str(mp4), "--trial", "--dry-run"])
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertEqual(out["status"], "dry_run")
            self.assertTrue(out["trial_reel"])

            buf_fb = io.StringIO()
            with redirect_stdout(buf_fb):
                rc_fb = cli.main(["fb", "--page-id", "p_1", "--video", str(mp4), "--dry-run"])
            self.assertEqual(rc_fb, 0)
            self.assertEqual(json.loads(buf_fb.getvalue())["platform"], "facebook")


if __name__ == "__main__":
    unittest.main()
