"""CLI entrypoint for meta-reels-direct."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Sequence

from .client import (
    GRAPH_API_VERSION,
    discover_accounts,
    exchange_long_lived_token,
    publish_facebook_reel,
    publish_instagram_reel,
)


def _env_or_arg(value: str | None, env_key: str) -> str:
    return (value if value is not None else os.environ.get(env_key, "")).strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meta-reels",
        description="Publish local MP4 Reels directly to Instagram (incl. Trial Reels) and Facebook Pages via Meta Graph API.",
    )
    parser.add_argument("--graph-version", default=GRAPH_API_VERSION, help=f"Meta Graph API version (default: {GRAPH_API_VERSION})")

    sub = parser.add_subparsers(dest="command", required=True)

    p_disc = sub.add_parser("discover", help="List accessible Facebook Pages and linked Instagram Business accounts.")
    p_disc.add_argument("--token", default=None, help="User access token (or META_ACCESS_TOKEN env).")

    p_ex = sub.add_parser("exchange", help="Exchange a short-lived user token for a 60-day long-lived token.")
    p_ex.add_argument("--token", default=None, help="Short-lived user access token (or META_ACCESS_TOKEN env).")
    p_ex.add_argument("--app-id", default=None, help="Meta App ID (or META_APP_ID env).")
    p_ex.add_argument("--app-secret", default=None, help="Meta App Secret (or META_APP_SECRET env).")

    p_ig = sub.add_parser("ig", help="Publish a local MP4 as an Instagram Reel via resumable upload.")
    p_ig.add_argument("--ig-user-id", required=True, help="Instagram Professional account ID.")
    p_ig.add_argument("--token", default=None, help="User access token (or META_ACCESS_TOKEN env).")
    p_ig.add_argument("--video", required=True, help="Path to local MP4 file.")
    p_ig.add_argument("--caption", default="", help="Reel caption.")
    p_ig.add_argument("--thumb-offset", type=int, default=2000, help="Thumbnail frame offset in ms (default: 2000).")
    p_ig.add_argument("--trial", action="store_true", help="Publish as an Instagram Trial Reel (manual graduation).")
    p_ig.add_argument("--no-feed", action="store_true", help="Do not share Reel to main Instagram profile grid.")
    p_ig.add_argument("--dry-run", action="store_true", help="Validate local file and return payload summary without calling Meta.")

    p_fb = sub.add_parser("fb", help="Publish a local MP4 as a Facebook Page Reel via 3-phase rupload.")
    p_fb.add_argument("--page-id", required=True, help="Facebook Page ID.")
    p_fb.add_argument("--page-token", default=None, help="Page access token (or META_PAGE_ACCESS_TOKEN env).")
    p_fb.add_argument("--video", required=True, help="Path to local MP4 file.")
    p_fb.add_argument("--description", default="", help="Facebook Reel description.")
    p_fb.add_argument("--dry-run", action="store_true", help="Validate local file and return payload summary without calling Meta.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "discover":
            out = discover_accounts(
                _env_or_arg(args.token, "META_ACCESS_TOKEN"),
                graph_version=args.graph_version,
            )
        elif args.command == "exchange":
            out = exchange_long_lived_token(
                _env_or_arg(args.token, "META_ACCESS_TOKEN"),
                _env_or_arg(args.app_id, "META_APP_ID"),
                _env_or_arg(args.app_secret, "META_APP_SECRET"),
                graph_version=args.graph_version,
            )
        elif args.command == "ig":
            out = publish_instagram_reel(
                args.ig_user_id,
                _env_or_arg(args.token, "META_ACCESS_TOKEN"),
                args.video,
                args.caption,
                share_to_feed=not args.no_feed,
                thumb_offset=args.thumb_offset,
                trial_reel=args.trial,
                dry_run=args.dry_run,
                graph_version=args.graph_version,
            )
        elif args.command == "fb":
            out = publish_facebook_reel(
                args.page_id,
                _env_or_arg(args.page_token, "META_PAGE_ACCESS_TOKEN"),
                args.video,
                args.description,
                dry_run=args.dry_run,
                graph_version=args.graph_version,
            )
        else:
            parser.error(f"Unknown command: {args.command}")
            return 2
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
