# ReelTube by Shivam — Complete Interview Notes & Technical Guide

Use these notes to explain your **ReelTube (Reel Downloader, PDF Studio, Deploy Hub & Telegram Bot Ecosystem)** project confidently in **SOC Analyst L1**, **Cybersecurity**, **Python Backend**, or **Full-Stack Developer** interviews.

---

## 1. 30-Second Interview Elevator Pitch

> "I built **ReelTube**, a full-stack media automation, document processing, and hosting SaaS platform with a **React + Vite + Tailwind CSS** web frontend, a **FastAPI** backend, and an integrated **Telegram Bot (`python-telegram-bot`)** sharing a unified **SQLite** database.
>
> Beyond downloading public Reels, Shorts, and videos with **FFmpeg** audio-video stream merging and **ExifTool/FFprobe metadata forensics**, it includes a **17-operation PDF & Word Studio**, a **ZIP-based Website & Python Bot Deploy Hub**, **2FA authentication**, **SSRF & Zip-Slip security controls**, **real-time visitor/activity audit logging with digital evidence export**, and a **password-protected Resume & encrypted PDF generator**."

---

## 2. System Architecture Diagram

```mermaid
flowchart LR
  User["Web User / Telegram User"] --> WebUI["React 18 + Vite + Tailwind CSS"]
  User --> TGBot["Telegram Bot (@Reeldownlaoderbyshivam27_bot)"]
  WebUI -->|"REST API + JWT + WebApp HMAC"| API["FastAPI + Uvicorn (api_server.py)"]
  TGBot -->|"Async Handlers"| BotCore["bot.py / main.py"]
  API --> Pool["ThreadPoolExecutor (Background Jobs)"]
  Pool --> DL["downloader.py (yt-dlp + FFmpeg + Instaloader)"]
  API --> PDF["document_tools.py (ReportLab + pypdf + python-docx)"]
  API --> Media["media_tools.py (FFmpeg + Pillow)"]
  API --> Hub["deploy_hub.py (Static Sites + Child Bot Processes)"]
  API --> Dev["developer_profile.py (Skills + Encrypted Resume PDF)"]
  BotCore --> DL
  BotCore --> Meta["metadata_extractor.py (FFprobe + ExifTool)"]
  API --> DB["monitoring.py (SQLite + Safe Migrations + Audit Logs)"]
  BotCore --> DB
```

---

## 3. Exact Tech Stack Used

| Layer | Technologies & Libraries | Where Used |
| :--- | :--- | :--- |
| **Frontend** | React `18.3.1`, Vite `5.4.11`, Tailwind CSS `4.0`, `lucide-react` | `web/src/App.jsx`, `web/src/api.js`, `web/index.html` |
| **Backend API** | Python 3, FastAPI `>=0.115`, Uvicorn, Pydantic, `python-multipart` | `api_server.py`, `start_all.py` |
| **Telegram Bot** | `python-telegram-bot >= 21.0`, `httpx`, `requests` | `bot.py`, `main.py` |
| **Media & Forensics** | `yt-dlp >= 2026.9.16` (`2026.12.12`), `imageio-ffmpeg`, FFmpeg, ExifTool, Pillow | `downloader.py`, `media_tools.py`, `metadata_extractor.py` |
| **PDF & Docs** | `pypdf >= 5.0` (merge, split, encrypt/decrypt), `reportlab >= 4.2` (PDF generation), `python-docx` | `document_tools.py`, `developer_profile.py` |
| **Database** | SQLite (`bot_database.db`) with `PRAGMA table_info` schema migrations & indexes | `monitoring.py` |
| **Security** | Custom HMAC-SHA256 JWT tokens, TOTP 2FA (`qrcode`), PBKDF2/hashed passwords, SSRF validator, Sliding-Window Rate Limiter | `security_utils.py`, `api_server.py` |
| **Hosting & Testing** | Railway (Linux container via `Procfile`: `python start_all.py`), Python `unittest` (`20` automated tests) | `Procfile`, `.railwayignore`, `test_*.py` |

---

## 4. Module-by-Module Code Breakdown

1. **`start_all.py` (Single-Process Orchestrator)**
   - Starts the Telegram Bot polling loop in a background daemon `threading.Thread` (`telegram_bot.main(use_signals=False)`) and runs `uvicorn.run("api_server:app", host="0.0.0.0", port=$PORT)` in the main thread so both share one SQLite database and container on Railway.
