import asyncio
import hmac
import io
import json
import logging
import os
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse
import requests
import yt_dlp
from telegram import (
    BotCommand,
    ChatMemberUpdated,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Update,
    WebAppInfo,
)
from telegram.error import Forbidden, RetryAfter, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

from downloader import (
    AUDIO_QUALITY_PROFILES,
    FileTooLargeError,
    InstagramAccessError,
    InvalidMediaError,
    MissingAudioError,
    YouTubeVerificationError,
    YTDLP_VERSION,
    download_audio_only,
    download_media,
    get_ffmpeg_exe,
    normalize_youtube_url,
)
from metadata_extractor import extract_video_metadata, format_metadata_report
from document_tools import process_pdf_tool
from developer_profile import (
    build_developer_resume_pdf,
    get_public_skills_profile,
    get_unlocked_developer_profile,
)
from deploy_hub import (
    deploy_static_site,
    get_bot_live_status,
    prepare_python_bot,
    read_bot_logs,
    safe_slug,
    start_bot_process,
    stop_bot_process,
    verify_telegram_bot_token,
)
from cyber_tools import (
    analyze_password_strength,
    compute_hashes_bytes,
    compute_hashes_text,
    inspect_email_security,
    passive_domain_recon,
    scan_url_security,
)
from monitoring import BotDatabase

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# --- CONFIGURATION (EXISTING IDENTITY PRESERVED) ---
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_ID = 8896659111
ADMIN_IDS = [8896659111, 8941719087]
ADMIN_USERNAMES = {"developershivvam", "shivu277"}
REQUIRED_GROUP_ID = "@reeldownloadershivam"
INVITE_LINK = "https://t.me/reeldownloadershivam"
DEVELOPER_NAME = "SHIVAM YADAV"
BRAND_NAME = "SHIVAM DEVELOPER"
YTDLP_VERSION = getattr(yt_dlp.version, "__version__", "unknown")
YTDLP_FORMAT_SPEC = "best[filesize<48M]/bestvideo[filesize<40M]+bestaudio/best[ext=mp4]/best"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
DB_PATH = os.path.join(BASE_DIR, "bot_database.db")
TERABOX_COOKIE_PATH = os.path.join(BASE_DIR, "terabox_cookie.txt")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

FFMPEG_PATH = get_ffmpeg_exe(BASE_DIR)

db = BotDatabase(DB_PATH, REQUIRED_GROUP_ID, INVITE_LINK)
ACTIVE_DOWNLOADS: dict[tuple[int, int], bool] = {}
ACTIVE_BROADCAST_CANCEL: dict[int, bool] = {}


# --- ADMIN NOTIFICATION HELPER ---
WEB_APP_URL = os.environ.get("WEB_APP_URL", "https://reel-downloader-by-shivam.netlify.app/")
ABHI_STUDIO_URL = os.environ.get("ABHI_STUDIO_URL", "https://reel-downloader-by-shivam.netlify.app/abhi-studio.html")
SHIVAM_PORTFOLIO_URL = os.environ.get("SHIVAM_PORTFOLIO_URL", "https://reel-downloader-by-shivam.netlify.app/shivam.html")


def _is_admin(user) -> bool:
  if not user:
    return False
  uname = (getattr(user, "username", None) or "").lstrip("@").lower()
  return user.id in ADMIN_IDS or uname in ADMIN_USERNAMES


async def notify_admin(
    context: ContextTypes.DEFAULT_TYPE,
    user,
    event_type: str,
    file_name: str = "-",
    file_type: str = "-",
    status: str = "OK",
):
  """Sends a rate-limited real-time activity notification to the primary admin."""
  if not user or _is_admin(user):
    return
  if not db.should_notify_admin(user.id, event_type):
    return

  username = f"@{user.username}" if user.username else (user.first_name or "Unknown")
  ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
  text = (
      f"🔔 **NEW USER ACTIVITY**\n\n"
      f"👤 **User:** {username}\n"
      f"🆔 **User ID:** `{user.id}`\n\n"
      f"📌 **Activity:** `{event_type}`\n\n"
      f"📁 **File:** `{str(file_name or '-')[:60]}`\n"
      f"📦 **Type:** `{file_type or '-'}`\n\n"
      f"🕒 **Time:** `{ts}`\n"
      f"📊 **Status:** `{status}`"
  )
  keyboard = InlineKeyboardMarkup([
      [InlineKeyboardButton("🔎 VIEW USER ACTIVITY", callback_data=f"sec_user:{user.id}")]
  ])
  try:
    await context.bot.send_message(
        chat_id=OWNER_ID,
        text=text,
        reply_markup=keyboard,
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
  except Exception as e:
    logger.error(f"Could not deliver admin notification: {e}")


# --- TERABOX & DIRECT STREAM ENGINE ---
def is_terabox_url(url: str) -> bool:
  tera_domains = [
      "terabox", "1024tera", "teraboxapp", "teraboxlink",
      "freeterabox", "tibibox", "4funbox", "mirrobox", "nephobox",
  ]
  lower = url.lower()
  return any(domain in lower for domain in tera_domains)


def get_terabox_cookie() -> str:
  if os.path.exists(TERABOX_COOKIE_PATH):
    try:
      with open(TERABOX_COOKIE_PATH, "r", encoding="utf-8") as f:
        c = f.read().strip()
        if c:
          return c
    except Exception:
      pass
  return ""


def download_terabox_file(url: str) -> tuple[str, str]:
  """Downloads a TeraBox shared file with cookie resolution."""
  cookie = get_terabox_cookie()
  headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
      "Accept-Language": "en-US,en;q=0.5",
  }
  if cookie:
    headers["Cookie"] = cookie if "ndus=" in cookie else f"ndus={cookie}"

  session = requests.Session()
  initial_res = session.get(url, headers=headers, timeout=20)
  if not initial_res.ok:
    raise Exception(f"TeraBox page returned HTTP {initial_res.status_code}")

  final_url = initial_res.url
  parsed = urlparse(final_url)
  query_params = parse_qs(parsed.query)
  surl = query_params["surl"][0] if "surl" in query_params else None
  if not surl:
    match = re.search(r"/s/1?([a-zA-Z0-9_-]+)", final_url)
    if match:
      surl = match.group(1)
  if not surl:
    match = re.search(r"surl=([a-zA-Z0-9_-]+)", initial_res.text)
    if match:
      surl = match.group(1)
  if not surl:
    raise Exception("Could not extract TeraBox share ID (surl) from the link.")

  js_tokens = re.findall(r'fn%28%22(.*?)%22%29', initial_res.text)
  logids = re.findall(r"dp-logid=(.*?)&", initial_res.text)
  api_params = {
      "app_id": "250528",
      "web": "1",
      "channel": "dubox",
      "clienttype": "0",
      "jsToken": js_tokens[0] if js_tokens else "",
      "dp-logid": logids[0] if logids else "",
      "page": "1",
      "num": "20",
      "by": "name",
      "order": "asc",
      "site_referer": final_url,
      "shorturl": surl,
      "root": "1,",
  }
  api_headers = dict(headers)
  api_headers.update({"Referer": final_url, "Accept": "application/json, text/plain, */*"})

  list_res = session.get(
      "https://www.terabox.app/share/list",
      headers=api_headers,
      params=api_params,
      timeout=25,
  )
  data = list_res.json() if list_res.ok else {}
  if data.get("errmsg") == "need verify" or data.get("errno") == 460020:
    raise Exception(
        "TeraBox requires an active account cookie. Admin can set it via `/setcookie ndus=YOUR_COOKIE`"
    )
  if not data or not data.get("list"):
    raise Exception(f"TeraBox returned: {data.get('errmsg', 'Empty file list')}")

  file_item = data["list"][0]
  download_link = file_item.get("dlink")
  file_name = file_item.get("server_filename") or f"terabox_{surl}.mp4"
  if not download_link:
    raise Exception("Direct download stream not available for this TeraBox file.")

  safe_name = re.sub(r'[\\/*?:"<>|]', "", file_name)
  save_path = os.path.join(DOWNLOAD_DIR, safe_name)
  with session.get(download_link, headers=dict(headers), stream=True, timeout=60) as r:
    r.raise_for_status()
    with open(save_path, "wb") as f:
      for chunk in r.iter_content(chunk_size=65536):
        if chunk:
          f.write(chunk)
  return save_path, file_name


def download_direct_stream(url: str) -> tuple[str, str]:
  """Downloads any direct video URL (e.g. .mp4, .mkv, .mov) via streaming."""
  parsed = urlparse(url)
  file_name = re.sub(r'[\\/*?:"<>|]', "", os.path.basename(parsed.path) or "video.mp4")
  file_path = os.path.join(DOWNLOAD_DIR, file_name)
  with requests.get(
      url, stream=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"}
  ) as r:
    r.raise_for_status()
    with open(file_path, "wb") as f:
      for chunk in r.iter_content(chunk_size=65536):
        if chunk:
          f.write(chunk)
  return file_path, file_name


# --- MEMBERSHIP & FORCE JOIN VERIFICATION ---
async def check_membership(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> bool:
  """Strictly verifies channel membership via Telegram getChatMember API."""
  user = update.effective_user
  if not user:
    return False
  user_id = user.id
  db.track_user(user_id, user.username, user.first_name)

  if _is_admin(user):
    db.update_membership_status(user_id, "admin")
    return True

  if db.get_setting("force_join_enabled", "1") != "1":
    return True

  required_chat = db.get_setting("required_chat_id", str(REQUIRED_GROUP_ID))
  invite_link = db.get_setting("invite_link", INVITE_LINK)
  try:
    chat_target: int | str = int(required_chat)
  except ValueError:
    chat_target = required_chat

  api_error = False
  try:
    member = await context.bot.get_chat_member(
        chat_id=chat_target, user_id=user_id
    )
    status = getattr(member, "status", "")
    db.update_membership_status(user_id, status or "unknown")
    if status in ["member", "administrator", "creator"]:
      return True
  except Exception as e:
    api_error = True
    logger.error(f"Error checking membership: {e}")
    db.log_activity(
        user_id,
        user.username,
        "MEMBERSHIP_API_ERROR",
        status="error",
        metadata=str(e)[:200],
    )

  db.log_activity(
      user_id,
      user.username,
      "MEMBERSHIP_DENIED",
      status="api_error" if api_error else "blocked",
      metadata=f"chat={required_chat}",
  )
  await notify_admin(
      context,
      user,
      "MEMBERSHIP_DENIED",
      status="api_error" if api_error else "blocked",
  )

  reply_markup = InlineKeyboardMarkup([
      [InlineKeyboardButton("📢 JOIN CHANNEL", url=invite_link)],
      [InlineKeyboardButton("✅ VERIFY JOIN", callback_data="check_sub")],
  ])
  if api_error:
    text = (
        "⚠️ **MEMBERSHIP VERIFICATION FAILED**\n\n"
        "Unable to verify your channel membership right now. "
        "Please ensure you have joined our official channel and click **VERIFY JOIN** to retry.\n\n"
        f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
    )
  else:
    text = (
        "🔒 **JOIN OUR CHANNEL FIRST**\n\n"
        "Please join our official Telegram channel to use this bot."
    )
  if update.message:
    await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
  elif update.callback_query:
    await update.callback_query.message.edit_text(
        text, reply_markup=reply_markup, parse_mode="Markdown"
    )
  return False


# --- USER COMMANDS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if user:
    db.track_user(user.id, user.username, user.first_name)
    db.log_activity(user.id, user.username, "BOT_START", status="ok")
    await notify_admin(context, user, "BOT_START", status="ok")

  if not await check_membership(update, context):
    return

  first_name = (user.first_name if user else None) or "Friend"
  invite_link = db.get_setting("invite_link", INVITE_LINK)
  keyboard = InlineKeyboardMarkup([
      [
          InlineKeyboardButton("📢 Join Community", url=invite_link),
          InlineKeyboardButton("🌐 Open Website", url=WEB_APP_URL),
      ],
      [
          InlineKeyboardButton("🚀 Open 3D Studio Inside Bot", web_app=WebAppInfo(url=WEB_APP_URL)),
      ],
      [
          InlineKeyboardButton("📸 Abhi Photo Studio (Mini App)", web_app=WebAppInfo(url=ABHI_STUDIO_URL)),
          InlineKeyboardButton("🌐 Abhi Studio Link", url=ABHI_STUDIO_URL),
      ],
      [
          InlineKeyboardButton("🌟 Shivam Portfolio & Links", url=SHIVAM_PORTFOLIO_URL),
      ],
      [
          InlineKeyboardButton("🌐 Deploy Website (ZIP)", callback_data="hub_host_site"),
          InlineKeyboardButton("🤖 Deploy Bot (Token+ZIP)", callback_data="hub_host_bot"),
      ],
      [
          InlineKeyboardButton("🚀 Deploy Hub (Live Sites)", callback_data="admin_deploy_hub"),
          InlineKeyboardButton("📄 PDF & Word Studio", callback_data="pdf_studio"),
      ],
      [
          InlineKeyboardButton("🛡️ Cyber Security Toolkit", callback_data="cyber_hub"),
          InlineKeyboardButton("🎧 Audio & Quality Settings", callback_data="audio_quality_menu"),
      ],
      [
          InlineKeyboardButton("👨‍💻 Developer Skills", callback_data="about_dev"),
          InlineKeyboardButton("ℹ️ About Bot", callback_data="about_bot"),
      ],
      [
          InlineKeyboardButton("❓ Help Manual", callback_data="show_help"),
          InlineKeyboardButton("✨ Web Features", callback_data="web_features"),
      ],
      [
          InlineKeyboardButton("🔒 Privacy & My Data", callback_data="my_data"),
      ],
  ])
  welcome_text = (
      "🚀 **WELCOME TO DEVELOPER BOT**\n\n"
      f"Hello, **{first_name}**!\n\n"
      "Welcome to **ReelTube by Shivam** — the official **Ultimate Reel & Media Downloader, PDF Studio & Deploy Hub** (Bot + Web Ecosystem).\n\n"
      "✨ **New & Available Features:**\n\n"
      "• **🌐 Website & Bot Deploy Hub (`/deploy`, `/deploysite`, `/deploybot`):** Import any `.zip`/`.html` website for an instant **Live Link**, OR launch a live Telegram Bot with `BOT_TOKEN` + `.zip`!\n"
      "• **🚀 3D Studio Mini App (`/studio`):** Full 3D Website right inside Telegram (`https://reel-downloader-by-shivam.netlify.app/`)\n"
      "• **📸 Abhi Photo Studio (`/abhistudio`):** Cinematic Photography Portfolio, Shoot Booking & Client Reviews inside Bot\n"
      "• **📄 PDF & Word Studio (`/pdf`):** Sequential & Back-to-Back PDF Merge, Images→PDF, Word↔PDF, Split, Rotate, Watermark, Compress & Protect\n"
      "• **🛡️ Cyber Security Toolkit (`/cyber`):** URL Safety & SSRF Scanner, Password Strength Checker, File/Text Hasher (MD5/SHA256), Email SPF/DMARC Check & Passive DNS/SSL Recon\n"
      "• **🎬 Media Studio (Web/Mini App):** Video, Audio & Image Tools + AI Showcase Video\n"
      "• **🔍 Advanced Metadata Extractor:** Technical specs, timestamps, embedded GPS & Maps link, device tags & JSON\n"
      "• **📥 Multi-Platform Downloader:** YouTube (Videos & Shorts), Instagram Reels/Posts, TikTok, Facebook, X, Pinterest, Reddit, TeraBox\n"
      "• **👨‍💻 Developer Skills (`/developer`):** Technical & cybersecurity skills of SHIVAM YADAV\n"
      "• **🔒 Community Verification & Security:** Force-join protection, rate limiting & activity logs\n\n"
      f"👨‍💻 **Developer:** {DEVELOPER_NAME}\n\n"
      f"⚡ **Powered by {BRAND_NAME}**\n\n"
      "🔒 _Privacy Notice: Internal bot actions and download requests are logged for security and service operation. "
      "Use /mydata to view your stored data or /unsubscribe to opt out of announcements._"
  )
  await update.message.reply_text(
      welcome_text, reply_markup=keyboard, parse_mode="Markdown"
  )


def get_web_platform_text() -> str:
  return (
      "🌐 **REELTUBE BY SHIVAM — 3D STUDIO & PDF MERGER**\n"
      f"🔗 **Live URL:** {WEB_APP_URL}\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "**Why Use the 3D Studio (Opens Inside Telegram Too!)?**\n"
      "Built with 3D Glassmorphism UI, zero 50 MB Telegram file limits, & all tools in one place.\n\n"
      "📄 **1. PDF Merger & Word Studio:**\n"
      "• **Merge PDFs**, **Back-to-Back Interleave**, & **Images → PDF**\n"
      "• **Word (.docx) ↔ PDF Converter**, **Text → PDF**, & **Split ZIP**\n"
      "• **Delete/Reorder/Rotate Pages**, **Watermark + Page Numbers**, **Compress**, **Password Lock/Unlock** & **Metadata**\n\n"
      "⚡ **2. Smart Downloader & Bulk Queue:**\n"
      "• Single, **Bulk Multi-URL**, `.txt` Batch Import & **1-Click Clipboard Paste**\n"
      "• **Audio-Only Mode (MP3/M4A/WAV)** + **Inspect Preview** + **QR Share**\n\n"
      "🎬 **3. Video, Audio & Image Studio (FFmpeg):**\n"
      "• Export **MP4/WebM**, **`9:16` Reels Preset**, **Trim, Compress, Rotate, Crop**\n"
      "• **MP3/WAV/AAC**, **30s Ringtone Trim**, **1.8x Bass Boost**, **IG 1080×1080 / YT 1280×720**\n\n"
      "📢 **4. Posts, Ads & Security:**\n"
      "• **Posts, Video/Image Feed & Sponsored Ads Hub**\n"
      "• **2FA Google Authenticator** & Verified Email Protection\n"
      "• _Developed by SHIVAM YADAV_\n\n"
      f"👉 Open now or tap button below: {WEB_APP_URL}"
  )


def get_developer_profile_text() -> str:
  prof = get_public_skills_profile()
  lines = [
      "👨‍💻 **DEVELOPER SKILLS — SHIVAM YADAV**",
      f"⚡ **Brand:** {BRAND_NAME}",
      "━━━━━━━━━━━━━━━━━━━━",
  ]
  for cat, items in prof["skills"].items():
    lines.append(f"**{cat}:**")
    for item in items:
      lines.append(f"• {item}")
    lines.append("")
  return "\n".join(lines).strip()


def get_developer_profile_keyboard() -> InlineKeyboardMarkup:
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton("🔒 Unlock Developer Details", callback_data="dev_unlock_prompt"),
      ],
      [
          InlineKeyboardButton("🚀 Open ReelTube Studio (Bot)", web_app=WebAppInfo(url=WEB_APP_URL)),
          InlineKeyboardButton("🌐 Resume Shivam Site", url=f"{WEB_APP_URL.rstrip('/')}/sites/resume-shivam/"),
      ],
      [
          InlineKeyboardButton("🛡️ Open Developer Skills", url=f"{WEB_APP_URL.rstrip('/')}/developer"),
          InlineKeyboardButton("📩 Contact @developershivvam", url="https://t.me/developershivvam"),
      ],
      [
          InlineKeyboardButton("📢 Official Channel", url=INVITE_LINK),
      ],
  ])


