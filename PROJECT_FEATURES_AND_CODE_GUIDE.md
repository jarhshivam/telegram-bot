# Reel Downloader By Shivam — Complete Code, Architecture & Features Guide

**Developed by:** SHIVAM YADAV (`@developershivvam` / `SHIVAM DEVELOPER`)
- **Live Website (Netlify):** https://reel-downloader-by-shivam.netlify.app/
- **Secret Admin Portal URL:** https://reel-downloader-by-shivam.netlify.app/#/shivam-admin-portal
- **Backend API & Bot Host (Railway):** https://reels-bot-production-7f787b35.up.railway.app
- **Telegram Bot:** `@Reeldownlaoderbyshivam27_bot`
- **Mandatory Channel:** `@reeldownloadershivam`

---

## 1. Project Architecture & Code Files

| File | Purpose & Key Functions |
| --- | --- |
| `start_all.py` | Unified Railway entrypoint (`Procfile`: `web: python start_all.py`). Runs Telegram bot in a background thread and FastAPI via Uvicorn on `$PORT`. |
| `bot.py` / `main.py` | Telegram Bot handlers (`/start`, `/help`, `/mydata`, `/unsubscribe`, `/subscribe`, `/broadcast`, `/stats`, `/recent`, `/setcookie`, `/setytcookies`), force-join `getChatMember` check, real-time admin alerts, metadata report delivery. |
| `downloader.py` | `yt-dlp` + `FFmpeg` + `Instaloader` multi-layer download engine (`download_media`, `download_audio_only`, `download_instagram_via_instaloader`, `_recover_and_merge_audio`, `ensure_telegram_audio_compat`, `probe_media_streams`). |
| `metadata_extractor.py` | FFprobe / Exif metadata extractor (`extract_video_metadata`, `format_metadata_report`) extracting specs, timestamps, embedded GPS + Google Maps link, device tags & JSON. |
| `media_tools.py` | FFmpeg + Pillow studio processors (`process_video_tool`, `process_audio_tool`, `process_image_tool`). |
| `api_server.py` | FastAPI REST API: Auth + 2FA TOTP, Downloader queue, `DELETE /api/downloads/{id}`, Media Studio, Schedules, Presets, Visitor Telemetry (`/api/telemetry/heartbeat`), and Admin API (`/api/admin/*`). |
| `monitoring.py` | SQLite database (`bot_database.db`) with safe migrations for `users`, `downloads`, `activity_logs`, `metadata_reports`, `broadcasts`, `bot_settings`, `web_users`, `download_jobs`, `scheduled_downloads`, `download_presets`, and `web_visitors`. |
| `security_utils.py` | SSRF protection (`validate_public_url`), disposable/fake email blocker (`validate_real_email`), RFC 6238 TOTP 2FA (`generate_totp_secret`, `verify_totp_code`), PBKDF2 password hashing, HMAC-SHA256 session tokens, `SlidingWindowRateLimiter`. |
| `web/src/App.jsx` | React + Vite + Tailwind CSS SaaS UI with hidden `#/shivam-admin-portal` admin login, quick taskbar, 10+ studio/downloader features, and visitor time-spent telemetry. |
| `web/index.html`, `web/public/robots.txt`, `web/public/sitemap.xml` | SEO meta tags, keywords, Schema.org `WebApplication` JSON-LD, Google Search Console verification tag, and sitemap. |

---

## 2. Implemented Features Checklist (160+ Features)

### Core Downloader & Social Platforms
- Instagram Reels (with `Instaloader` + `yt-dlp` + FFmpeg stereo audio recovery), Posts, Carousels, Stories
- YouTube Videos & Shorts (`watch?v=`, `youtu.be/`, `/shorts/`), Thumbnails
- TikTok, Facebook, X/Twitter, Pinterest, Reddit, LinkedIn, Vimeo, Dailymotion, Twitch, TeraBox & Direct `.mp4`
- Single & Bulk Multi-URL Queue, Batch `.txt` URL Importer, One-Click Clipboard Paste, Preview/Inspect before download
- Pause, Resume, Cancel, Retry, Delete (logged to Admin), Favorites, Search & Filter History, QR Code Share & Copy Share Link
- Audio-Only Download Mode (`MP3`, `M4A`, `WAV`)

### Media Studio (FFmpeg + Pillow)
- **Video Tools:** MP4/WebM export, 360p–2160p scaling, `9:16 Reels` / `1080p` presets, trim, compress, rotate, crop, thumbnail extraction, metadata
- **Audio Tools:** MP3/WAV/AAC conversion, audio extraction, `1.8x` volume boost, `30s` ringtone trim, metadata
- **Image Tools:** JPG/PNG/WebP conversion, `1080x1080` IG Post & `1280x720` YT Thumb presets, compress, resize, crop, thumbnails, EXIF metadata

### Security, Authentication & Telemetry
- Secret Admin Login Route (`/#/shivam-admin-portal`) hidden from public UI & sidebar
- Disposable/Fake Email Blocker + Domain Verification on Registration
- Google Authenticator (RFC 6238 TOTP 2FA) setup with QR code & 6-digit login verification
- SSRF Protection, Sliding-Window Rate Limiting, PBKDF2 Password Hashing, HMAC-SHA256 Tokens
- Full Admin Telemetry: Client IP tracking, Visitor Sessions & Time Spent (`duration_sec`), Download/Delete Audit Logs, Security Events, Telegram + Web User Management, Maintenance Mode, Force-Join Toggle & Full System JSON Backup

### PDF & Word Studio (`document_tools.py` + `POST /api/tools/pdf` + Telegram `/pdf`)
- Multi-PDF sequential merge & back-to-back duplex interleave
- Images (JPG/PNG/WebP) to multi-page PDF
- Word (`.docx`) to PDF & PDF to editable Word (`.docx`)
- Text to PDF export, Extract/Split page ranges, Burst all pages to ZIP
- Delete pages, Reorder pages, Rotate pages (`90`/`180`/`270`), Compress streams
- Custom text Watermark + Page Numbers (`Page X of Y`), Password Protect/Unlock & Metadata Editor
- Embedded 3D AI Showcase Promo Video (`web/public/promo-shivam.mp4`) & Telegram Bot Promotion

### Posts, Videos, Images & Sponsored Ads Hub (`posts_ads`)
- Public `/api/posts`, `/api/posts/media/{id}`, `/api/posts/{id}/click`
- Admin `/api/admin/posts` (upload image/video + CTA link), toggle active/pause, delete

### Multi-Project Deployment & Bot Hosting Hub (`deploy_hub.py` + `deployed_projects` + `deploy_to_hub.py`)
- Admin-only `POST /api/admin/deploy/site` — upload any static `.zip` or `.html` (Zip-Slip safe) and serve immediately at `/sites/<slug>/`
- Admin-only `POST /api/admin/deploy/bot` — enter any Telegram `BOT_TOKEN` (optionally upload `.py` or `.zip` project) to deploy & run instantly with Start/Stop/Restart/Logs/Delete
- One-command CLI deployment from Antigravity via `python deploy_to_hub.py site ...` or `python deploy_to_hub.py bot ...`