2. **`api_server.py` (FastAPI REST Server)**
   - Serves the built React SPA (`web/dist`), SEO metadata injection (`ROUTE_SEO_META`), `/sites/<slug>/` static hosting, `/resume-shivam` shortcut, and all `/api/*` endpoints (`/api/auth/*`, `/api/downloads/*`, `/api/tools/*`, `/api/posts/*`, `/api/deploy/*`, `/api/developer/*`, `/api/admin/*`).
   - Uses `ThreadPoolExecutor(max_workers=3)` for non-blocking background downloads (`_run_job`) and `deque(maxlen=250)` (`_RingLogHandler`) to stream live runtime logs to the Admin Panel.
3. **`bot.py` & `main.py` (Telegram Bot)**
   - Enforces mandatory channel membership (`check_membership` via Telegram `getChatMember`), handles video/Reels/Shorts/TeraBox downloads, runs metadata forensics, provides inline PDF Studio & Deploy Hub workflows, and includes an Admin Portal (`/admin`) with Broadcasts, Force Join settings, Security Monitoring, and Activity Search.
4. **`downloader.py` (Multi-Engine Media Downloader)**
   - Normalizes YouTube `watch`, `shorts`, and `youtu.be` URLs (`normalize_youtube_url`).
   - Uses `_build_format_spec()` to separate **Telegram Bot mode** (`<= 50 MB` limit) from **Website mode** (`<= 500 MB`, `360p`–`2160p`, `mp4`/`webm`).
   - Isolates each job in a unique `job_<uuid>` folder, verifies video/audio streams via `probe_media_streams()`, fixes codec compatibility (`ensure_telegram_audio_compat()`), recovers missing audio via `_recover_and_merge_audio()`, and falls back to `Instaloader` or `TeraBox` / direct stream when needed.
5. **`metadata_extractor.py` (Media Forensics)**
   - Runs **FFprobe** and **ExifTool** on downloaded videos to extract technical specs, creation/modification timestamps, device/camera tags, and **ISO 6709 GPS coordinates** (generating a Google Maps link only when valid coordinates exist, and marking missing fields honestly as `NOT AVAILABLE` or `NOT EXPOSED BY SOURCE`).
6. **`document_tools.py` & `media_tools.py` (Studios)**
   - **PDF & Word Studio:** Sequential merge, back-to-back duplex interleave (`reverse_second`), `Word (.docx) <-> PDF`, images-to-PDF, split-to-ZIP, rotate, watermark + page numbers, compress, password encrypt/decrypt (`pypdf`), and metadata editing.
   - **Media Studio:** FFmpeg video convert/resize/trim/compress/rotate/crop/thumbnail, audio extract/convert/trim/volume boost, and Pillow image conversions.
7. **`deploy_hub.py` (Site & Bot Hosting)**
   - Safely extracts `.zip` website bundles (blocking **Zip-Slip** path traversal), hosts them under `/sites/<slug>/`, and validates/launches user-submitted Telegram bots via `BOT_TOKEN` (`getMe` verification + `subprocess.Popen` process management + log tailing).
8. **`developer_profile.py` (Skills, Resume Site & Encrypted PDF)**
   - Keeps public endpoints (`GET /api/developer/profile` and `/sites/resume-shivam/`) strictly **Skills + `@developershivvam` contact only**.
   - Unlocks full resume details (Education, `MasterSoft ERP` internship, GitHub/academic projects) via `POST /api/developer/unlock` (`hmac.compare_digest` against `ADMIN_WEB_PASSWORD`), and dynamically generates 2-page ATS PDFs via `ReportLab` + optional `pypdf` password encryption (`POST /api/developer/resume-pdf`).
9. **`monitoring.py` & `security_utils.py` (Database, Audit & Security)**
   - SQLite tables: `users`, `downloads`, `activity_logs`, `broadcast_history`, `bot_settings`, `metadata_reports`, `web_users`, `download_jobs`, `scheduled_downloads`, `download_presets`, `web_visitors`, `posts_ads`, `deployed_projects`.
   - Security helpers: `validate_public_url()` (SSRF protection), `SlidingWindowRateLimiter`, `create_auth_token()` / `verify_auth_token()`, `generate_totp_secret()` / `verify_totp_code()`, `validate_real_email()`, and `sanitize_filename()`.

---

## 5. Cybersecurity & SOC Highlights (Important for Security Roles!)