def _get_unlocked_developer_keyboard() -> InlineKeyboardMarkup:
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton("🔐 Download Locked Resume PDF", callback_data="dev_pdf_locked"),
          InlineKeyboardButton("📄 Download ATS Resume PDF", callback_data="dev_pdf_ats"),
      ],
      [
          InlineKeyboardButton("💻 GitHub (@jarhshivam)", url="https://github.com/jarhshivam"),
          InlineKeyboardButton("🔗 LinkedIn", url="https://www.linkedin.com/in/shivam-yadav-790739321/"),
      ],
      [
          InlineKeyboardButton("🌐 Resume Shivam Site", url=f"{WEB_APP_URL.rstrip('/')}/sites/resume-shivam/"),
          InlineKeyboardButton("📩 @developershivvam", url="https://t.me/developershivvam"),
      ],
  ])


def get_unlocked_developer_text() -> str:
  prof = get_unlocked_developer_profile()
  edu = prof["education"][0]
  intern = prof["internship"]
  proj_lines = "\n".join(f"• **{p['title']}** ({p['stack']})" for p in prof["projects"])
  return (
      "🔓 **UNLOCKED DEVELOPER DETAILS — SHIVAM YADAV**\n"
      f"⚡ **Brand:** {BRAND_NAME} (`@developershivvam`)\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"📍 **Location:** {prof['location']}\n"
      f"📧 **Email:** `{prof['email']}` | 📱 `{prof['phone']}`\n\n"
      f"🎓 **Education:** {edu['degree']} — {edu['institution']}\n"
      f"• Stage: {edu['stage']} | Expected: {edu['expected_graduation']} | First-Year CGPA: {edu['cgpa']}\n\n"
      f"💼 **Internship:** {intern['company']} ({intern['duration']})\n"
      f"• {intern['role']} — _{intern['project']}_\n\n"
      f"🚀 **GitHub & Academic Projects ({len(prof['projects'])}):**\n"
      f"{proj_lines}\n\n"
      "🛡️ **Security Labs & Objective:** Windows Event 4625, Splunk SIEM, Wireshark, OSINT, Data Validation.\n"
      "👇 Tap a button below anytime to download your fresh **Password-Protected** or **ATS Resume PDF**!"
  )


async def _send_developer_resume_pdf(message, mode: str, expected_pw: str):
  encrypt = mode != "ats"
  pdf_bytes = build_developer_resume_pdf(encrypt_password=expected_pw if encrypt else None)
  fname = "Shivam_Yadav_Resume_Protected.pdf" if encrypt else "Shivam_Yadav_Resume_ATS.pdf"
  caption = (
      "🔐 **Password-Protected Resume PDF**\nEnter your developer password to open this file."
      if encrypt
      else "📄 **ATS-Friendly Resume PDF**\nUnlocked after password verification (clean formatting + clickable GitHub/LinkedIn links)."
  )
  bio = io.BytesIO(pdf_bytes)
  bio.name = fname
  await message.reply_document(document=bio, filename=fname, caption=caption, parse_mode="Markdown")


def get_help_guide_text() -> str:
  return (
      "❓ **COMPLETE USER MANUAL & FEATURES GUIDE**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "**1️⃣ How to Download Videos on Telegram (4 Easy Steps):**\n"
      "• **Step 1:** Join `@reeldownloadershivam` and tap **Verify Join**.\n"
      "• **Step 2:** Copy any **public** video/reel link from YouTube (`watch?v=`, `youtu.be/`, **Shorts**), **Instagram** (Reels/Posts/Carousels), **TikTok, Facebook, X, Pinterest, Reddit, Vimeo, TeraBox** & direct `.mp4`.\n"
      "• **Step 3:** Paste the link right here in chat.\n"
      "• **Step 4:** Receive synced video + **Detailed Metadata Report** (Specs, Timestamps, GPS & Maps link, Device & JSON).\n\n"
      "**2️⃣ Website & Bot Deploy Hub (`/deploy`):**\n"
      "• **🌐 Deploy Website (`/deploysite`):** Upload any `.zip` or `.html` website package -> instantly get a public **Live Link** (`https://reels-bot-production-7f787b35.up.railway.app/sites/<slug>/`).\n"
      "• **🤖 Deploy Bot (`/deploybot`):** Enter your Telegram `BOT_TOKEN` + upload `.zip`/`.py` (or Starter Bot) -> your bot launches live!\n\n"
      "**3️⃣ 3D Studio Mini App & Website:**\n"
      f"🌐 Visit or open inside Telegram (`/studio`): {WEB_APP_URL}\n"
      "• **PDF Merger & Word Studio (`/pdf`):** Sequential/Back-to-Back Merge, Word↔PDF, Split, Rotate, Watermark, Compress & Protect.\n"
      "• **Bulk Downloader + Video/Audio/Image Studio + QR Share + Developer Skills.**\n\n"
      "**4️⃣ All Telegram Bot Commands:**\n"
      "• `/start` — Welcome menu & all tools\n"
      "• `/deploy` — Host Websites (ZIP) & Telegram Bots (Token+ZIP)\n"
      "• `/deploysite` — Import Website ZIP -> Instant Live URL\n"
      "• `/deploybot` — Import Bot Token + ZIP -> Launch Live Bot\n"
      "• `/studio` — Launch 3D Website & Studio inside Telegram\n"
      "• `/pdf` — PDF Merger & Word Converter Studio\n"
      "• `/developer` — Developer Skills (SHIVAM YADAV)\n"
      "• `/ads` — Posts, Videos & Sponsored Ads Hub\n"
      "• `/help` — Open this complete user manual\n"
      "• `/mydata` / `/unsubscribe` / `/subscribe`\n\n"
      f"👨‍💻 **Developer:** {DEVELOPER_NAME} | ⚡ {BRAND_NAME}"
  )


def get_help_keyboard() -> InlineKeyboardMarkup:
  invite_link = db.get_setting("invite_link", INVITE_LINK)
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton("📢 Join Official Channel", url=invite_link),
          InlineKeyboardButton("🌐 Visit Website", url=WEB_APP_URL),
      ],
      [
          InlineKeyboardButton("🚀 Open 3D Mini App Inside Bot", web_app=WebAppInfo(url=WEB_APP_URL)),
      ],
      [
          InlineKeyboardButton("🌐 Deploy Website (ZIP)", callback_data="hub_host_site"),
          InlineKeyboardButton("🤖 Deploy Bot (Token+ZIP)", callback_data="hub_host_bot"),
      ],
      [
          InlineKeyboardButton("🚀 Open Deploy Hub", callback_data="admin_deploy_hub"),
          InlineKeyboardButton("👨‍💻 Developer Skills", callback_data="about_dev"),
      ],
      [
          InlineKeyboardButton("✨ Web Features", callback_data="web_features"),
          InlineKeyboardButton("🔒 My Data", callback_data="my_data"),
      ],
  ])


def get_pdf_studio_keyboard(count: int = 0) -> InlineKeyboardMarkup:
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton(f"🔗 Merge PDFs ({count})", callback_data="pdf_op:merge"),
          InlineKeyboardButton("🔄 Back-to-Back Merge", callback_data="pdf_op:interleave"),
      ],
      [
          InlineKeyboardButton("🖼️ Images → PDF", callback_data="pdf_op:images_to_pdf"),
          InlineKeyboardButton("📝 Word → PDF", callback_data="pdf_op:word_to_pdf"),
      ],
      [
          InlineKeyboardButton("📄 PDF → Word", callback_data="pdf_op:pdf_to_word"),
          InlineKeyboardButton("🗜️ Compress PDF", callback_data="pdf_op:compress"),
      ],
      [
          InlineKeyboardButton("💧 Watermark + Page#", callback_data="pdf_op:stamp"),
          InlineKeyboardButton("🔄 Rotate 90°", callback_data="pdf_op:rotate"),
      ],
      [
          InlineKeyboardButton("✂️ Split Pages (ZIP)", callback_data="pdf_op:split_zip"),
          InlineKeyboardButton("🔍 Inspect PDF", callback_data="pdf_op:inspect"),
      ],
      [
          InlineKeyboardButton("🔐 Protect PDF", callback_data="pdf_op:protect"),
          InlineKeyboardButton("🗑️ Clear Queue", callback_data="pdf_op:clear"),
      ],
      [
          InlineKeyboardButton("🚀 Open 3D PDF Studio (Bot)", web_app=WebAppInfo(url=WEB_APP_URL)),
          InlineKeyboardButton("🌐 Visit Website", url=WEB_APP_URL),
      ],
  ])


async def ads_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  posts = db.list_posts_ads(active_only=True, limit=6)
  if not posts:
    await update.message.reply_text(
        "📢 **Posts & Sponsored Ads Hub**\n\nNo active posts yet! Open our 3D Studio to explore more.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🌐 Open 3D Studio", web_app=WebAppInfo(url=WEB_APP_URL))]]),
        parse_mode="Markdown",
    )
    return
  lines = ["📢 **LATEST POSTS & SPONSORED ADS**\n"]
  for p in posts:
    tag = "SPONSORED" if p["kind"] == "ad" else "POST"
    lines.append(f"• `[{tag}]` **{p['title']}**\n  _{p.get('body', '')[:80]}_ {p.get('cta_url', '')}")
  await update.message.reply_text(
      "\n".join(lines),
      reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🌐 View Media in 3D App", web_app=WebAppInfo(url=WEB_APP_URL))]]),
      parse_mode="Markdown",
      disable_web_page_preview=True,
  )


async def studio_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  await update.message.reply_text(
      "🌐 **REELTUBE BY SHIVAM — 3D WEBSITE & STUDIO**\n\n"
      f"🔗 **Website Link:** {WEB_APP_URL}\n\n"
      "Tap below to launch the **full 3D Website** right inside Telegram OR open it in your browser (Downloader, Promo Video, 17-Tool PDF Merger, Word↔PDF & Media Studio)!",
      reply_markup=InlineKeyboardMarkup([
          [InlineKeyboardButton("🚀 Open 3D Website Inside Bot", web_app=WebAppInfo(url=WEB_APP_URL))],
          [InlineKeyboardButton("🌐 Visit Website in Browser", url=WEB_APP_URL)],
      ]),
      parse_mode="Markdown",
  )


async def pdf_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  files = context.user_data.get("pdf_files", [])
  await update.message.reply_text(
      "📄 **PDF & WORD STUDIO — BY SHIVAM YADAV**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"📂 Queued Files: `{len(files)}`\n\n"
      "1️⃣ Send one or more **PDF files**, **Word (.docx)** files, or **Images (JPG/PNG)** right here.\n"
      "2️⃣ Tap any tool button below to Merge (Sequential or Back-to-Back), Convert Word↔PDF, Compress, Rotate, Watermark, Page Numbers, or Split!\n\n"
      "💡 *Tip: For advanced page deletion, custom reorder (`3,1,2`), password lock/unlock, & metadata editing, use our Web PDF Studio.*",
      reply_markup=get_pdf_studio_keyboard(len(files)),
      parse_mode="Markdown",
  )


async def developer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  await update.message.reply_text(
      get_developer_profile_text(),
      reply_markup=get_developer_profile_keyboard(),
      parse_mode="Markdown",
      disable_web_page_preview=True,
  )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  await update.message.reply_text(
      get_help_guide_text(),
      reply_markup=get_help_keyboard(),
      parse_mode="Markdown",
  )


async def mydata_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  data = db.get_user_stored_data(user.id)
  u = data["user"] or {}
  consent = "Subscribed" if u.get("unsubscribed", 0) == 0 else "Unsubscribed"
  text = (
      "🔒 **YOUR STORED BOT DATA**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"🆔 **User ID:** `{user.id}`\n"
      f"👤 **Username:** `@{user.username or 'None'}`\n"
      f"📅 **Registered:** `{u.get('joined_date', '-')}`\n"
      f"🛡️ **Membership Status:** `{u.get('membership_status', 'unknown')}`\n"
      f"📢 **Announcements:** `{consent}`\n"
      f"📥 **Logged Downloads:** `{data['download_count']}`\n"
      f"📜 **Logged Bot Events:** `{data['activity_count']}`\n\n"
      "_We only store internal bot interactions for security and service reliability._"
  )
  await update.message.reply_text(text, parse_mode="Markdown")


async def unsubscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  db.set_broadcast_consent(user.id, False)
  db.log_activity(user.id, user.username, "UNSUBSCRIBE", status="ok")
  await update.message.reply_text(
      "🔕 **Unsubscribed.** You will no longer receive broadcast announcements. "
      "Send `/subscribe` anytime to re-enable.",
      parse_mode="Markdown",
  )


async def subscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  db.set_broadcast_consent(user.id, True)
  db.log_activity(user.id, user.username, "SUBSCRIBE", status="ok")
  await update.message.reply_text(
      "🔔 **Subscribed!** You will now receive bot announcements.",
      parse_mode="Markdown",
  )


