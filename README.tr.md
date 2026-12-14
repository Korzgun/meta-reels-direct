# meta-reels-direct

**[English](README.md) · [Türkçe](README.tr.md)**

Meta'nın resmi Graph API `v22.0+` kesintisiz yükleme uç noktalarını (`rupload.facebook.com`) kullanarak **yerel `.mp4` dosyalarını** doğrudan **Instagram Reels** (**Trial Reels** dahil) ve **Facebook Sayfa Reels** olarak yayınlayan aracı sunucusuz Python kütüphanesi ve CLI aracı.

Harici S3 bucket'ları, herkese açık video URL'leri veya üçüncü parti SaaS planlama yazılımları gerektirmez.

## Neden?

Çoğu Meta Reels rehberi, MP4 dosyanızı önce herkese açık bir CDN'e yüklemenizi (`video_url=...`) ister. Oysa Meta Graph API, diskten doğrudan ikili (binary) kesintisiz yüklemeyi destekler:

- **Instagram Reels & Trial Reels:** `POST /{ig_user_id}/media` (`upload_type=resumable`) → binary `POST rupload.facebook.com/ig-api-upload/{version}/{container_id}` → durum kontrolü → `media_publish`
- **Facebook Sayfa Reels:** `POST /{page_id}/video_reels` üzerinden 3 aşamalı yerel yükleme (`start` → binary `rupload` → `finish`)

## Kurulum

```bash
pip install git+https://github.com/Korzgun/meta-reels-direct.git
```

Veya düzenlenebilir (editable) modda yerel kurulum:

```bash
git clone https://github.com/Korzgun/meta-reels-direct.git
cd meta-reels-direct
pip install -e .
```

## Hızlı Başlangıç (Python)

```python
from meta_reels_direct import (
    discover_accounts,
    publish_facebook_reel,
    publish_instagram_reel,
)

# 1. Yönetilen Sayfaları ve bağlı Instagram İşletme/İçerik Üretici hesaplarını listele
accounts = discover_accounts(user_token="YOUR_USER_TOKEN")

# 2. Yerel MP4 dosyasını doğrudan Instagram Reels (veya Trial Reel) olarak yayınla
ig_res = publish_instagram_reel(
    ig_user_id=accounts[0]["ig_user_id"],
    access_token="YOUR_USER_TOKEN",
    video_path="clip.mp4",
    caption="Doğrudan diskten yayınlandı.",
    thumb_offset=2000,
    trial_reel=False,
)
print(ig_res["url"])

# 3. Aynı yerel MP4 dosyasını Facebook Sayfa Reels olarak yayınla
fb_res = publish_facebook_reel(
    page_id=accounts[0]["page_id"],
    page_access_token=accounts[0]["page_access_token"],
    video_path="clip.mp4",
    description="Doğrudan Facebook Reels'e çapraz yayınlandı.",
)
print(fb_res["url"])
```

## Hızlı Başlangıç (CLI)

Token'lar CLI bayrakları veya ortam değişkenleri (`META_ACCESS_TOKEN`, `META_PAGE_ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`) üzerinden verilebilir.

```bash
# Sayfa ID'lerini, Sayfa Token'larını ve bağlı IG Kullanıcı ID'lerini keşfet
meta-reels discover --token "$META_ACCESS_TOKEN"

# Kısa ömürlü token'ı 60 günlük uzun ömürlü token'a çevir
meta-reels exchange --token "$SHORT_TOKEN" --app-id "$META_APP_ID" --app-secret "$META_APP_SECRET"

# Yerel MP4 ile Instagram Trial Reel denemesi (dry-run) veya yayını
meta-reels ig --ig-user-id 17841400000000000 --video clip.mp4 --caption "Test Reel" --trial --dry-run

# Facebook Sayfa Reels yayınla
meta-reels fb --page-id 100000000000000 --video clip.mp4 --description "Live Reel"
```

## Gerekli Meta İzinleri ve Yeni Sayfa Notu

Meta Kullanıcı Erişim Token'ı oluştururken şu izinleri verin:

- `instagram_basic`
- `instagram_content_publish`
- `pages_show_list`
- `pages_read_engagement`
- `pages_manage_posts`
- `business_management` *(Kritik: Bir İşletme Portföyü içinde yönetilen yeni Facebook Sayfaları, `pages_show_list` yanında `business_management` izni verilmediği sürece `/me/accounts` ucunda genelde boş döner.)*

Facebook Sayfa Reels videolarının sadece uygulama yöneticilerine değil herkese görünür olması için **Uygulama Ayarları → Temel** bölümüne bir Gizlilik İlkesi URL'si ekleyin ve Meta Uygulamanızı **Geliştirme (Development)** modundan **Canlı (Live)** moda alın.

## Lisans

MIT