Mention these concrete controls if interviewing for **SOC Analyst L1 / Cybersecurity**:
- **SSRF Prevention:** `validate_public_url()` in `security_utils.py` resolves hostnames via `socket.getaddrinfo()` and blocks loopback (`127.0.0.1`), link-local/cloud metadata (`169.254.169.254`), private RFC1918 ranges, and dangerous schemes (`file://`, `javascript:`, `gopher://`).
- **Zip-Slip Protection:** `deploy_hub.py` normalizes ZIP member paths and rejects `..` or absolute paths escaping the extraction directory.
- **Constant-Time Auth & RBAC:** Password and Telegram WebApp `initData` HMAC-SHA256 checks use `hmac.compare_digest()` to prevent timing attacks; strict `_require_admin()` checks protect `/api/admin/*` routes.
- **Audit Logging & Incident Triage:** Every login failure, unauthorized admin/resume unlock attempt (`UNAUTHORIZED_DEV_UNLOCK`, `UNAUTHORIZED_WEB_ADMIN`), deletion (`PROJECT_DELETED`, `WEB_DOWNLOAD_DELETED`), ad interaction (`POST_AD_VIEWED`, `POST_AD_CLICKED`), and visitor IP/duration is logged with timestamps and exportable as a **Digital Evidence JSON dossier**.
- **Privacy & Secret Hygiene:** No passwords, cookies, or private resume data are embedded in frontend `web/dist` JS bundles; user-entered password messages in Telegram are deleted immediately (`update.message.delete()`).

---

## 6. Top Interview Questions & Model Answers

### Q1: Why did you combine FastAPI and a Telegram Bot in one project?
**Answer:** "I wanted users to access the same downloader, PDF tools, and hosting features from both a rich **3D React Web Dashboard** and **Telegram** without duplicating business logic or databases. Using `start_all.py`, FastAPI and `python-telegram-bot` share modular Python engines (`downloader.py`, `document_tools.py`, `developer_profile.py`) and one SQLite database (`monitoring.py`)."

### Q2: How do you handle long-running video downloads without freezing the API?
**Answer:** "In `api_server.py`, `POST /api/downloads/start` validates URLs, creates a `queued` record in `download_jobs`, and submits `_run_job()` to a `ThreadPoolExecutor(max_workers=3)`. It immediately returns job IDs to React, which polls `/api/downloads/list` every 1.2 seconds while active and triggers file download once `status === 'completed'`."

### Q3: How did you fix missing audio or out-of-sync audio in downloaded Reels/Videos?
**Answer:** "Some platforms serve video and audio as separate streams (`DASH`) or use incompatible codecs. In `downloader.py`, I isolate each download in a temporary `job_<uuid>` folder, probe streams with FFmpeg (`probe_media_streams`), normalize audio to stereo `AAC 192kbps 44.1kHz` with `-movflags +faststart` (`ensure_telegram_audio_compat`), and run a fallback separate-audio recovery + merge pass (`_recover_and_merge_audio`) or `Instaloader` fallback if audio is missing."

### Q4: How do you prevent SSRF and malicious uploads in your downloader and Deploy Hub?
**Answer:** "For URLs, `validate_public_url()` allows only `http/https`, blocks dangerous schemes, resolves DNS IPs, and rejects private/loopback/cloud-metadata IPs. For ZIP uploads in `deploy_hub.py`, I check file size limits, sanitize filenames (`sanitize_filename`), and verify every extracted archive member resolves strictly inside the target directory to block Zip-Slip attacks."

### Q5: How did you password-protect your Resume & PDF without exposing the password in frontend code?
**Answer:** "Public endpoints (`GET /api/developer/profile` and `/sites/resume-shivam/`) only return non-sensitive Technical Skills. Unlocking full details or downloading the PDF goes through server-side `POST /api/developer/unlock` and `POST /api/developer/resume-pdf`, which compare the submitted password using `hmac.compare_digest` against an environment-configurable secret. When encrypted mode is selected, `pypdf.PdfWriter.encrypt()` encrypts the generated PDF bytes as well."

### Q6: Tell me about a real production bug you debugged and fixed.
**Answer:** "Two real issues we diagnosed from live logs:
1. **Maintenance Mode `503` Block:** Guest users couldn't download on the website because `maintenance_mode` had been toggled to `'1'` in live settings. We traced the exact `ADMIN_SETTINGS_UPDATED` audit log timestamp, turned it off, added a live maintenance warning banner, and improved inline error display + 1.2s polling.
2. **Platform/Size Differences:** A local Windows `ffmpeg.exe` check and Telegram's 50 MB file cap shouldn't block Linux Railway containers or 1080p web downloads, so I updated `get_ffmpeg_exe()` to use `os.name == 'nt'` + `imageio_ffmpeg` and parameterized `download_media(for_web=True)` up to 500 MB."

### Q7: How do you test your code before deploying?
**Answer:** "I maintain an automated `unittest` suite (`test_api_and_tools.py`, `test_bot_features.py`, `test_metadata_extractor.py`, `test_downloader_suite.py` — 20 tests total) using FastAPI `TestClient`, `unittest.mock` for Telegram APIs/YouTube edge cases, and real FFmpeg/PyPDF operations, plus a post-build scan ensuring no secrets leak into `web/dist`."