def get_audio_quality_keyboard(current_profile: str = "hd"):
  def _mark(key: str, label: str) -> str:
    return f"✅ {label}" if current_profile == key else label

  return InlineKeyboardMarkup([
      [InlineKeyboardButton(_mark("hd", "⚡ Balanced HD (256kbps AAC / 48kHz)"), callback_data="set_audio_prof:hd")],
      [InlineKeyboardButton(_mark("ultra", "🔥 Ultra HQ (320kbps AAC / 48kHz)"), callback_data="set_audio_prof:ultra")],
      [InlineKeyboardButton(_mark("voice_boost", "🎙️ Voice Boost (Clear Dialogue + Loudnorm)"), callback_data="set_audio_prof:voice_boost")],
      [InlineKeyboardButton(_mark("audio_mp3", "🎵 Audio-Only MP3 (320kbps)"), callback_data="set_audio_prof:audio_mp3")],
      [InlineKeyboardButton("🔙 Main Menu", callback_data="back_to_start")],
  ])


async def abhistudio_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  if user:
    db.log_activity(user.id, user.username, "ABHI_STUDIO_OPENED", status="ok")
  await update.message.reply_text(
      "📸 **ABHI PHOTO STUDIO — CINEMATIC PHOTOGRAPHY**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "Luxury Weddings, Candid Pre-Weddings, Editorial Portraits & 4K Cinema Films.\n\n"
      f"🔗 **Direct Website Link:** {ABHI_STUDIO_URL}\n"
      "Tap below to launch **Abhi Photo Studio** right inside Telegram:",
      reply_markup=InlineKeyboardMarkup([
          [InlineKeyboardButton("📸 Open Abhi Studio Inside Bot", web_app=WebAppInfo(url=ABHI_STUDIO_URL))],
          [InlineKeyboardButton("🌐 Open in Browser", url=ABHI_STUDIO_URL)],
          [InlineKeyboardButton("💬 Book / Contact @developershivvam", url="https://t.me/developershivvam")],
      ]),
      parse_mode="Markdown",
  )


async def quality_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  cur = context.user_data.get("audio_profile", "hd")
  await update.message.reply_text(
      "🎧 **AUDIO & VIDEO QUALITY SETTINGS**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"Current Mode: `{cur}`\n\n"
      "• **⚡ Balanced HD:** 256kbps stereo AAC @ 48kHz (`aresample=async=1` sync)\n"
      "• **🔥 Ultra HQ:** 320kbps studio AAC @ 48kHz (forces clean re-encode)\n"
      "• **🎙️ Voice Boost:** High-pass filter + EBU R128 `loudnorm` so quiet voices & music are crystal clear\n"
      "• **🎵 Audio-Only MP3:** Extracts pure MP3 audio directly from any link",
      reply_markup=get_audio_quality_keyboard(cur),
      parse_mode="Markdown",
  )


def get_cyber_toolkit_keyboard():
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton("🔗 URL Safety & SSRF Scan", callback_data="cyber_tool:url"),
          InlineKeyboardButton("🔑 Password Strength", callback_data="cyber_tool:password"),
      ],
      [
          InlineKeyboardButton("🔐 Hash Generator (File/Text)", callback_data="cyber_tool:hash"),
          InlineKeyboardButton("📧 Email SPF/DMARC Check", callback_data="cyber_tool:email"),
      ],
      [
          InlineKeyboardButton("🌐 Domain/SSL Recon", callback_data="cyber_tool:domain"),
          InlineKeyboardButton("🧹 Metadata Forensics", callback_data="cyber_tool:meta"),
      ],
      [InlineKeyboardButton("🔙 Main Menu", callback_data="back_to_start")],
  ])


async def cyber_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  if user:
    db.log_activity(user.id, user.username, "CYBER_TOOLKIT_OPENED", status="ok")
  await update.message.reply_text(
      "🛡️ **CYBER SECURITY & SOC TOOLKIT**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "Defensive security utilities built for **SOC triage, link safety & forensics**:\n\n"
      "• **🔗 URL Safety & SSRF Scan:** Checks private IP/SSRF, phishing tricks, HTTP security headers & TLS cert\n"
      "• **🔑 Password Strength:** Calculates entropy (bits) & auto-deletes your message for privacy\n"
      "• **🔐 Hash Generator:** Computes MD5, SHA-1, SHA-256 & SHA-512 for any text or uploaded file\n"
      "• **📧 Email SPF/DMARC Check:** Detects disposable domains & checks MX / SPF / DMARC DNS records\n"
      "• **🌐 Domain/SSL Recon:** Passive public IP, PTR & SSL certificate inspection\n"
      "• **🧹 Metadata Forensics:** Send any video/photo to inspect embedded EXIF/FFprobe/GPS tags",
      reply_markup=get_cyber_toolkit_keyboard(),
      parse_mode="Markdown",
  )


