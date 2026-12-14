# meta-reels-direct

**[English](README.md) · [Türkçe](README.tr.md)**

Zero-middleware Python library and CLI for publishing **local `.mp4` files** directly as **Instagram Reels** (including **Trial Reels**) and **Facebook Page Reels** using Meta's official Graph API `v22.0+` resumable upload endpoints (`rupload.facebook.com`).

No S3 buckets, no public video hosting URLs, and no third-party SaaS scheduling middleware required.

## Why?

Most Meta Reels tutorials require uploading your MP4 to an external public CDN first (`video_url=...`). Meta's Graph API actually supports direct binary resumable uploads from disk:

- **Instagram Reels & Trial Reels:** `POST /{ig_user_id}/media` (`upload_type=resumable`) → binary `POST rupload.facebook.com/ig-api-upload/{version}/{container_id}` → status polling → `media_publish`
- **Facebook Page Reels:** 3-phase native upload via `POST /{page_id}/video_reels` (`start` → binary `rupload` → `finish`)

## Installation

```bash
pip install git+https://github.com/Korzgun/meta-reels-direct.git
```

Or locally in editable mode:

```bash
git clone https://github.com/Korzgun/meta-reels-direct.git
cd meta-reels-direct
pip install -e .
```

## Quick Start (Python)

```python
from meta_reels_direct import (
    discover_accounts,
    publish_facebook_reel,
    publish_instagram_reel,
)

# 1. Inspect managed Pages + linked Instagram Business/Creator accounts
accounts = discover_accounts(user_token="YOUR_USER_TOKEN")

# 2. Publish a local MP4 directly to Instagram Reels (or as a Trial Reel)
ig_res = publish_instagram_reel(
    ig_user_id=accounts[0]["ig_user_id"],
    access_token="YOUR_USER_TOKEN",
    video_path="clip.mp4",
    caption="Shipped directly from disk.",
    thumb_offset=2000,
    trial_reel=False,
)
print(ig_res["url"])

# 3. Publish the same local MP4 to a Facebook Page Reel
fb_res = publish_facebook_reel(
    page_id=accounts[0]["page_id"],
    page_access_token=accounts[0]["page_access_token"],
    video_path="clip.mp4",
    description="Cross-posted directly to Facebook Reels.",
)
print(fb_res["url"])
```

## Quick Start (CLI)

Tokens can be passed via flags or environment variables (`META_ACCESS_TOKEN`, `META_PAGE_ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`).

```bash
# Discover Page IDs, Page Tokens, and linked IG User IDs
meta-reels discover --token "$META_ACCESS_TOKEN"

# Exchange a short-lived token for a 60-day long-lived token
meta-reels exchange --token "$SHORT_TOKEN" --app-id "$META_APP_ID" --app-secret "$META_APP_SECRET"

# Dry-run or publish an Instagram Trial Reel from a local MP4
meta-reels ig --ig-user-id 17841400000000000 --video clip.mp4 --caption "Test Reel" --trial --dry-run

# Publish a Facebook Page Reel
meta-reels fb --page-id 100000000000000 --video clip.mp4 --description "Live Reel"
```

## Required Meta Permissions & New Pages Gotcha

Grant these scopes when generating your Meta User Access Token:

- `instagram_basic`
- `instagram_content_publish`
- `pages_show_list`
- `pages_read_engagement`
- `pages_manage_posts`
- `business_management` *(Critical: newly created Facebook Pages managed inside a Business Portfolio often return empty from `/me/accounts` unless `business_management` is granted alongside `pages_show_list`.)*

To make Facebook Page Reels visible to the general public (not only app admins), add a Privacy Policy URL in **App Settings → Basic** and switch your Meta App from **Development** to **Live**.

## License

MIT