async def _handle_cyber_state_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
  state = context.user_data.get("cyber_state")
  if not state or not update.message:
    return False
  user = update.effective_user

  if state == "awaiting_hash" and (update.message.document or update.message.photo or update.message.video):
    doc_obj = update.message.document or (update.message.photo[-1] if update.message.photo else update.message.video)
    fname = getattr(doc_obj, "file_name", None) or ("photo.jpg" if update.message.photo else "media.bin")
    if getattr(doc_obj, "file_size", 0) > 20 * 1024 * 1024:
      await update.message.reply_text("❌ File too large for bot hashing (max 20 MB).")
      return True
    tg_file = await context.bot.get_file(doc_obj.file_id)
    bio = io.BytesIO()
    await tg_file.download_to_memory(out=bio)
    res = compute_hashes_bytes(bio.getvalue())
    context.user_data.pop("cyber_state", None)
    if user:
      db.log_activity(user.id, user.username, "CYBER_FILE_HASH", file_name=fname[:80], status="ok")
    await update.message.reply_text(
        f"🔐 **FILE HASH REPORT**\n"
        f"📁 **File:** `{fname}` ({res['size_bytes']} bytes)\n"
        f"• **MD5:** `{res['md5']}`\n"
        f"• **SHA-1:** `{res['sha1']}`\n"
        f"• **SHA-256:** `{res['sha256']}`\n"
        f"• **SHA-512:** `{res['sha512'][:64]}...`",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  if not update.message.text:
    return False
  text = update.message.text.strip()
  if text.lower() in {"cancel", "/cancel"}:
    context.user_data.pop("cyber_state", None)
    await update.message.reply_text("❌ Cyber tool cancelled.", reply_markup=get_cyber_toolkit_keyboard())
    return True

  if state == "awaiting_url":
    context.user_data.pop("cyber_state", None)
    res = await asyncio.to_thread(scan_url_security, text)
    if user:
      db.log_activity(user.id, user.username, "CYBER_URL_SCAN", file_name=text[:100], status=res["verdict"])
    if not res["safe_to_fetch"]:
      await update.message.reply_text(
          f"🚨 **URL BLOCKED ({res['verdict']})**\n"
          f"🔗 **Input:** `{res['url']}`\n"
          f"🛡️ **Reason:** {res['reason']}",
          reply_markup=get_cyber_toolkit_keyboard(),
          parse_mode="Markdown",
      )
      return True
    tls = res.get("tls", {})
    tls_line = (
        f"✅ Valid (`{tls.get('protocol')}`, expires in `{tls.get('days_remaining')}` days, Issuer: `{tls.get('issuer')}`)"
        if tls.get("available")
        else f"⚠️ {tls.get('error', 'No HTTPS / TLS')}"
    )
    hdr_ok = ", ".join(res["headers_found"].keys()) or "None"
    hdr_miss = ", ".join(res["missing_headers"]) or "None"
    warn_txt = "\n".join(f"⚠️ {w}" for w in res["warnings"]) or "✅ No phishing/URL tricks detected"
    await update.message.reply_text(
        f"🔗 **URL SECURITY SCAN REPORT**\n"
        f"• **Verdict:** `{res['verdict']}`\n"
        f"• **Host:** `{res['host']}` (`{', '.join(res['resolved_ips']) or 'DNS N/A'}`)\n"
        f"• **HTTP Status:** `{res['http_status'] or res['fetch_error'] or 'N/A'}`\n"
        f"• **TLS/SSL:** {tls_line}\n"
        f"• **Security Headers Present:** `{hdr_ok}`\n"
        f"• **Missing Headers:** `{hdr_miss}`\n\n"
        f"{warn_txt}",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  if state == "awaiting_password":
    context.user_data.pop("cyber_state", None)
    try:
      await update.message.delete()
    except Exception:
      pass
    res = analyze_password_strength(text)
    if user:
      db.log_activity(user.id, user.username, "CYBER_PASS_CHECK", status=res["rating"])
    issues_txt = "\n".join(f"• {i}" for i in res["issues"]) or "✅ No major weaknesses found!"
    await update.message.reply_text(
        f"🔑 **PASSWORD STRENGTH REPORT**\n"
        f"_(Your password message was deleted for privacy & never stored)_\n\n"
        f"• **Rating:** {res['rating']}\n"
        f"• **Length:** `{res['length']}` chars\n"
        f"• **Entropy:** `{res['entropy_bits']} bits`\n"
        f"• **Est. Crack Time:** `{res['crack_time']}`\n\n"
        f"**Recommendations:**\n{issues_txt}",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  if state == "awaiting_hash":
    context.user_data.pop("cyber_state", None)
    res = compute_hashes_text(text)
    if user:
      db.log_activity(user.id, user.username, "CYBER_TEXT_HASH", status="ok")
    await update.message.reply_text(
        f"🔐 **TEXT HASH REPORT** ({res['size_bytes']} bytes)\n"
        f"• **MD5:** `{res['md5']}`\n"
        f"• **SHA-1:** `{res['sha1']}`\n"
        f"• **SHA-256:** `{res['sha256']}`\n"
        f"• **SHA-512:** `{res['sha512'][:64]}...`",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  if state == "awaiting_email":
    context.user_data.pop("cyber_state", None)
    res = await asyncio.to_thread(inspect_email_security, text)
    if user:
      db.log_activity(user.id, user.username, "CYBER_EMAIL_CHECK", file_name=res["domain"][:80], status=res["risk"])
    await update.message.reply_text(
        f"📧 **EMAIL SECURITY & PHISHING CHECK**\n"
        f"• **Domain:** `{res['domain'] or 'Invalid'}`\n"
        f"• **Risk Level:** {res['risk']}\n"
        f"• **Syntax Valid:** `{'YES' if res['syntax_valid'] else 'NO'}`\n"
        f"• **Disposable Provider:** `{'YES ⚠️' if res['is_disposable'] else 'NO ✅'}`\n"
        f"• **MX Record:** `{'FOUND ✅' if res['has_mx'] else 'MISSING ❌'}`\n"
        f"• **SPF (`v=spf1`):** `{'FOUND ✅' if res['has_spf'] else 'MISSING ⚠️'}`\n"
        f"• **DMARC (`v=DMARC1`):** `{'FOUND ✅' if res['has_dmarc'] else 'MISSING ⚠️'}`",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  if state == "awaiting_domain":
    context.user_data.pop("cyber_state", None)
    res = await asyncio.to_thread(passive_domain_recon, text)
    if user:
      db.log_activity(user.id, user.username, "CYBER_DOMAIN_RECON", file_name=text[:80], status="ok" if res["ok"] else "blocked")
    if not res["ok"]:
      await update.message.reply_text(
          f"🚨 **Recon Blocked / Failed:** {res['error']}",
          reply_markup=get_cyber_toolkit_keyboard(),
          parse_mode="Markdown",
      )
      return True
    tls = res.get("tls", {})
    tls_txt = (
        f"CN=`{tls.get('common_name')}` | Issuer=`{tls.get('issuer')}` | Days Left=`{tls.get('days_remaining')}` | SANs=`{tls.get('san_count')}`"
        if tls.get("available")
        else f"Unavailable ({tls.get('error', 'No TLS')})"
    )
    await update.message.reply_text(
        f"🌐 **PASSIVE DOMAIN / IP RECON**\n"
        f"• **Target:** `{res['target']}`\n"
        f"• **Resolved IPs:** `{', '.join(res['ips'])}`\n"
        f"• **Reverse DNS (PTR):** `{res['reverse_dns']}`\n"
        f"• **SSL Certificate:** {tls_txt}",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return True

  return False


# --- ADMIN PORTAL & SECURITY DASHBOARD BUILDERS ---
def get_admin_portal_text() -> str:
  stats = db.get_stats()
  fj_on = "🟢 Enabled" if db.get_setting("force_join_enabled", "1") == "1" else "🔴 Disabled"
  live_on = "🟢 ON" if db.get_setting("live_notifications", "1") == "1" else "🔴 OFF"
  return (
      "🎛️ **ADMIN CONTROL PORTAL**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"👑 **Owner ID:** `{OWNER_ID}`\n"
      f"👥 **Users:** `{stats['total_users']}` (Subscribed: `{stats['subscribed_users']}`)\n"
      f"📥 **Downloads:** `{stats['total_downloads']}` (Today: `{stats['today_downloads']}`)\n"
      f"🔒 **Force Join:** `{fj_on}` | 🔔 **Alerts:** `{live_on}`\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"⚡ _Powered by {BRAND_NAME}_"
  )


def get_admin_portal_keyboard() -> InlineKeyboardMarkup:
  return InlineKeyboardMarkup([
      [InlineKeyboardButton("📢 BROADCAST MESSAGE", callback_data="admin_broadcast")],
      [
          InlineKeyboardButton("👥 Total Users", callback_data="admin_users"),
          InlineKeyboardButton("🔒 Force Join Settings", callback_data="admin_forcejoin"),
      ],
      [
          InlineKeyboardButton("📊 Statistics", callback_data="admin_stats"),
          InlineKeyboardButton("📜 Broadcast History", callback_data="admin_bhistory"),
      ],
      [
          InlineKeyboardButton("⚙️ Bot Settings", callback_data="admin_settings"),
          InlineKeyboardButton("🛡️ Security Monitoring", callback_data="sec_dashboard"),
      ],
      [InlineKeyboardButton("🚀 Host Websites & Bots", callback_data="admin_deploy_hub")],
      [
          InlineKeyboardButton("🍪 Cookies", callback_data="admin_cookie"),
          InlineKeyboardButton("🔄 Refresh", callback_data="admin_refresh"),
      ],
  ])


def get_security_dashboard_text() -> str:
  stats = db.get_stats()
  live_on = "🟢 ON" if db.get_setting("live_notifications", "1") == "1" else "🔴 OFF"
  rate = db.get_setting("notify_rate_limit_sec", "10")
  ret = db.get_setting("log_retention_days", "30")
  return (
      "🛡️ **SECURITY & ACTIVITY MONITORING**\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      f"📜 **Logged Events:** `{stats['total_events']}`\n"
      f"🔔 **Live Notifications:** `{live_on}` (Cooldown: `{rate}s`)\n"
      f"🗄️ **Log Retention:** `{ret} days`\n"
      "━━━━━━━━━━━━━━━━━━━━\n"
      "Select a monitoring view below:"
  )


def get_security_dashboard_keyboard() -> InlineKeyboardMarkup:
  return InlineKeyboardMarkup([
      [
          InlineKeyboardButton("📊 User Activity", callback_data="sec_users"),
          InlineKeyboardButton("📥 Download Activity", callback_data="sec_downloads"),
      ],
      [
          InlineKeyboardButton("⚡ Web & Resume Deeds", callback_data="sec_deeds"),
          InlineKeyboardButton("🌐 Web Visitors & IPs", callback_data="sec_visitors"),
      ],
      [
          InlineKeyboardButton("🔔 Live Notifications", callback_data="sec_notify_toggle"),
          InlineKeyboardButton("🛡️ Security Events", callback_data="sec_events"),
      ],
      [
          InlineKeyboardButton("🔎 Search User", callback_data="sec_search_prompt"),
          InlineKeyboardButton("📜 Activity History", callback_data="sec_history"),
      ],
      [InlineKeyboardButton("📋 Metadata Reports", callback_data="sec_metadata")],
      [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")],
  ])


def _require_admin(user) -> bool:
  return _is_admin(user)


async def admin_portal(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    if user:
      db.log_activity(user.id, user.username, "UNAUTHORIZED_ADMIN", status="denied")
      await notify_admin(context, user, "UNAUTHORIZED_ADMIN", status="denied")
    await update.message.reply_text("⛔ You are not authorized to use the admin portal.")
    return
  context.user_data.pop("admin_state", None)
  await update.message.reply_text(
      get_admin_portal_text(),
      reply_markup=get_admin_portal_keyboard(),
      parse_mode="Markdown",
  )


# --- BROADCAST WORKFLOW ---
async def run_broadcast_delivery(
    context: ContextTypes.DEFAULT_TYPE,
    admin_id: int,
    status_chat_id: int,
    status_msg_id: int,
    source_msg,
    raw_text: str | None,
):
  """Sends broadcast to subscribed users with RetryAfter handling & deduplication."""
  recipients = list(dict.fromkeys(db.get_subscribed_user_ids()))
  total = len(recipients)
  ACTIVE_BROADCAST_CANCEL[admin_id] = False
  successful = 0
  failed = 0
  blocked = 0
  cancelled = False

  msg_type = "text"
  preview = raw_text or ""
  if source_msg:
    if source_msg.photo:
      msg_type = "photo"
    elif source_msg.video:
      msg_type = "video"
    elif source_msg.document:
      msg_type = "document"
    elif source_msg.audio:
      msg_type = "audio"
    preview = source_msg.caption or source_msg.text or f"[{msg_type}]"

  for uid in recipients:
    if ACTIVE_BROADCAST_CANCEL.get(admin_id):
      cancelled = True
      break
    for attempt in range(2):
      try:
        if source_msg:
          await source_msg.copy(chat_id=uid)
        else:
          await context.bot.send_message(
              chat_id=uid,
              text=f"📢 **Admin Announcement:**\n\n{raw_text}",
              parse_mode="Markdown",
          )
        successful += 1
        await asyncio.sleep(0.05)
        break
      except RetryAfter as ra:
        await asyncio.sleep(float(ra.retry_after) + 0.5)
      except Forbidden:
        blocked += 1
        db.set_broadcast_consent(uid, False)
        break
      except TelegramError:
        failed += 1
        break

  status_label = "cancelled" if cancelled else "completed"
  db.record_broadcast(
      admin_id, msg_type, preview, total, successful, failed, blocked, status_label
  )
  report = (
      f"📢 **BROADCAST {'CANCELLED' if cancelled else 'COMPLETED'}**\n\n"
      f"👥 **Total Recipients:** `{total}`\n"
      f"✅ **Successful:** `{successful}`\n"
      f"❌ **Failed:** `{failed}`\n"
      f"🚫 **Blocked:** `{blocked}`"
  )
  await context.bot.edit_message_text(
      chat_id=status_chat_id,
      message_id=status_msg_id,
      text=report,
      parse_mode="Markdown",
  )


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return

  reply_msg = update.message.reply_to_message
  text_to_send = " ".join(context.args) if context.args else None
  if not reply_msg and not text_to_send:
    context.user_data["admin_state"] = "awaiting_broadcast"
    await update.message.reply_text(
        "📢 **Send Broadcast Message**\n\n"
        "Send any text, photo, video, document, or audio (with captions/formatting). "
        "You will see a preview before sending.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("❌ Cancel", callback_data="bc_cancel")]
        ]),
        parse_mode="Markdown",
    )
    return

  recipients = db.get_subscribed_user_ids()
  status = await update.message.reply_text(
      f"🚀 **Broadcasting to {len(recipients)} subscribed users...**",
      reply_markup=InlineKeyboardMarkup([
          [InlineKeyboardButton("🛑 Cancel Broadcast", callback_data="bc_stop")]
      ]),
      parse_mode="Markdown",
  )
  await run_broadcast_delivery(
      context, user.id, update.effective_chat.id, status.message_id, reply_msg, text_to_send
  )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return
  s = db.get_stats()
  await update.message.reply_text(
      f"📊 **Bot Statistics**\n\n"
      f"👥 **Total Users:** `{s['total_users']}`\n"
      f"📢 **Subscribed Users:** `{s['subscribed_users']}`\n"
      f"📥 **Total Downloads:** `{s['total_downloads']}`\n"
      f"📅 **Downloads Today:** `{s['today_downloads']}`\n"
      f"📜 **Logged Events:** `{s['total_events']}`",
      parse_mode="Markdown",
  )


async def recent_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return
  recent = db.get_recent_downloads(limit=8)
  if not recent:
    await update.message.reply_text("📭 No download activity recorded yet.")
    return
  msg = "🕵️‍♂️ **Recent Downloads:**\n\n"
  for r in recent:
    tag = f"@{r['username']}" if r["username"] else r["first_name"]
    msg += (
        f"• **{tag}** (`{r['user_id']}`)\n"
        f"  🎬 `{(r['video_title'] or 'Video')[:45]}`\n"
        f"  ⏰ `{r['download_date']}`\n\n"
    )
  await update.message.reply_text(msg, parse_mode="Markdown")


def _tg_owner_key(user) -> str:
  return "admin" if _is_admin(user) else f"tg:{user.id}"


def _can_manage_project(user, proj: dict) -> bool:
  if not user or not proj:
    return False
  return _is_admin(user) or proj.get("owner_id") == _tg_owner_key(user)


def get_deploy_hub_text(viewer=None) -> str:
  projs = db.list_deployed_projects()
  is_adm = _is_admin(viewer)
  owner = _tg_owner_key(viewer) if viewer else ""
  visible = [
      p for p in projs
      if p["kind"] == "site" or is_adm or (owner and p.get("owner_id") == owner)
  ]
  lines = [
      "🚀 **WEBSITE & BOT DEPLOY HUB (SYNCED WITH WEB)**",
      "━━━━━━━━━━━━━━━━━━━━",
      f"📦 **Live Hosted Projects:** `{len(visible)}`",
      "• **🌐 Website Deploy:** Send any `.zip` or `.html` package -> get an instant **Live URL**.",
      "• **🤖 Bot Deploy:** Send `BOT_TOKEN` + `.zip`/`.py` -> your Telegram bot goes **LIVE**!\n",
  ]
  for pr in visible[:8]:
    st = get_bot_live_status(pr["id"]) if pr["kind"] == "bot" else "live"
    safe_nm = str(pr["name"]).replace("_", "-")
    if pr["kind"] == "site":
      lines.append(f"• 🌐 **{safe_nm}** (`{st}`) -> https://reels-bot-production-7f787b35.up.railway.app/sites/{pr['slug']}/")
    else:
      buname = f" (`@{pr['bot_username']}`)" if pr.get("bot_username") else ""
      lines.append(f"• 🤖 **{safe_nm}**{buname} (`{st}`, PID `{pr.get('pid', 0)}`)")
  return "\n".join(lines)[:3900]


def get_deploy_hub_keyboard(viewer=None) -> InlineKeyboardMarkup:
  is_adm = _is_admin(viewer)
  owner = _tg_owner_key(viewer) if viewer else ""
  rows = [
      [
          InlineKeyboardButton("🌐 Deploy Website (ZIP/HTML)", callback_data="hub_host_site"),
          InlineKeyboardButton("🤖 Deploy Bot (Token+ZIP)", callback_data="hub_host_bot"),
      ]
  ]
  for pr in db.list_deployed_projects()[:6]:
    pid = pr["id"]
    nm = (pr["name"] or pid)[:14]
    can_manage = is_adm or (owner and pr.get("owner_id") == owner)
    if pr["kind"] == "bot":
      if not can_manage:
        continue
      bot_row = [
          InlineKeyboardButton(f"🔄 {nm}", callback_data=f"hub_bot_restart:{pid}"),
          InlineKeyboardButton("🛑 Stop", callback_data=f"hub_bot_stop:{pid}"),
          InlineKeyboardButton("📜 Logs", callback_data=f"hub_bot_logs:{pid}"),
          InlineKeyboardButton("🗑️", callback_data=f"hub_proj_del:{pid}"),
      ]
      rows.append(bot_row)
    else:
      site_row = [
          InlineKeyboardButton(f"🌐 Open {nm}", url=f"https://reels-bot-production-7f787b35.up.railway.app/sites/{pr['slug']}/"),
      ]
      if can_manage and pid != "site_reel-downloader-by-shivam":
        site_row.append(InlineKeyboardButton(f"🗑️ Del", callback_data=f"hub_proj_del:{pid}"))
      rows.append(site_row)
  rows.append([InlineKeyboardButton("🚀 Open 3D Studio Deploy Hub", web_app=WebAppInfo(url=WEB_APP_URL))])
  if is_adm:
    rows.append([InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")])
  else:
    rows.append([InlineKeyboardButton("🏠 Main Menu", callback_data="check_sub")])
  return InlineKeyboardMarkup(rows)


async def deploy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  context.user_data.pop("deploy_state", None)
  context.user_data.pop("admin_state", None)
  await update.message.reply_text(
      get_deploy_hub_text(user),
      reply_markup=get_deploy_hub_keyboard(user),
      parse_mode="Markdown",
      disable_web_page_preview=True,
  )


async def deploysite_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  if not context.args:
    context.user_data["deploy_state"] = "hub_site_name"
    await update.message.reply_text(
        "🌐 **DEPLOY WEBSITE (ZIP / HTML -> LIVE LINK)**\n\n"
        "Send your website **project name/slug** (e.g. `my-portfolio`), OR send your **`.zip` / `.html` file right now** to deploy in 1 step!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
        parse_mode="Markdown",
    )
    return
  context.user_data["hub_site_name"] = " ".join(context.args).strip()
  context.user_data["deploy_state"] = "hub_site_file"
  await update.message.reply_text(
      f"📂 Now send the website **`.zip` archive**, **`.html` file**, or paste raw HTML for **`{context.user_data['hub_site_name']}`**:",
      reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
      parse_mode="Markdown",
  )


async def deploybot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not await check_membership(update, context):
    return
  user = update.effective_user
  if not context.args:
    context.user_data["deploy_state"] = "hub_bot_token"
    await update.message.reply_text(
        "🤖 **DEPLOY TELEGRAM BOT (BOT TOKEN + ZIP)**\n\n"
        "Send `<BOT_TOKEN>` or `<BotName> <BOT_TOKEN>` right now — OR upload your `.zip`/`.py` file with the `BOT_TOKEN` in the file caption!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
        parse_mode="Markdown",
    )
    return
  if len(context.args) == 1:
    btok = context.args[0].strip()
    bname = ""
  else:
    bname = context.args[0].strip()
    btok = context.args[1].strip()
  import uuid
  pid_id = f"bot_{uuid.uuid4().hex[:8]}"
  bots_root = os.path.join(BASE_DIR, "hosted_bots")
  os.makedirs(bots_root, exist_ok=True)
  try:
    meta = verify_telegram_bot_token(btok)
    final_name = bname or (f"@{meta['username']}" if meta.get("username") else "") or (meta.get("first_name") or "HostedBot")
    info = prepare_python_bot(bots_root, pid_id, final_name, btok)
    os_pid = start_bot_process(pid_id, info["bot_dir"], info["entry_file"], btok, final_name)
    db.save_deployed_project(
        pid_id, "bot", final_name, info["slug"], info["bot_dir"], info["entry_file"],
        btok, "running", os_pid, owner_id=_tg_owner_key(user), bot_username=meta.get("username") or "",
    )
    context.user_data["hub_bot_meta"] = {"id": pid_id, "name": final_name, "token": btok, "username": meta.get("username") or ""}
    context.user_data["deploy_state"] = "hub_bot_code"
    bot_link = f"\n🔗 **Live Bot:** https://t.me/{meta['username']}" if meta.get("username") else ""
    extra = "\n\n📦 **Step 2 (Optional):** Send your bot **`.zip` or `.py`** file now to run your custom bot code!" if _is_admin(user) else ""
    await update.message.reply_text(
        f"✅ **Bot '{final_name}' is LIVE!**{bot_link}\n• PID: `{os_pid}`\n• Status: `running`{extra}",
        reply_markup=get_deploy_hub_keyboard(user),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
  except Exception as e:
    await update.message.reply_text(f"❌ Deploy failed: `{str(e)[:180]}`", parse_mode="Markdown")


async def setcookie_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return
  if not context.args:
    await update.message.reply_text(
        "🍪 Usage: `/setcookie <ndus_cookie>`", parse_mode="Markdown"
    )
    return
  with open(TERABOX_COOKIE_PATH, "w", encoding="utf-8") as f:
    f.write(" ".join(context.args))
  await update.message.reply_text("✅ **TeraBox cookie saved!**", parse_mode="Markdown")


async def setytcookies_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return
  reply_msg = update.message.reply_to_message
  if not reply_msg or not reply_msg.document:
    await update.message.reply_text(
        "🍪 Send your `cookies.txt` file, then reply to it with `/setytcookies`.",
        parse_mode="Markdown",
    )
    return
  tg_file = await reply_msg.document.get_file()
  await tg_file.download_to_drive(os.path.join(BASE_DIR, "cookies.txt"))
  await update.message.reply_text("✅ **`cookies.txt` saved!**", parse_mode="Markdown")


async def setigcookies_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
  user = update.effective_user
  if not _require_admin(user):
    await update.message.reply_text("⛔ You are not authorized to use admin commands.")
    return
  reply_msg = update.message.reply_to_message
  if not reply_msg or not reply_msg.document:
    await update.message.reply_text(
        "🍪 Send your Instagram `ig_cookies.txt` file, then reply to it with `/setigcookies`.",
        parse_mode="Markdown",
    )
    return
  tg_file = await reply_msg.document.get_file()
  await tg_file.download_to_drive(os.path.join(BASE_DIR, "ig_cookies.txt"))
  await update.message.reply_text("✅ **Instagram `ig_cookies.txt` saved!**", parse_mode="Markdown")


# --- CALLBACK HANDLERS ---
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
  query = update.callback_query
  await query.answer()
  user = update.effective_user
  data = query.data

  if user:
    db.track_user(user.id, user.username, user.first_name)
    db.log_activity(user.id, user.username, "BUTTON_CLICK", metadata=data)

  # Public / User Callbacks
  if data == "check_sub":
    if await check_membership(update, context):
      db.log_activity(user.id, user.username, "COMMUNITY_JOINED", status="verified")
      await notify_admin(context, user, "COMMUNITY_JOINED", status="verified")
      first_name = (user.first_name if user else None) or "Friend"
      invite_link = db.get_setting("invite_link", INVITE_LINK)
      keyboard = InlineKeyboardMarkup([
          [
              InlineKeyboardButton("🚀 Open 3D Studio (In Bot)", web_app=WebAppInfo(url=WEB_APP_URL)),
              InlineKeyboardButton("🌐 Visit Website", url=WEB_APP_URL),
          ],
          [
              InlineKeyboardButton("🌐 Deploy Website (ZIP)", callback_data="hub_host_site"),
              InlineKeyboardButton("🤖 Deploy Bot (Token+ZIP)", callback_data="hub_host_bot"),
          ],
          [
              InlineKeyboardButton("🚀 Deploy Hub", callback_data="admin_deploy_hub"),
              InlineKeyboardButton("📄 PDF Studio", callback_data="pdf_studio"),
          ],
          [
              InlineKeyboardButton("👨‍💻 Developer Skills", callback_data="about_dev"),
              InlineKeyboardButton("❓ Help Manual", callback_data="show_help"),
          ],
          [
              InlineKeyboardButton("✨ Web Features", callback_data="web_features"),
              InlineKeyboardButton("🔒 My Data & Privacy", callback_data="my_data"),
          ],
          [
              InlineKeyboardButton("ℹ️ About Bot", callback_data="about_bot"),
              InlineKeyboardButton("📢 Official Channel", url=invite_link),
          ],
      ])
      await query.message.edit_text(
          f"✅ **Verification Successful, {first_name}!**\n\n"
          f"🌐 **Live Website:** {WEB_APP_URL}\n\n"
          "🎉 You now have **full access** to **ReelTube by Shivam** (Reel Downloader & PDF Studio):\n\n"
          "• **📥 Paste Any Link Now:** YouTube (Videos & Shorts), Instagram Reels/Posts, TikTok, Facebook, X/Twitter, Pinterest, Reddit, Vimeo, TeraBox & direct `.mp4`\n"
          "• **🌐 Website & Bot Deploy Hub (`/deploy`):** Import `.zip` website for instant Live URL, or `BOT_TOKEN` + `.zip` to run a Live Bot!\n"
          "• **📄 PDF & Word Studio (`/pdf`):** Merge PDFs, Back-to-Back Merge, Word↔PDF, Split, Rotate, Watermark & Protect\n"
          "• **👨‍💻 Developer Skills (`/developer`):** Technical & cybersecurity skills of SHIVAM YADAV\n\n"
          "👇 **Send any video link right here to download**, or tap a button below!",
          reply_markup=keyboard,
          parse_mode="Markdown",
      )
    return

  if data == "about_dev":
    if not await check_membership(update, context):
      return
    await query.message.reply_text(
        get_developer_profile_text(),
        reply_markup=get_developer_profile_keyboard(),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    return

  if data == "dev_unlock_prompt":
    if not await check_membership(update, context):
      return
    context.user_data.pop("pending_dev_pdf", None)
    context.user_data["deploy_state"] = "dev_unlock_password"
    await query.message.reply_text(
        "🔐 **Protected Developer Details**\n\nSend the developer password to unlock private details & Resume PDF downloads:",
        parse_mode="Markdown",
    )
    return

  if data in ("dev_pdf_locked", "dev_pdf_ats"):
    if not await check_membership(update, context):
      return
    mode = "locked" if data == "dev_pdf_locked" else "ats"
    if context.user_data.get("dev_unlocked"):
      expected_pw = os.environ.get("ADMIN_WEB_PASSWORD", "shivam@2007")
      await _send_developer_resume_pdf(query.message, mode, expected_pw)
      db.log_activity(user.id, user.username, "BOT_DEV_PDF_DOWNLOADED", file_type="pdf", status="ok", metadata=f"mode={mode}")
    else:
      context.user_data["pending_dev_pdf"] = mode
      context.user_data["deploy_state"] = "dev_unlock_password"
      await query.message.reply_text(
          "🔐 **Protected Resume PDF**\n\nSend the developer password to generate & download your Resume PDF:",
          parse_mode="Markdown",
      )
    return

  # --- SYNCED PUBLIC / MEMBER DEPLOY HUB CALLBACKS ---
  if data == "admin_deploy_hub":
    if not await check_membership(update, context):
      return
    context.user_data.pop("deploy_state", None)
    context.user_data.pop("admin_state", None)
    await query.message.edit_text(
        get_deploy_hub_text(user),
        reply_markup=get_deploy_hub_keyboard(user),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    return

  if data == "hub_host_site":
    if not await check_membership(update, context):
      return
    context.user_data["deploy_state"] = "hub_site_name"
    await query.message.reply_text(
        "🌐 **DEPLOY WEBSITE (IMPORT ZIP / HTML -> LIVE LINK)**\n\n"
        "• **1-Step Quick Deploy:** Upload your website **`.zip` archive** or **`.html` file** right now!\n"
        "• **Or Step-by-Step:** First send a custom project name/slug (e.g. `my-portfolio`), then upload your `.zip`.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
        parse_mode="Markdown",
    )
    return

  if data == "hub_host_bot":
    if not await check_membership(update, context):
      return
    context.user_data["deploy_state"] = "hub_bot_token"
    await query.message.reply_text(
        "🤖 **DEPLOY TELEGRAM BOT (BOT TOKEN + ZIP -> LIVE BOT)**\n\n"
        "Send your **`BOT_TOKEN`** (e.g. `123456:ABC...` or `MyBot 123456:ABC...`) right now!\n"
        "💡 *Tip:* You can also upload your bot `.zip`/`.py` with the `BOT_TOKEN` in the caption, or upload the `.zip` right after sending the token.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
        parse_mode="Markdown",
    )
    return

  if data.startswith("hub_bot_restart:"):
    if not await check_membership(update, context):
      return
    pid = data.split(":", 1)[1]
    pr = db.get_deployed_project(pid)
    if pr and pr["kind"] == "bot" and _can_manage_project(user, pr):
      os_pid = start_bot_process(pid, pr["project_dir"], pr["entry_file"], pr["bot_token"], pr["name"])
      db.update_deployed_status(pid, "running", os_pid)
    await query.message.edit_text(
        get_deploy_hub_text(user),
        reply_markup=get_deploy_hub_keyboard(user),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    return

  if data.startswith("hub_bot_stop:"):
    if not await check_membership(update, context):
      return
    pid = data.split(":", 1)[1]
    pr = db.get_deployed_project(pid)
    if pr and pr["kind"] == "bot" and _can_manage_project(user, pr):
      stop_bot_process(pid)
      db.update_deployed_status(pid, "stopped", 0)
    await query.message.edit_text(
        get_deploy_hub_text(user),
        reply_markup=get_deploy_hub_keyboard(user),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    return

  if data.startswith("hub_bot_logs:"):
    if not await check_membership(update, context):
      return
    pid = data.split(":", 1)[1]
    pr = db.get_deployed_project(pid)
    if not pr or not _can_manage_project(user, pr):
      await query.message.reply_text("⛔ Permission denied or bot not found.")
      return
    logs_txt = read_bot_logs(pr["project_dir"], 25)
    await query.message.reply_text(
        f"📜 **Logs ({pr['name']}):**\n```text\n{logs_txt[-3000:]}\n```",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Deploy Hub", callback_data="admin_deploy_hub")]]),
        parse_mode="Markdown",
    )
    return

  if data.startswith("hub_proj_del:"):
    if not await check_membership(update, context):
      return
    import shutil
    pid = data.split(":", 1)[1]
    pr = db.get_deployed_project(pid)
    if pr and _can_manage_project(user, pr) and (pid != "site_reel-downloader-by-shivam" or _is_admin(user)):
      db.delete_deployed_project(pid)
      if pr["kind"] == "bot":
        stop_bot_process(pid)
      if pr.get("project_dir") and os.path.exists(pr["project_dir"]):
        shutil.rmtree(pr["project_dir"], ignore_errors=True)
    await query.message.edit_text(
        get_deploy_hub_text(user),
        reply_markup=get_deploy_hub_keyboard(user),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    return

  if data == "about_bot":
    if not await check_membership(update, context):
      return
    await query.message.reply_text(
        "ℹ️ **About Ultimate Reel & Media Downloader**\n\n"
        "A complete **Telegram Bot + Web SaaS Ecosystem** featuring:\n"
        "• Multi-platform Downloader (YouTube Shorts/Videos, Instagram, TikTok, Facebook, X, Pinterest, Reddit, Vimeo, TeraBox)\n"
        "• FFmpeg Audio-Video Sync & Stereo Merging\n"
        "• Advanced Video Metadata Extractor (Specs, Timestamps, GPS, Device, JSON)\n"
        "• Web Media Studio (Video, Audio & Image tools) + QR Sharing + Admin Analytics\n\n"
        f"🌐 **3D Mini App & Web:** {WEB_APP_URL}\n"
        f"⚡ **Powered by {BRAND_NAME}**",
        parse_mode="Markdown",
    )
    return

  if data == "audio_quality_menu":
    if not await check_membership(update, context):
      return
    cur = context.user_data.get("audio_profile", "hd")
    await query.message.reply_text(
        "🎧 **AUDIO & VIDEO QUALITY SETTINGS**\n"
        f"Current Mode: `{cur}`\nChoose your preferred audio engine:",
        reply_markup=get_audio_quality_keyboard(cur),
        parse_mode="Markdown",
    )
    return

  if data.startswith("set_audio_prof:"):
    if not await check_membership(update, context):
      return
    prof_key = data.split(":", 1)[1]
    if prof_key in AUDIO_QUALITY_PROFILES or prof_key == "audio_mp3":
      context.user_data["audio_profile"] = prof_key
      label = "🎵 Audio-Only MP3 (320kbps)" if prof_key == "audio_mp3" else AUDIO_QUALITY_PROFILES[prof_key]["label"]
      user = update.effective_user
      if user:
        db.log_activity(user.id, user.username, "AUDIO_QUALITY_UPDATED", status=prof_key)
      await query.edit_message_text(
          f"✅ **Audio Quality Updated!**\nSelected: **{label}**\n\nNow send any video/Reel/YouTube link.",
          reply_markup=get_audio_quality_keyboard(prof_key),
          parse_mode="Markdown",
      )
    return

  if data == "cyber_hub":
    if not await check_membership(update, context):
      return
    await query.message.reply_text(
        "🛡️ **CYBER SECURITY & SOC TOOLKIT**\n"
        "Select a defensive security tool below:",
        reply_markup=get_cyber_toolkit_keyboard(),
        parse_mode="Markdown",
    )
    return

  if data.startswith("cyber_tool:"):
    if not await check_membership(update, context):
      return
    tool = data.split(":", 1)[1]
    prompts = {
        "url": ("awaiting_url", "🔗 Send any **URL** (`https://...`) to scan for SSRF, phishing tricks, TLS & HTTP security headers.\n_(Send `cancel` to abort)_"),
        "password": ("awaiting_password", "🔑 Send a **sample password** to check entropy & crack-time.\n_(Your message will be **auto-deleted** immediately and never stored)_"),
        "hash": ("awaiting_hash", "🔐 Send **any text** OR **upload any file (<=20MB)** to compute MD5, SHA-1, SHA-256 & SHA-512 hashes.\n_(Send `cancel` to abort)_"),
        "email": ("awaiting_email", "📧 Send an **email address** to inspect disposable domain risk, MX, SPF & DMARC records.\n_(Send `cancel` to abort)_"),
        "domain": ("awaiting_domain", "🌐 Send a **domain or public IP** (e.g. `google.com`) for passive DNS, PTR & SSL certificate recon.\n_(Send `cancel` to abort)_"),
    }
    if tool == "meta":
      await query.message.reply_text(
          "🧹 **METADATA & EXIF FORENSICS**\n"
          "Send any **video link** (YouTube/Instagram) to get a full **FFprobe + ExifTool Metadata & GPS Report** + JSON.\n"
          "Or upload a **Photo/Video/PDF** directly to inspect embedded tags!",
          reply_markup=get_cyber_toolkit_keyboard(),
          parse_mode="Markdown",
      )
      return
    if tool in prompts:
      st, msg_txt = prompts[tool]
      context.user_data["cyber_state"] = st
      await query.message.reply_text(msg_txt, parse_mode="Markdown")
    return

  if data == "pdf_studio":
    if not await check_membership(update, context):
      return
    files = context.user_data.get("pdf_files", [])
    await query.message.reply_text(
        f"📄 **PDF & WORD STUDIO**\n📂 Currently queued files: `{len(files)}`\n\n"
        "Send `.pdf`, `.docx`, or Photo files right here, then choose an operation:",
        reply_markup=get_pdf_studio_keyboard(len(files)),
        parse_mode="Markdown",
    )
    return

  if data.startswith("pdf_op:"):
    if not await check_membership(update, context):
      return
    op = data.split(":", 1)[1]
    if op == "clear":
      import shutil
      for fpath in context.user_data.pop("pdf_files", []):
        try:
          if os.path.exists(fpath):
            os.remove(fpath)
        except Exception:
          pass
      pdir = context.user_data.pop("pdf_job_dir", None)
      if pdir and os.path.exists(pdir):
        shutil.rmtree(pdir, ignore_errors=True)
      await query.message.reply_text("🗑️ PDF Studio queue cleared!", reply_markup=get_pdf_studio_keyboard(0))
      return

    files = context.user_data.get("pdf_files", [])
    if not files:
      await query.message.reply_text("⚠️ Please send PDF, `.docx`, or Photo files first before running a tool!", parse_mode="Markdown")
      return
    if op in ("merge", "interleave") and len(files) < 2:
      await query.message.reply_text("⚠️ Send at least **2 PDF files** first to merge!", parse_mode="Markdown")
      return

    import uuid
    import shutil
    out_dir = os.path.join(DOWNLOAD_DIR, f"botpdf_{uuid.uuid4().hex[:8]}")
    os.makedirs(out_dir, exist_ok=True)
    out_ext = ".docx" if op == "pdf_to_word" else (".zip" if op == "split_zip" else ".pdf")
    out_path = os.path.join(out_dir, f"shivam_studio_{op}{out_ext}")
    try:
      status = await query.message.reply_text(f"⏳ Processing `{op}` on `{len(files)}` file(s)...", parse_mode="Markdown")
      params = {"watermark": "SHIVAM DEVELOPER", "page_numbers": "1", "degrees": 90, "new_password": "shivam"}
      loop = asyncio.get_running_loop()
      res = await loop.run_in_executor(None, lambda: process_pdf_tool(files, out_path, op, params))
      if "metadata" in res:
        await query.message.reply_text(f"🔍 **PDF Inspection:**\n```json\n{json.dumps(res['metadata'], indent=2)[:3200]}\n```", parse_mode="Markdown")
        await status.delete()
        return
      final_fp = res.get("output_path") or out_path
      db.log_activity(user.id, user.username, "BOT_PDF_TOOL", file_name=op, file_type=out_ext, status="completed")
      with open(final_fp, "rb") as out_f:
        await query.message.reply_document(
            document=out_f,
            filename=os.path.basename(final_fp),
            caption=f"✅ **{op.upper()} Complete!**\n👨‍💻 Developed by {DEVELOPER_NAME}",
            parse_mode="Markdown",
        )
      await status.delete()
    except Exception as pdf_err:
      await query.message.reply_text(f"❌ PDF/Word tool error: `{str(pdf_err)[:180]}`", parse_mode="Markdown")
    finally:
      shutil.rmtree(out_dir, ignore_errors=True)
    return

  if data == "web_features":
    if not await check_membership(update, context):
      return
    await query.message.reply_text(
        get_web_platform_text(),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🌐 Launch 3D Studio App", web_app=WebAppInfo(url=WEB_APP_URL))],
            [InlineKeyboardButton("❓ Full Help Manual", callback_data="show_help")],
        ]),
        parse_mode="Markdown",
    )
    return

  if data == "show_help":
    if not await check_membership(update, context):
      return
    await query.message.reply_text(
        get_help_guide_text(),
        reply_markup=get_help_keyboard(),
        parse_mode="Markdown",
    )
    return

  if data == "my_data":
    if not await check_membership(update, context):
      return
    d = db.get_user_stored_data(user.id)
    await query.message.reply_text(
        f"🔒 **Your Data Summary**\n"
        f"• ID: `{user.id}`\n"
        f"• Logged Events: `{d['activity_count']}`\n"
        f"• Logged Downloads: `{d['download_count']}`\n"
        f"Use `/mydata` for full details or `/unsubscribe` to opt out.",
        parse_mode="Markdown",
    )
    return

  if data.startswith("meta_json:"):
    if not await check_membership(update, context):
      return
    report_id = int(data.split(":", 1)[1])
    rec = db.get_metadata_report(report_id, user.id, _is_admin(user))
    if not rec:
      await query.message.reply_text("⚠️ Metadata JSON report not found or access denied.")
      return
    buf = io.BytesIO(rec["report_json"].encode("utf-8"))
    buf.name = f"metadata_{report_id}.json"
    await query.message.reply_document(
        document=buf,
        caption=f"📄 **JSON Metadata Report** (`{rec['video_title'][:40]}`)",
        parse_mode="Markdown",
    )
    return

  if data.startswith("cancel_dl:"):
    parts = data.split(":")
    if len(parts) == 3:
      key = (int(parts[1]), int(parts[2]))
      ACTIVE_DOWNLOADS[key] = True
      await query.message.edit_text("🛑 **Cancelling download...**", parse_mode="Markdown")
    return

  # Admin-only callbacks (server-side verified)
  if not _require_admin(user):
    if user:
      db.log_activity(user.id, user.username, "UNAUTHORIZED_ADMIN", status="denied", metadata=data)
    await query.message.edit_text("⛔ Access denied.")
    return

  back_admin = InlineKeyboardMarkup([
      [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")]
  ])
  back_sec = InlineKeyboardMarkup([
      [InlineKeyboardButton("🔙 Back to Security", callback_data="sec_dashboard")]
  ])

  if data == "admin_refresh":
    context.user_data.pop("admin_state", None)
    await query.message.edit_text(
        get_admin_portal_text(),
        reply_markup=get_admin_portal_keyboard(),
        parse_mode="Markdown",
    )

  elif data == "admin_stats":
    s = db.get_stats()
    await query.message.edit_text(
        f"📊 **REAL-TIME STATISTICS**\n━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 **Total Users:** `{s['total_users']}`\n"
        f"📢 **Subscribed:** `{s['subscribed_users']}`\n"
        f"📥 **Total Downloads:** `{s['total_downloads']}`\n"
        f"📅 **Today's Downloads:** `{s['today_downloads']}`\n"
        f"📜 **Activity Events:** `{s['total_events']}`",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  elif data == "admin_users":
    users = db.get_recent_users(limit=12)
    lines = ["👥 **RECENT REGISTERED USERS**\n"]
    for u in users:
      tag = f"@{u['username']}" if u["username"] else u["first_name"]
      lines.append(
          f"• **{tag}** (`{u['user_id']}`) | `{u.get('membership_status', '-')}`"
      )
    await query.message.edit_text(
        "\n".join(lines), reply_markup=back_admin, parse_mode="Markdown"
    )

  elif data == "admin_bhistory":
    hist = db.get_broadcast_history(limit=8)
    if not hist:
      text = "📜 **No broadcasts recorded yet.**"
    else:
      text = "📜 **BROADCAST HISTORY**\n\n"
      for h in hist:
        text += (
            f"• `{h['created_at']}` | **{h['message_type']}** (`{h['status']}`)\n"
            f"  ✅ {h['successful']}/{h['total_recipients']} | ❌ {h['failed']} | 🚫 {h['blocked']}\n"
            f"  _{h['preview_text'][:50]}_\n\n"
        )
    await query.message.edit_text(text, reply_markup=back_admin, parse_mode="Markdown")

  elif data == "admin_forcejoin":
    fj_on = db.get_setting("force_join_enabled", "1") == "1"
    cid = db.get_setting("required_chat_id")
    link = db.get_setting("invite_link")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"Toggle Force Join ({'ON' if fj_on else 'OFF'})", callback_data="fj_toggle")],
        [InlineKeyboardButton("🆔 Set Channel/Group ID", callback_data="fj_set_id")],
        [InlineKeyboardButton("🔗 Set Invite Link", callback_data="fj_set_link")],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")],
    ])
    await query.message.edit_text(
        f"🔒 **FORCE JOIN SETTINGS**\n━━━━━━━━━━━━━━━━━━━━\n"
        f"• **Status:** `{'🟢 Enabled' if fj_on else '🔴 Disabled'}`\n"
        f"• **Required Chat ID:** `{cid}`\n"
        f"• **Invite Link:** {link}",
        reply_markup=kb,
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )

  elif data == "fj_toggle":
    cur = db.get_setting("force_join_enabled", "1")
    db.set_setting("force_join_enabled", "0" if cur == "1" else "1")
    await button_callback_redirect(update, context, "admin_forcejoin")

  elif data == "fj_set_id":
    context.user_data["admin_state"] = "set_fj_chat"
    await query.message.edit_text(
        "🆔 Send the **numeric Group/Channel ID** (e.g. `-1001234567890`) or `@username`:",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  elif data == "fj_set_link":
    context.user_data["admin_state"] = "set_fj_link"
    await query.message.edit_text(
        "🔗 Send the **public or private invite link** (e.g. `https://t.me/+...`):",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  elif data == "admin_settings":
    ret = db.get_setting("log_retention_days", "30")
    rate = db.get_setting("notify_rate_limit_sec", "10")
    maint = db.get_setting("maintenance_mode", "0") == "1"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"Maintenance Mode ({'ON' if maint else 'OFF'})", callback_data="set_maint_toggle")],
        [InlineKeyboardButton("⏱️ Notification Cooldown", callback_data="set_rate_prompt")],
        [InlineKeyboardButton("🗄️ Log Retention Days", callback_data="set_ret_prompt")],
        [InlineKeyboardButton("🧹 Clean Old Logs Now", callback_data="set_clean_logs")],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")],
    ])
    await query.message.edit_text(
        f"⚙️ **BOT SETTINGS**\n━━━━━━━━━━━━━━━━━━━━\n"
        f"• **Maintenance Mode:** `{'🟡 ON' if maint else '🟢 OFF'}`\n"
        f"• **Alert Cooldown:** `{rate}s`\n"
        f"• **Log Retention:** `{ret} days`",
        reply_markup=kb,
        parse_mode="Markdown",
    )

  elif data == "set_maint_toggle":
    cur = db.get_setting("maintenance_mode", "0")
    db.set_setting("maintenance_mode", "0" if cur == "1" else "1")
    await button_callback_redirect(update, context, "admin_settings")

  elif data == "set_rate_prompt":
    context.user_data["admin_state"] = "set_rate_limit"
    await query.message.edit_text(
        "⏱️ Send notification rate-limit cooldown in **seconds** (e.g. `10`):",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  elif data == "set_ret_prompt":
    context.user_data["admin_state"] = "set_retention"
    await query.message.edit_text(
        "🗄️ Send log retention period in **days** (e.g. `30`):",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  elif data == "set_clean_logs":
    db.cleanup_old_logs()
    await query.message.edit_text("✅ Old activity logs cleaned per retention policy.", reply_markup=back_admin)

  elif data == "admin_cookie":
    cookie = get_terabox_cookie()
    masked = f"`{cookie[:8]}...{cookie[-6:]}`" if len(cookie) > 15 else "`Not Set`"
    yt_c = "🟢 Present" if os.path.exists(os.path.join(BASE_DIR, "cookies.txt")) else "⚪ Not Set"
    await query.message.edit_text(
        f"🍪 **COOKIES CONFIGURATION**\n\n"
        f"• **TeraBox Cookie:** {masked}\n  Set via `/setcookie ndus=...`\n"
        f"• **YouTube/IG `cookies.txt`:** `{yt_c}`\n  Send file and reply `/setytcookies`",
        reply_markup=back_admin,
        parse_mode="Markdown",
    )

  # --- DEPLOY HUB FLOWS HANDLED ABOVE FOR SYNCED ACCESS ---

  # --- BROADCAST FLOW ---
  elif data == "admin_broadcast":
    context.user_data["admin_state"] = "awaiting_broadcast"
    await query.message.edit_text(
        "📢 **ADVANCED BROADCAST**\n\n"
        "Send the announcement now (Text, Photo, Video, Document, or Audio with captions/formatting).\n"
        "You will see a preview before sending.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancel", callback_data="bc_cancel")]]),
        parse_mode="Markdown",
    )

  elif data == "bc_cancel":
    context.user_data.pop("admin_state", None)
    context.user_data.pop("pending_broadcast_msg", None)
    await query.message.edit_text("❌ Broadcast cancelled.", reply_markup=back_admin)

  elif data == "bc_stop":
    ACTIVE_BROADCAST_CANCEL[user.id] = True

  elif data == "bc_confirm":
    pending = context.user_data.pop("pending_broadcast_msg", None)
    context.user_data.pop("admin_state", None)
    if not pending:
      await query.message.edit_text("⚠️ No pending broadcast found.", reply_markup=back_admin)
      return
    recipients = db.get_subscribed_user_ids()
    await query.message.edit_text(
        f"🚀 **Delivering broadcast to {len(recipients)} subscribed users...**",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🛑 Cancel Broadcast", callback_data="bc_stop")]]),
        parse_mode="Markdown",
    )
    await run_broadcast_delivery(
        context,
        user.id,
        query.message.chat.id,
        query.message.message_id,
        pending,
        None,
    )

  # --- SECURITY MONITORING DASHBOARD ---
  elif data == "sec_dashboard":
    context.user_data.pop("admin_state", None)
    await query.message.edit_text(
        get_security_dashboard_text(),
        reply_markup=get_security_dashboard_keyboard(),
        parse_mode="Markdown",
    )

  elif data == "sec_notify_toggle":
    cur = db.get_setting("live_notifications", "1")
    db.set_setting("live_notifications", "0" if cur == "1" else "1")
    await query.message.edit_text(
        get_security_dashboard_text(),
        reply_markup=get_security_dashboard_keyboard(),
        parse_mode="Markdown",
    )

  elif data == "sec_users":
    rows = db.search_admin_deeds(limit=15)
    text = _format_activity_rows("📊 **RECENT USER ACTIVITY & DEEDS**", rows)
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_deeds":
    res_rows = db.search_admin_deeds(category="resume", limit=6)
    dep_rows = db.search_admin_deeds(category="deploy", limit=5)
    tool_rows = db.search_admin_deeds(category="tools", limit=5)
    ad_rows = db.search_admin_deeds(category="ads", limit=5)
    seen_ids = set()
    combined = []
    for r in sorted(res_rows + dep_rows + tool_rows + ad_rows, key=lambda x: x["id"], reverse=True):
      if r["id"] not in seen_ids:
        seen_ids.add(r["id"])
        combined.append(r)
    text = _format_activity_rows("⚡ **RECENT WEB, VIDEO AD, RESUME & DEPLOY DEEDS**", combined[:15])
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_visitors":
    vis = db.list_web_visitors(limit=15)
    if not vis:
      text = "🌐 **WEBSITE VISITORS & IPs**\n\n_No web visits recorded yet._"
    else:
      lines = ["🌐 **RECENT WEBSITE VISITORS & IPs**\n"]
      for v in vis:
        em = f" ({v['user_email']})" if v.get("user_email") else ""
        lines.append(f"• `{v['ip_address']}` | /{v.get('page', 'home')} | `{v.get('duration_sec', 0)}s`{em}\n  _{v.get('last_seen_at', '')}_")
      text = "\n".join(lines)[:3900]
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_downloads":
    rows = db.get_download_activity(limit=12)
    header = (
        "📥 **DOWNLOAD LIFECYCLE ACTIVITY**\n"
        f"⚙️ `yt-dlp`: `{YTDLP_VERSION}`\n"
        f"🎞️ Formats: `mp4 / webm / best<=48MB`"
    )
    text = _format_activity_rows(header, rows)
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_events":
    rows = db.get_security_events(limit=12)
    text = _format_activity_rows("🛡️ **SECURITY EVENTS & ERRORS**", rows)
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_metadata":
    mstats = db.get_metadata_stats()
    plat_str = ", ".join(f"{p['platform']} ({p['cnt']})" for p in mstats["platforms"]) or "None"
    lines = [
        "📋 **METADATA EXTRACTION ANALYTICS**",
        "━━━━━━━━━━━━━━━━━━━━",
        f"• **Total Metadata Reports:** `{mstats['total_reports']}`",
        f"• **GPS Metadata Found:** `{mstats['gps_found']}`",
        f"• **Device Metadata Found:** `{mstats['device_found']}`",
        f"• **Avg Missing Fields/Report:** `{mstats['avg_missing']}`",
        f"• **Sources:** `{plat_str}`",
        f"• **Processing Errors:** `{mstats['processing_errors']}`",
        "",
        "**Recent Metadata Reports:**",
    ]
    for r in mstats["recent"]:
      tag = f"@{r['username']}" if r["username"] else str(r["user_id"])
      lines.append(
          f"• **#{r['id']}** {tag} | `{r['platform']}` | GPS:`{bool(r['has_gps'])}` Dev:`{bool(r['has_device'])}`"
      )
    await query.message.edit_text("\n".join(lines)[:3900], reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_history":
    rows = db.search_activity_logs(limit=15, chronological=True)
    text = _format_activity_rows("📜 **CHRONOLOGICAL ACTIVITY HISTORY**", rows)
    await query.message.edit_text(text, reply_markup=back_sec, parse_mode="Markdown")

  elif data == "sec_search_prompt":
    context.user_data["admin_state"] = "sec_search"
    await query.message.edit_text(
        "🔎 **SEARCH USER ACTIVITY**\n\n"
        "Send a search query in any format:\n"
        "• User ID: `8941719087`\n"
        "• Username: `@username`\n"
        "• Activity type: `type:DOWNLOAD_COMPLETED`\n"
        "• File name: `file:video`\n"
        "• Date range: `date:2026-12-01..2026-12-31`",
        reply_markup=back_sec,
        parse_mode="Markdown",
    )

  elif data.startswith("sec_user:"):
    target_uid = int(data.split(":")[1])
    rows = db.search_activity_logs(user_id=target_uid, limit=15, chronological=True)
    text = _format_activity_rows(f"🔎 **ACTIVITY FOR USER `{target_uid}`**", rows)
    await query.message.reply_text(text, reply_markup=back_sec, parse_mode="Markdown")


async def button_callback_redirect(update, context, target_data: str):
  update.callback_query.data = target_data
  await button_callback(update, context)


def _format_activity_rows(title: str, rows: list[dict]) -> str:
  if not rows:
    return f"{title}\n\n_No matching records found._"
  lines = [f"{title}\n"]
  for r in rows:
    uname = f"@{r['username']}" if r["username"] else str(r["telegram_user_id"])
    finfo = f" | 📁 `{r['file_name'][:25]}`" if r["file_name"] else ""
    minfo = f" | `{r['metadata'][:40]}`" if r.get("metadata") else ""
    lines.append(
        f"• `{r['timestamp']}` | **{uname}**\n"
        f"  `{r['event_type']}` (`{r['status']}`){finfo}{minfo}"
    )
  return "\n".join(lines)[:3900]


# --- DEPLOY STATEFUL INPUT (SITE ZIP -> LIVE LINK & BOT TOKEN + ZIP -> LIVE BOT) ---
async def _handle_deploy_state_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
  user = update.effective_user
  state = context.user_data.get("deploy_state")
  if not state or not user:
    return False
  if not await check_membership(update, context):
    return True

  import re as _re
  import uuid as _uuid

  if state == "dev_unlock_password":
    pw_val = (update.message.text or "").strip()
    context.user_data.pop("deploy_state", None)
    pending_pdf = context.user_data.pop("pending_dev_pdf", None)
    try:
      await update.message.delete()
    except Exception:
      pass
    expected_pw = os.environ.get("ADMIN_WEB_PASSWORD", "shivam@2007")
    if pw_val and hmac.compare_digest(pw_val.encode("utf-8"), expected_pw.encode("utf-8")):
      context.user_data["dev_unlocked"] = True
      db.log_activity(user.id, user.username, "BOT_DEV_UNLOCKED", status="ok")
      if pending_pdf:
        await _send_developer_resume_pdf(update.message, pending_pdf, expected_pw)
        db.log_activity(user.id, user.username, "BOT_DEV_PDF_DOWNLOADED", file_type="pdf", status="ok", metadata=f"mode={pending_pdf}")
      else:
        await update.message.reply_text(
            get_unlocked_developer_text(),
            reply_markup=_get_unlocked_developer_keyboard(),
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )
    else:
      context.user_data.pop("dev_unlocked", None)
      db.log_activity(user.id, user.username, "UNAUTHORIZED_BOT_DEV_UNLOCK", status="denied")
      await notify_admin(context, user, "UNAUTHORIZED_BOT_DEV_UNLOCK", status="denied")
      await update.message.reply_text("⛔ **Incorrect password.** Public Skills remain accessible via `/developer`.", parse_mode="Markdown")
    return True

  def _resolve_site_slug(raw_name: str, fallback: str = "site") -> tuple[str, str]:
    slug = safe_slug(raw_name, fallback)
    owner = _tg_owner_key(user)
    is_adm = _is_admin(user)
    if slug == "reel-downloader-by-shivam" and not is_adm:
      slug = f"{slug}-{user.id}"
    existing = db.get_deployed_project(f"site_{slug}")
    if existing and not is_adm and existing.get("owner_id") not in ("", owner):
      slug = f"{slug}-{user.id}"
    return slug, owner

  async def _deploy_site_doc_or_html(sname: str, doc, html_raw: str):
    sites_root = os.path.join(BASE_DIR, "hosted_sites")
    os.makedirs(sites_root, exist_ok=True)
    slug, owner = _resolve_site_slug(sname)
    if doc:
      if getattr(doc, "file_size", 0) > 20 * 1024 * 1024:
        await update.message.reply_text("⚠️ Telegram bot uploads support up to 20 MB. For larger archives use the Website Deploy Hub.")
        return
      tgf = await doc.get_file()
      raw_bytes = bytes(await tgf.download_as_bytearray())
      info = deploy_static_site(sites_root, slug, filename=doc.file_name, content_bytes=raw_bytes)
    else:
      info = deploy_static_site(sites_root, slug, html_code=html_raw)
    db.save_deployed_project(
        f"site_{info['slug']}", "site", sname, info["slug"], info["site_dir"], "index.html",
        status="live", owner_id=owner,
    )
    live_u = f"https://reels-bot-production-7f787b35.up.railway.app{info['url_path']}"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🌐 Open Live Website ↗", url=live_u)],
        [
            InlineKeyboardButton("🚀 Open Deploy Hub", callback_data="admin_deploy_hub"),
            InlineKeyboardButton("🌐 Deploy Another", callback_data="hub_host_site"),
        ],
    ])
    await update.message.reply_text(
        f"✅ **Website Deployed & LIVE!**\n\n"
        f"🔗 **Live Link:** {live_u}\n"
        f"📁 **Files Extracted:** `{info['files_count']}`\n"
        f"🔄 *Synced automatically with the 3D Web Deploy Hub!*",
        reply_markup=kb,
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )

  if state in ("hub_site_name", "hub_site_file"):
    if update.message.document:
      doc = update.message.document
      sname = context.user_data.pop("hub_site_name", None) or os.path.splitext(doc.file_name or "my-site")[0]
      context.user_data.pop("deploy_state", None)
      try:
        await _deploy_site_doc_or_html(sname, doc, "")
      except Exception as se:
        await update.message.reply_text(
            f"❌ Website host failed: `{str(se)[:180]}`",
            reply_markup=get_deploy_hub_keyboard(user),
            parse_mode="Markdown",
        )
      return True

    text_val = (update.message.text or "").strip()
    if not text_val:
      return False
    if state == "hub_site_name" and not ("<html" in text_val.lower() or "<!doctype" in text_val.lower()):
      context.user_data["hub_site_name"] = text_val
      context.user_data["deploy_state"] = "hub_site_file"
      await update.message.reply_text(
          f"📂 Website Name: **{text_val}**\nNow send your **`.zip` archive**, **`.html` file**, or paste raw HTML code:",
          reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_deploy_hub")]]),
          parse_mode="Markdown",
      )
      return True
    sname = context.user_data.pop("hub_site_name", f"site-{user.id}")
    context.user_data.pop("deploy_state", None)
    try:
      await _deploy_site_doc_or_html(sname, None, text_val)
    except Exception as se:
      await update.message.reply_text(
          f"❌ Website host failed: `{str(se)[:180]}`",
          reply_markup=get_deploy_hub_keyboard(user),
          parse_mode="Markdown",
      )
    return True

  if state == "hub_bot_token":
    bots_root = os.path.join(BASE_DIR, "hosted_bots")
    os.makedirs(bots_root, exist_ok=True)
    if update.message.document:
      caption = (update.message.caption or "").strip()
      m_tok = _re.search(r"(\d{6,}:[A-Za-z0-9_-]{20,})", caption)
      if not m_tok:
        await update.message.reply_text(
            "⚠️ Include your `BOT_TOKEN` in the file caption (or send the `BOT_TOKEN` text first, then send the `.zip`!).",
            parse_mode="Markdown",
        )
        return True
      if not _is_admin(user):
        await update.message.reply_text("⛔ Uploading custom `.py`/`.zip` bot code requires Admin authorization.")
        return True
      btok = m_tok.group(1)
      doc = update.message.document
      pid_id = f"bot_{_uuid.uuid4().hex[:8]}"
      context.user_data.pop("deploy_state", None)
      try:
        meta = verify_telegram_bot_token(btok)
        bname = (caption.replace(btok, "").strip() or (f"@{meta['username']}" if meta.get("username") else "") or os.path.splitext(doc.file_name or "Bot")[0])
        tgf = await doc.get_file()
        raw_bytes = bytes(await tgf.download_as_bytearray())
        info = prepare_python_bot(bots_root, pid_id, bname, btok, filename=doc.file_name, content_bytes=raw_bytes)
        os_pid = start_bot_process(pid_id, info["bot_dir"], info["entry_file"], btok, bname)
        db.save_deployed_project(
            pid_id, "bot", bname, info["slug"], info["bot_dir"], info["entry_file"],
            btok, "running", os_pid, owner_id=_tg_owner_key(user), bot_username=meta.get("username") or "",
        )
        bot_link = f"\n🔗 **Live Bot:** [Open @{meta['username']}](https://t.me/{meta['username']})" if meta.get("username") else ""
        safe_bn = bname.replace("_", "-")
        await update.message.reply_text(
            f"✅ **Custom Bot ZIP Deployed & LIVE!**{bot_link}\n• Bot: **{safe_bn}**\n• Entry: `{info['entry_file']}` | PID: `{os_pid}`",
            reply_markup=get_deploy_hub_keyboard(user),
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )
      except Exception as be:
        await update.message.reply_text(f"❌ Bot ZIP deploy error: `{str(be)[:180]}`", reply_markup=get_deploy_hub_keyboard(user), parse_mode="Markdown")
      return True

    text_val = (update.message.text or "").strip()
    if not text_val:
      return False
    m_tok = _re.search(r"(\d{5,}:[A-Za-z0-9_-]{10,})", text_val)
    if not m_tok:
      await update.message.reply_text("⚠️ Send a valid Telegram `BOT_TOKEN` (e.g. `123456:ABC...` or `MyBot 123456:ABC...`).", parse_mode="Markdown")
      return True
    btok = m_tok.group(1)
    custom_name = text_val.replace(btok, "").strip()
    pid_id = f"bot_{_uuid.uuid4().hex[:8]}"
    try:
      meta = verify_telegram_bot_token(btok)
      bname = custom_name or (f"@{meta['username']}" if meta.get("username") else "") or (meta.get("first_name") or "HostedBot")
      info = prepare_python_bot(bots_root, pid_id, bname, btok)
      os_pid = start_bot_process(pid_id, info["bot_dir"], info["entry_file"], btok, bname)
      db.save_deployed_project(
          pid_id, "bot", bname, info["slug"], info["bot_dir"], info["entry_file"],
          btok, "running", os_pid, owner_id=_tg_owner_key(user), bot_username=meta.get("username") or "",
      )
      context.user_data["hub_bot_meta"] = {"id": pid_id, "name": bname, "token": btok, "username": meta.get("username") or ""}
      context.user_data["deploy_state"] = "hub_bot_code"
      bot_link = f"\n🔗 **Live Bot:** [Open @{meta['username']}](https://t.me/{meta['username']})" if meta.get("username") else ""
      safe_bn = bname.replace("_", "-")
      code_hint = (
          "\n\n📦 **Step 2:** Now send your custom **`.zip` or `.py`** bot archive to run your own code (or leave as live Starter Bot)!"
          if _is_admin(user)
          else "\n\n✅ Your **Token Starter Bot** is now running live!"
      )
      await update.message.reply_text(
          f"✅ **Bot '{safe_bn}' Started Live!**{bot_link}\n• PID: `{os_pid}`{code_hint}",
          reply_markup=get_deploy_hub_keyboard(user),
          parse_mode="Markdown",
          disable_web_page_preview=True,
      )
    except Exception as be:
      context.user_data.pop("deploy_state", None)
      await update.message.reply_text(f"❌ Bot start error: `{str(be)[:180]}`", reply_markup=get_deploy_hub_keyboard(user), parse_mode="Markdown")
    return True

  if state == "hub_bot_code":
    bmeta = context.user_data.get("hub_bot_meta")
    if update.message.document and bmeta:
      context.user_data.pop("deploy_state", None)
      context.user_data.pop("hub_bot_meta", None)
      if not _is_admin(user):
        await update.message.reply_text("⛔ Custom `.py`/`.zip` bot execution requires Admin authorization. Your Starter Bot remains active.")
        return True
      doc = update.message.document
      bots_root = os.path.join(BASE_DIR, "hosted_bots")
      try:
        tgf = await doc.get_file()
        raw_bytes = bytes(await tgf.download_as_bytearray())
        info = prepare_python_bot(bots_root, bmeta["id"], bmeta["name"], bmeta["token"], filename=doc.file_name, content_bytes=raw_bytes)
        os_pid = start_bot_process(bmeta["id"], info["bot_dir"], info["entry_file"], bmeta["token"], bmeta["name"])
        db.save_deployed_project(
            bmeta["id"], "bot", bmeta["name"], info["slug"], info["bot_dir"], info["entry_file"],
            bmeta["token"], "running", os_pid, owner_id=_tg_owner_key(user), bot_username=bmeta.get("username") or "",
        )
        bot_link = f"\n🔗 **Live Bot:** [Open @{bmeta['username']}](https://t.me/{bmeta['username']})" if bmeta.get("username") else ""
        safe_bn = bmeta["name"].replace("_", "-")
        await update.message.reply_text(
            f"✅ **Custom Bot ZIP/Code Deployed & LIVE!**{bot_link}\n• Bot: **{safe_bn}**\n• Entry: `{info['entry_file']}` | PID: `{os_pid}`",
            reply_markup=get_deploy_hub_keyboard(user),
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )
      except Exception as be:
        await update.message.reply_text(f"❌ Custom bot error: `{str(be)[:180]}`", reply_markup=get_deploy_hub_keyboard(user), parse_mode="Markdown")
      return True
    return False

  return False


# --- ADMIN STATEFUL INPUT & MEDIA HANDLERS ---
async def _handle_admin_state_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
  user = update.effective_user
  state = context.user_data.get("admin_state")
  if not state or not _require_admin(user):
    return False

  if state == "awaiting_broadcast":
    context.user_data["pending_broadcast_msg"] = update.message
    context.user_data["admin_state"] = "confirming_broadcast"
    recipients = db.get_subscribed_user_ids()
    await update.message.copy(chat_id=update.effective_chat.id)
    await update.message.reply_text(
        f"👀 **BROADCAST PREVIEW ABOVE**\n\n"
        f"Target Subscribers: `{len(recipients)}`\n"
        "Confirm sending or cancel?",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Confirm & Send", callback_data="bc_confirm"),
                InlineKeyboardButton("❌ Cancel", callback_data="bc_cancel"),
            ]
        ]),
        parse_mode="Markdown",
    )
    return True

  text = (update.message.text or "").strip()
  if not text:
    return False

  back_admin = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_refresh")]])
  back_sec = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back to Security", callback_data="sec_dashboard")]])

  if state == "set_fj_chat":
    db.set_setting("required_chat_id", text)
    context.user_data.pop("admin_state", None)
    await update.message.reply_text(f"✅ Required Chat ID updated to `{text}`.", reply_markup=back_admin, parse_mode="Markdown")
    return True

  if state == "set_fj_link":
    db.set_setting("invite_link", text)
    context.user_data.pop("admin_state", None)
    await update.message.reply_text("✅ Invite link updated.", reply_markup=back_admin)
    return True

  if state == "set_rate_limit" and text.isdigit():
    db.set_setting("notify_rate_limit_sec", text)
    context.user_data.pop("admin_state", None)
    await update.message.reply_text(f"✅ Notification cooldown set to `{text}s`.", reply_markup=back_admin, parse_mode="Markdown")
    return True

  if state == "set_retention" and text.isdigit():
    db.set_setting("log_retention_days", text)
    context.user_data.pop("admin_state", None)
    await update.message.reply_text(f"✅ Log retention set to `{text} days`.", reply_markup=back_admin, parse_mode="Markdown")
    return True

  if state == "sec_search":
    context.user_data.pop("admin_state", None)
    kwargs = {"limit": 15, "chronological": True}
    if text.isdigit():
      kwargs["user_id"] = int(text)
    elif text.startswith("@"):
      kwargs["username"] = text
    elif text.lower().startswith("type:"):
      kwargs["event_type"] = text.split(":", 1)[1].strip()
    elif text.lower().startswith("file:"):
      kwargs["file_name"] = text.split(":", 1)[1].strip()
    elif text.lower().startswith("date:") and ".." in text:
      d1, d2 = text.split(":", 1)[1].split("..", 1)
      kwargs["start_date"] = d1.strip()
      kwargs["end_date"] = d2.strip()
    else:
      kwargs["username"] = text
    rows = db.search_activity_logs(**kwargs)
    await update.message.reply_text(
        _format_activity_rows("🔎 **SEARCH RESULTS (CHRONOLOGICAL)**", rows),
        reply_markup=back_sec,
        parse_mode="Markdown",
    )
    return True

  return False


async def handle_media_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
  """Logs user document/image/video uploads and handles admin broadcast / deploy media."""
  if await _handle_cyber_state_input(update, context):
    return
  if await _handle_deploy_state_input(update, context):
    return
  if await _handle_admin_state_input(update, context):
    return
  if not await check_membership(update, context):
    return
  user = update.effective_user
  msg = update.message
  if not user or not msg:
    return

  if msg.document:
    etype, fname, fid = "DOCUMENT_UPLOAD", msg.document.file_name or "document", msg.document.file_id
    ftype = msg.document.mime_type or "document"
  elif msg.photo:
    etype, fname, fid = "IMAGE_UPLOAD", "photo.jpg", msg.photo[-1].file_id
    ftype = "image/jpeg"
  elif msg.video:
    etype, fname, fid = "VIDEO_UPLOAD", msg.video.file_name or "video.mp4", msg.video.file_id
    ftype = msg.video.mime_type or "video/mp4"
  else:
    return

  db.log_activity(user.id, user.username, etype, file_name=fname, file_type=ftype, file_id=fid)
  await notify_admin(context, user, etype, file_name=fname, file_type=ftype, status="received")

  # Queue PDF / Word (.docx) / Image uploads into PDF & Word Studio when <= 20MB
  is_doc_studio = bool(
      (msg.document and fname.lower().endswith((".pdf", ".docx")))
      or (msg.photo and context.user_data.get("pdf_files") is not None)
  )
  doc_obj = msg.document or (msg.photo[-1] if msg.photo else None)
  if is_doc_studio and doc_obj and getattr(doc_obj, "file_size", 0) <= 20 * 1024 * 1024:
    import uuid
    pdir = context.user_data.get("pdf_job_dir")
    if not pdir or not os.path.exists(pdir):
      pdir = os.path.join(DOWNLOAD_DIR, f"pdfq_{user.id}_{uuid.uuid4().hex[:6]}")
      os.makedirs(pdir, exist_ok=True)
      context.user_data["pdf_job_dir"] = pdir
    q_list = context.user_data.setdefault("pdf_files", [])
    safe_fn = re.sub(r'[\\/*?:"<>|]', "", fname) or f"file_{len(q_list)}.bin"
    dest_p = os.path.join(pdir, f"{len(q_list):02d}_{safe_fn}")
    try:
      tg_doc = await doc_obj.get_file()
      await tg_doc.download_to_drive(dest_p)
      q_list.append(dest_p)
      await msg.reply_text(
          f"📄 Added `{safe_fn}` to **PDF & Word Studio** (Total queued: `{len(q_list)}`)\n"
          "Send another file or pick an action below:",
          reply_markup=get_pdf_studio_keyboard(len(q_list)),
          parse_mode="Markdown",
      )
      return
    except Exception as qe:
      logger.warning(f"PDF queue download warning: {qe}")

  # If user uploaded a video or video-document <= 20MB, extract and return its metadata report
  is_video_doc = bool(msg.document and (ftype.startswith("video/") or fname.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".avi"))))
  file_obj = msg.video or (msg.document if is_video_doc else None)
  if file_obj and getattr(file_obj, "file_size", 0) <= 20 * 1024 * 1024:
    import shutil
    import uuid
    job_dir = os.path.join(DOWNLOAD_DIR, f"meta_{uuid.uuid4().hex[:8]}")
    os.makedirs(job_dir, exist_ok=True)
    local_fp = os.path.join(job_dir, re.sub(r'[\\/*?:"<>|]', "", fname) or "uploaded.mp4")
    try:
      tg_file = await file_obj.get_file()
      await tg_file.download_to_drive(local_fp)
      loop = asyncio.get_running_loop()
      rep = await loop.run_in_executor(
          None,
          lambda: extract_video_metadata(local_fp, FFMPEG_PATH, platform_info={"platform": "Telegram Upload"}),
      )
      summary = rep.get("summary") or {}
      report_id = db.save_metadata_report(
          user.id,
          user.username,
          fname,
          "Telegram Upload",
          "",
          bool(summary.get("has_gps")),
          bool(summary.get("has_device")),
          int(summary.get("missing_fields_count", 0)),
          json.dumps(rep, indent=2),
      )
      await msg.reply_text(
          format_metadata_report(rep),
          reply_markup=InlineKeyboardMarkup([[
              InlineKeyboardButton("📄 Download JSON Report", callback_data=f"meta_json:{report_id}")
          ]]),
          parse_mode="Markdown",
          disable_web_page_preview=True,
      )
    except Exception as e:
      logger.warning(f"Uploaded media metadata extraction skipped: {e}")
    finally:
      shutil.rmtree(job_dir, ignore_errors=True)


async def track_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
  """Logs community join/leave events when the bot is an admin in the community."""
  cmu: ChatMemberUpdated | None = update.chat_member
  if not cmu or not cmu.new_chat_member:
    return
  target_user = cmu.new_chat_member.user
  new_status = cmu.new_chat_member.status
  old_status = cmu.old_chat_member.status if cmu.old_chat_member else ""
  db.track_user(target_user.id, target_user.username, target_user.first_name)
  db.update_membership_status(target_user.id, new_status)

  if new_status in ("member", "administrator", "creator") and old_status in ("left", "kicked"):
    db.log_activity(target_user.id, target_user.username, "COMMUNITY_JOINED", status=new_status)
  elif new_status in ("left", "kicked"):
    db.log_activity(target_user.id, target_user.username, "LEFT_COMMUNITY", status=new_status)
    await notify_admin(context, target_user, "LEFT_COMMUNITY", status=new_status)


# --- MESSAGE & UNIVERSAL DOWNLOAD HANDLER ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
  if not update.message or not update.message.text:
    return
  if await _handle_cyber_state_input(update, context):
    return
  if await _handle_deploy_state_input(update, context):
    return
  if await _handle_admin_state_input(update, context):
    return

  user = update.effective_user
  if user:
    db.track_user(user.id, user.username, user.first_name)

  if db.get_setting("maintenance_mode", "0") == "1" and not _require_admin(user):
    await update.message.reply_text("🛠️ Bot is currently in maintenance mode. Please check back soon.")
    return

  if not await check_membership(update, context):
    return

  url = update.message.text.strip()
  if not url.startswith("http://") and not url.startswith("https://"):
    await update.message.reply_text("❌ Please send a valid video URL starting with http:// or https://")
    return

  yt_info = normalize_youtube_url(url)
  is_yt = yt_info["is_youtube"]
  yt_kind = "short" if yt_info["is_short"] else ("youtube" if is_yt else "url")
  req_event = "YOUTUBE_DOWNLOAD_REQUESTED" if is_yt else "DOWNLOAD_REQUEST"
  db.log_activity(
      user.id,
      user.username,
      req_event,
      file_name=url[:120],
      file_type=yt_kind,
      status="requested",
      metadata=f"yt-dlp={YTDLP_VERSION};kind={yt_kind}",
  )
  await notify_admin(
      context,
      user,
      req_event,
      file_name=url[:60],
      file_type=yt_kind,
      status="requested",
  )

  status_msg = await update.message.reply_text(
      "⏳ **Processing your link...** Please wait.",
      parse_mode="Markdown",
  )
  dl_key = (update.effective_chat.id, status_msg.message_id)
  ACTIVE_DOWNLOADS[dl_key] = False

  # Server-side authorized cookies only (never ask users or expose in logs/messages)
  cookie_path = os.environ.get("YT_COOKIES_PATH") or os.path.join(BASE_DIR, "cookies.txt")
  file_path = None
  job_dir = None
  try:
    db.log_activity(
        user.id,
        user.username,
        "DOWNLOAD_PROCESSING_STARTED",
        file_name=url[:120],
        file_type=yt_kind,
        status="processing",
        metadata=f"yt-dlp={YTDLP_VERSION};ffmpeg={bool(FFMPEG_PATH)}",
    )
    await context.bot.edit_message_text(
        chat_id=update.effective_chat.id,
        message_id=status_msg.message_id,
        text="📥 **Downloading & verifying audio/video...** Please wait.",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Cancel", callback_data=f"cancel_dl:{dl_key[0]}:{dl_key[1]}")
        ]]),
        parse_mode="Markdown",
    )

    audio_profile = context.user_data.get("audio_profile", "hd")
    loop = asyncio.get_running_loop()
    if audio_profile == "audio_mp3":
      ares = await loop.run_in_executor(
          None,
          lambda: download_audio_only(
              url,
              DOWNLOAD_DIR,
              FFMPEG_PATH,
              target_format="mp3",
              cookie_path=cookie_path,
          ),
      )
      file_path = ares["file_path"]
      job_dir = ares.get("job_dir")
      video_title = ares["title"]
      with open(file_path, "rb") as af:
        await update.message.reply_audio(
            audio=af,
            title=video_title[:64],
            caption=f"🎵 **{video_title[:80]}**\n🔊 Audio-Only MP3 (`{ares.get('audio_sample_rate') or 44100}Hz`)",
            parse_mode="Markdown",
            read_timeout=180,
            write_timeout=180,
        )
      db.track_download(user.id, user.username, user.first_name, url, video_title)
      db.log_activity(user.id, user.username, "DOWNLOAD_COMPLETED", file_name=video_title, file_type="mp3", status="completed")
      await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=status_msg.message_id)
      return

    result = await loop.run_in_executor(
        None,
        lambda: download_media(
            url,
            DOWNLOAD_DIR,
            FFMPEG_PATH,
            cookie_path=cookie_path,
            terabox_cookie=get_terabox_cookie(),
            audio_profile=audio_profile,
        ),
    )
    file_path = result["file_path"]
    job_dir = result.get("job_dir")
    video_title = result["title"]

    if ACTIVE_DOWNLOADS.get(dl_key):
      db.log_activity(
          user.id,
          user.username,
          "DOWNLOAD_CANCELLED",
          file_name=video_title,
          file_type=yt_kind,
          status="cancelled",
      )
      await context.bot.edit_message_text(
          chat_id=update.effective_chat.id,
          message_id=status_msg.message_id,
          text="🛑 **Download Cancelled.**",
          parse_mode="Markdown",
      )
      return

    await context.bot.edit_message_text(
        chat_id=update.effective_chat.id,
        message_id=status_msg.message_id,
        text="📤 **Uploading video to Telegram...**",
        parse_mode="Markdown",
    )

    audio_badge = (
        f"🔊 `{result.get('audio_codec') or 'aac'}` ({result.get('audio_sample_rate') or 48000}Hz, {result.get('audio_channels') or 'stereo'})"
        if result.get("has_audio")
        else "⚠️ Source video has no audio track"
    )
    delivery_mode = "video"
    video_kwargs = {
        "supports_streaming": True,
        "caption": f"🎬 **{video_title[:70]}**\n📥 Quality: `{result.get('selected_quality')}` • {audio_badge}",
        "parse_mode": "Markdown",
        "read_timeout": 180,
        "write_timeout": 180,
    }
    if result.get("width") and result.get("height"):
      video_kwargs["width"] = result["width"]
      video_kwargs["height"] = result["height"]

    try:
      with open(file_path, "rb") as video_file:
        await update.message.reply_video(video=video_file, **video_kwargs)
    except Exception as upload_err:
      logger.warning(f"reply_video failed, falling back to document: {upload_err}")
      delivery_mode = "document_fallback"
      with open(file_path, "rb") as doc_file:
        await update.message.reply_document(
            document=doc_file,
            read_timeout=180,
            write_timeout=180,
        )

    meta_summary = (
        f"kind={yt_kind};quality={result.get('selected_quality')};"
        f"audio={result.get('has_audio')};time={result.get('processing_time_sec')}s;"
        f"delivery={delivery_mode}"
    )
    db.track_download(user.id, user.username, user.first_name, url, video_title)
    db.log_activity(
        user.id,
        user.username,
        "DOWNLOAD_COMPLETED",
        file_name=video_title,
        file_type=os.path.splitext(file_path)[1].lstrip(".") or "mp4",
        status="completed",
        metadata=meta_summary,
    )
    await notify_admin(
        context,
        user,
        "DOWNLOAD_COMPLETED",
        file_name=video_title,
        file_type=f"{yt_kind} ({result.get('selected_quality')}, audio={result.get('has_audio')})",
        status="completed",
    )

    # Send detailed Video Metadata Report + optional JSON download button
    meta_report = result.get("metadata_report")
    if meta_report:
      pinfo = result.get("platform_info") or {}
      summary = meta_report.get("summary") or {}
      report_id = db.save_metadata_report(
          user.id,
          user.username,
          video_title,
          pinfo.get("platform") or yt_kind,
          url,
          bool(summary.get("has_gps")),
          bool(summary.get("has_device")),
          int(summary.get("missing_fields_count", 0)),
          json.dumps(meta_report, indent=2),
      )
      await update.message.reply_text(
          format_metadata_report(meta_report),
          reply_markup=InlineKeyboardMarkup([[
              InlineKeyboardButton("📄 Download JSON Report", callback_data=f"meta_json:{report_id}")
          ]]),
          parse_mode="Markdown",
          disable_web_page_preview=True,
      )

    await status_msg.delete()

  except Exception as e:
    err_str = str(e)
    err_lower = err_str.lower()
    safe_reason = re.sub(
        r"(cookie|token|auth|password)=[^\s&;]+", r"\1=[REDACTED]", err_str, flags=re.I
    )[:200]
    logger.error(f"Download Error ({type(e).__name__}): {safe_reason}")
    db.log_activity(
        user.id,
        user.username,
        "DOWNLOAD_FAILED",
        file_name=url[:120],
        file_type=yt_kind,
        status="failed",
        metadata=f"yt-dlp={YTDLP_VERSION};reason={safe_reason}",
    )
    await notify_admin(
        context,
        user,
        "DOWNLOAD_FAILED",
        file_name=url[:60],
        file_type=yt_kind,
        status="failed",
    )
    if isinstance(e, YouTubeVerificationError) or (
        is_yt
        and (
            "sign in to confirm" in err_lower
            or "not a bot" in err_lower
            or "login required" in err_lower
            or "confirm your age" in err_lower
        )
    ):
      user_msg = (
          "❌ **YouTube Download Temporarily Unavailable**\n\n"
          "YouTube requires additional verification for this request.\n\n"
          "Please try again later or use another supported source."
      )
    elif isinstance(e, InstagramAccessError):
      user_msg = (
          "❌ **Instagram Download Temporarily Unavailable**\n\n"
          "Instagram rate-limited this request or the Reel/Post is private.\n"
          "Please make sure it is a **public** Reel/Post link and try again.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    elif isinstance(e, FileTooLargeError):
      user_msg = (
          "❌ **File Too Large for Telegram**\n\n"
          "The downloaded video exceeds Telegram's 50MB bot upload limit.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    elif isinstance(e, MissingAudioError):
      user_msg = (
          "❌ **Audio Merge Failed**\n\n"
          "The video downloaded without its expected audio stream. Please try again.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    elif isinstance(e, InvalidMediaError):
      user_msg = (
          "❌ **Invalid Media Output**\n\n"
          "No valid video stream could be extracted from this link.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    elif "unsupported url" in err_lower or "is not a valid url" in err_lower:
      user_msg = (
          "❌ **Unsupported or Invalid URL**\n\n"
          "Please check the link and try another public video URL.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    elif "requested format is not available" in err_lower:
      user_msg = (
          "❌ **Unsupported Format**\n\n"
          "No compatible downloadable format was found within Telegram's 50MB limit.\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    else:
      user_msg = (
          "❌ **Download Failed!**\n\n"
          "The video could not be downloaded right now (it may be private, unavailable, or restricted).\n\n"
          f"👨‍💻 **Developer:** {DEVELOPER_NAME}"
      )
    await context.bot.edit_message_text(
        chat_id=update.effective_chat.id,
        message_id=status_msg.message_id,
        text=user_msg,
        parse_mode="Markdown",
    )

  finally:
    import shutil
    ACTIVE_DOWNLOADS.pop(dl_key, None)
    if job_dir and os.path.exists(job_dir):
      shutil.rmtree(job_dir, ignore_errors=True)
    elif file_path and os.path.exists(file_path):
      try:
        os.remove(file_path)
      except Exception:
        pass


async def _configure_mini_app(application: Application):
  try:
    await application.bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(text="🌐 ReelTube Studio", web_app=WebAppInfo(url=WEB_APP_URL))
    )
    await application.bot.set_my_commands([
        BotCommand("start", "Welcome menu & all features"),
        BotCommand("abhistudio", "Abhi Photo Studio — Cinematic Photography"),
        BotCommand("deploy", "Host Websites (ZIP) & Telegram Bots (Token+ZIP)"),
        BotCommand("deploysite", "Import Website ZIP -> Instant Live Link"),
        BotCommand("deploybot", "Bot Token + ZIP -> Launch Live Bot"),
        BotCommand("developer", "Developer Skills (SHIVAM YADAV)"),
        BotCommand("studio", "Open full 3D Website inside Telegram"),
        BotCommand("pdf", "PDF Merger & Word Converter Studio"),
        BotCommand("ads", "View Posts, Videos & Sponsored Ads"),
        BotCommand("cyber", "Cyber Security & SOC Toolkit"),
        BotCommand("quality", "Audio & Video quality settings"),
        BotCommand("help", "Complete user guide & commands"),
        BotCommand("mydata", "View your stored bot activity"),
    ])
  except Exception as e:
    logger.warning(f"Mini App menu configuration warning: {e}")


def main(use_signals: bool = True):
  db.cleanup_old_logs()
  request = HTTPXRequest(
      connection_pool_size=10,
      connect_timeout=60.0,
      read_timeout=180.0,
      write_timeout=180.0,
  )
  application = Application.builder().token(BOT_TOKEN).request(request).post_init(_configure_mini_app).build()

  application.add_handler(CommandHandler("start", start))
  application.add_handler(CommandHandler(["studio", "app", "web"], studio_command))
  application.add_handler(CommandHandler(["abhistudio", "photostudio"], abhistudio_command))
  application.add_handler(CommandHandler(["cyber", "security"], cyber_command))
  application.add_handler(CommandHandler(["quality", "audio"], quality_command))
  application.add_handler(CommandHandler(["ads", "posts"], ads_command))
  application.add_handler(CommandHandler("pdf", pdf_command))
  application.add_handler(CommandHandler(["developer", "dev", "resume", "about"], developer_command))
  application.add_handler(CommandHandler("help", help_command))
  application.add_handler(CommandHandler("mydata", mydata_command))
  application.add_handler(CommandHandler("unsubscribe", unsubscribe_command))
  application.add_handler(CommandHandler("subscribe", subscribe_command))

  application.add_handler(CommandHandler(["admin", "panel", "portal"], admin_portal))
  application.add_handler(CommandHandler("broadcast", broadcast_command))
  application.add_handler(CommandHandler("stats", stats_command))
  application.add_handler(CommandHandler("recent", recent_command))
  application.add_handler(CommandHandler("setcookie", setcookie_command))
  application.add_handler(CommandHandler("setytcookies", setytcookies_command))
  application.add_handler(CommandHandler("setigcookies", setigcookies_command))
  application.add_handler(CommandHandler("deploy", deploy_command))
  application.add_handler(CommandHandler("deploysite", deploysite_command))
  application.add_handler(CommandHandler("deploybot", deploybot_command))

  application.add_handler(ChatMemberHandler(track_chat_member, ChatMemberHandler.CHAT_MEMBER))
  application.add_handler(CallbackQueryHandler(button_callback))
  application.add_handler(
      MessageHandler(filters.Document.ALL | filters.PHOTO | filters.VIDEO, handle_media_upload)
  )
  application.add_handler(
      MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
  )

  print(f"Bot built by {DEVELOPER_NAME} (Owner ID: {OWNER_ID}) is up and running...")
  if use_signals:
    application.run_polling(allowed_updates=Update.ALL_TYPES)
  else:
    application.run_polling(allowed_updates=Update.ALL_TYPES, stop_signals=None)


if __name__ == "__main__":
  main()
