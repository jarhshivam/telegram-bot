from collections import deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
import io
import json
import logging
import os
import shutil
import time
import urllib.parse
import uuid
import qrcode
import requests
import yt_dlp
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from downloader import (
    YTDLP_VERSION,
    download_audio_only,
    download_media,
    get_ffmpeg_exe,
    normalize_youtube_url,
)
from media_tools import process_audio_tool, process_image_tool, process_video_tool
from document_tools import process_pdf_tool
from developer_profile import (
    build_developer_resume_pdf,
    get_public_skills_profile,
    get_unlocked_developer_profile,
    render_resume_site_html,
)
from deploy_hub import (
    deploy_static_site,
    get_bot_live_status,
    mask_token,
    prepare_python_bot,
    read_bot_logs,
    safe_slug,
    start_bot_process,
    stop_bot_process,
    verify_telegram_bot_token,
)
from monitoring import BotDatabase
from security_utils import (
    ADMIN_WEB_PASSWORD,
    SlidingWindowRateLimiter,
    create_auth_token,
    generate_totp_secret,
    hash_password,
    sanitize_filename,
    validate_public_url,
    validate_real_email,
    verify_auth_token,
    verify_password,
    verify_totp_code,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bot_database.db")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
WEB_FILES_DIR = os.path.join(BASE_DIR, "web_storage")
POSTS_MEDIA_DIR = os.path.join(BASE_DIR, "web_posts_media")
HOSTED_SITES_DIR = os.path.join(BASE_DIR, "hosted_sites")
HOSTED_BOTS_DIR = os.path.join(BASE_DIR, "hosted_bots")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
os.makedirs(WEB_FILES_DIR, exist_ok=True)
os.makedirs(POSTS_MEDIA_DIR, exist_ok=True)
os.makedirs(HOSTED_SITES_DIR, exist_ok=True)
os.makedirs(HOSTED_BOTS_DIR, exist_ok=True)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_TG_IDS = {8896659111, 8941719087}
ADMIN_TG_USERNAMES = {"developershivvam", "shivu277"}

FFMPEG_PATH = get_ffmpeg_exe(BASE_DIR)
db = BotDatabase(DB_PATH, "@reeldownloadershivam", "https://t.me/reeldownloadershivam")
executor = ThreadPoolExecutor(max_workers=3)
rate_limiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)
JOB_FLAGS: dict[str, str] = {}
SERVER_LOG_BUFFER: deque[str] = deque(maxlen=250)


class _RingLogHandler(logging.Handler):
  def emit(self, record):
    try:
      SERVER_LOG_BUFFER.append(self.format(record)[:320])
    except Exception:
      pass


_ring_handler = _RingLogHandler()
_ring_handler.setFormatter(logging.Formatter("%(asctime)s [%(name)s] %(levelname)s: %(message)s", "%Y-%m-%d %H:%M:%S"))
for _lname in ("", "uvicorn", "uvicorn.error", "monitoring", "downloader", "bot"):
  _lg = logging.getLogger(_lname)
  if not any(isinstance(h, _RingLogHandler) for h in _lg.handlers):
    _lg.addHandler(_ring_handler)

app = FastAPI(title="ReelTube by Shivam API", version="2.1.0")
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
auth_brute_limiter = SlidingWindowRateLimiter(max_requests=15, window_seconds=300)


def _get_client_ip(request: Request) -> str:
  xff = request.headers.get("x-forwarded-for")
  if xff:
    return xff.split(",")[0].strip()
  xri = request.headers.get("x-real-ip")
  if xri:
    return xri.strip()
  return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
  ip = _get_client_ip(request)
  path = request.url.path or "/"
  if not path.startswith("/assets/") and not rate_limiter.allow(ip):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
  response = await call_next(request)
  response.headers["X-Content-Type-Options"] = "nosniff"
  response.headers["X-Frame-Options"] = "SAMEORIGIN"
  response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
  response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
  response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
  response.headers["Content-Security-Policy"] = (
      "default-src 'self'; "
      "script-src 'self' 'unsafe-inline' https://telegram.org; "
      "style-src 'self' 'unsafe-inline'; "
      "img-src 'self' data: blob: https:; "
      "media-src 'self' blob: https:; "
      "connect-src 'self' https:; "
      "frame-ancestors 'self' https://web.telegram.org https://*.telegram.org"
  )
  if path.startswith("/assets/"):
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
  elif path.startswith("/api/"):
    response.headers.setdefault("Cache-Control", "no-store")
  return response


def _get_current_user(authorization: str | None = Header(default=None)) -> dict | None:
  if not authorization or not authorization.startswith("Bearer "):
    return None
  payload = verify_auth_token(authorization.split(" ", 1)[1].strip())
  if not payload:
    return None
  if payload.get("role") == "admin":
    return payload
  user = db.get_web_user_by_id(int(payload["uid"]))
  if not user or user.get("status") == "suspended":
    return None
  return {"uid": user["id"], "email": user["email"], "name": user["name"], "role": user["role"]}


def _require_user(user: dict | None = Depends(_get_current_user)) -> dict:
  if not user:
    raise HTTPException(status_code=401, detail="Authentication required.")
  return user


def _require_admin(user: dict | None = Depends(_get_current_user)) -> dict:
  if not user or user.get("role") != "admin":
    raise HTTPException(status_code=403, detail="Administrator access required.")
  return user


# --- PYDANTIC MODELS ---
class RegisterReq(BaseModel):
  email: str
  name: str
  password: str


class LoginReq(BaseModel):
  email: str
  password: str
  totp_code: str | None = None


class TotpVerifyReq(BaseModel):
  code: str


class TelemetryReq(BaseModel):
  session_id: str
  page: str = "home"
  referrer: str = ""
  duration_sec: int = 0
  action: bool = False


class AdminLoginReq(BaseModel):
  username: str
  password: str


class TelegramWebAppAuthReq(BaseModel):
  init_data: str


class PrefsReq(BaseModel):
  name: str | None = None
  theme: str | None = None
  language: str | None = None
  default_quality: str | None = None
  default_format: str | None = None


class InspectReq(BaseModel):
  url: str


class StartDownloadReq(BaseModel):
  urls: list[str]
  quality: str = "720p"
  format: str = "mp4"
  folder: str = "General"


class JobActionReq(BaseModel):
  action: str  # cancel, pause, resume, retry, favorite


class ScheduleReq(BaseModel):
  url: str
  quality: str = "720p"
  format: str = "mp4"
  run_at: str


class PresetReq(BaseModel):
  name: str
  platform: str = "All"
  quality: str = "720p"
  format: str = "mp4"
  folder: str = "General"


# --- HEALTH ---
@app.get("/api/health")
def health():
  disk = shutil.disk_usage(BASE_DIR)
  return {
      "status": "ok",
      "ytdlp_version": YTDLP_VERSION,
      "ffmpeg_available": bool(FFMPEG_PATH and os.path.exists(FFMPEG_PATH)),
      "telegram_bot": "@Reeldownlaoderbyshivam27_bot",
      "maintenance_mode": db.get_setting("maintenance_mode", "0") == "1",
      "storage_free_gb": round(disk.free / (1024 ** 3), 2),
  }


# --- AUTHENTICATION ---
@app.post("/api/auth/register")
def register(req: RegisterReq, request: Request):
  ip = _get_client_ip(request)
  ok_email, email_err = validate_real_email(req.email)
  if not ok_email:
    db.log_activity(0, req.email, "WEB_REGISTER_BLOCKED", status="rejected", metadata=f"ip={ip};reason={email_err}")
    raise HTTPException(status_code=400, detail=email_err)
  if len(req.password) < 6:
    raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
  if db.get_web_user_by_email(req.email):
    raise HTTPException(status_code=409, detail="Email already registered.")
  user = db.create_web_user(req.email, req.name, hash_password(req.password))
  token = create_auth_token({"uid": user["id"], "email": user["email"], "role": user["role"]})
  db.log_activity(user["id"], user["email"], "WEB_REGISTER", status="ok", metadata=f"ip={ip}")
  return {"token": token, "user": {k: user[k] for k in ("id", "email", "name", "role", "theme", "language", "default_quality", "default_format")}}


@app.post("/api/auth/login")
def login(req: LoginReq, request: Request):
  ip = _get_client_ip(request)
  if not auth_brute_limiter.allow(f"login:{ip}"):
    db.log_activity(0, req.email, "WEB_BRUTEFORCE_BLOCKED", status="blocked", metadata=f"ip={ip}")
    raise HTTPException(status_code=429, detail="Too many login attempts. Please wait 5 minutes.")
  user = db.get_web_user_by_email(req.email)
  if not user or not verify_password(req.password, user["password_hash"]):
    db.log_activity(0, req.email, "WEB_LOGIN_FAILED", status="denied", metadata=f"ip={ip}")
    raise HTTPException(status_code=401, detail="Invalid email or password.")
  if user.get("status") == "suspended":
    raise HTTPException(status_code=403, detail="Account suspended by administrator.")
  if user.get("totp_enabled") and user.get("totp_secret"):
    if not verify_totp_code(user["totp_secret"], req.totp_code or ""):
      raise HTTPException(status_code=401, detail="2FA Authenticator code required or invalid.")
  token = create_auth_token({"uid": user["id"], "email": user["email"], "role": user["role"]})
  db.log_activity(user["id"], user["email"], "WEB_LOGIN", status="ok", metadata=f"ip={ip}")
  return {"token": token, "user": {k: user[k] for k in ("id", "email", "name", "role", "theme", "language", "default_quality", "default_format")}}


@app.post("/api/auth/2fa/setup")
def setup_2fa(user: dict = Depends(_require_user)):
  if user.get("role") == "admin":
    raise HTTPException(status_code=400, detail="Not applicable for static admin.")
  secret = generate_totp_secret()
  db.set_web_user_totp(int(user["uid"]), secret, False)
  uri = f"otpauth://totp/ReelDownloaderByShivam:{user['email']}?secret={secret}&issuer=ReelDownloaderByShivam"
  img = qrcode.make(uri)
  buf = io.BytesIO()
  img.save(buf, format="PNG")
  import base64
  qr_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
  return {"secret": secret, "otpauth_uri": uri, "qr_data_url": f"data:image/png;base64,{qr_b64}"}


@app.post("/api/auth/2fa/verify")
def verify_2fa(req: TotpVerifyReq, user: dict = Depends(_require_user)):
  full = db.get_web_user_by_id(int(user["uid"]))
  if not full or not full.get("totp_secret"):
    raise HTTPException(status_code=400, detail="2FA setup has not been started.")
  if not verify_totp_code(full["totp_secret"], req.code):
    raise HTTPException(status_code=400, detail="Invalid 6-digit authenticator code.")
  db.set_web_user_totp(int(user["uid"]), full["totp_secret"], True)
  db.log_activity(user["uid"], user["email"], "WEB_2FA_ENABLED", status="ok")
  return {"ok": True, "totp_enabled": True}


@app.post("/api/auth/admin/login")
def admin_login(req: AdminLoginReq, request: Request):
  ip = _get_client_ip(request)
  allowed_admins = {"developershivvam", "shivu277", "admin", "8896659111"}
  if req.username.lstrip("@").lower() not in allowed_admins or req.password != ADMIN_WEB_PASSWORD:
    db.log_activity(0, req.username, "UNAUTHORIZED_WEB_ADMIN", status="denied", metadata=f"ip={ip}")
    raise HTTPException(status_code=401, detail="Invalid administrator credentials.")
  db.log_activity(8896659111, req.username, "WEB_ADMIN_LOGIN", status="ok", metadata=f"ip={ip}")
  token = create_auth_token({"uid": 8896659111, "email": req.username, "name": "SHIVAM YADAV", "role": "admin"})
  return {"token": token, "user": {"id": 8896659111, "email": req.username, "name": "SHIVAM YADAV", "role": "admin"}}


def _verify_telegram_webapp_data(init_data: str, bot_token: str) -> dict:
  pairs = dict(urllib.parse.parse_qsl(init_data or "", keep_blank_values=True))
  recv_hash = pairs.pop("hash", "")
  if not recv_hash or not bot_token:
    raise ValueError("Missing Telegram WebApp signature.")
  auth_date = int(pairs.get("auth_date") or 0)
  if auth_date and abs(time.time() - auth_date) > 86400:
    raise ValueError("Telegram WebApp session expired.")
  check_str = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
  secret = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
  calc_hash = hmac.new(secret, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
  if not hmac.compare_digest(calc_hash, recv_hash):
    raise ValueError("Invalid Telegram WebApp signature.")
  raw_user = pairs.get("user") or "{}"
  return json.loads(raw_user)


@app.post("/api/auth/telegram-webapp")
def telegram_webapp_login(req: TelegramWebAppAuthReq, request: Request):
  ip = _get_client_ip(request)
  try:
    tg_user = _verify_telegram_webapp_data(req.init_data, BOT_TOKEN)
  except Exception as e:
    raise HTTPException(status_code=401, detail=str(e))
  tg_id = int(tg_user.get("id") or 0)
  if not tg_id:
    raise HTTPException(status_code=400, detail="Invalid Telegram user payload.")
  uname = (tg_user.get("username") or "").lstrip("@").lower()
  full_name = " ".join(p for p in [tg_user.get("first_name"), tg_user.get("last_name")] if p).strip() or uname or f"User {tg_id}"
  if tg_id in ADMIN_TG_IDS or uname in ADMIN_TG_USERNAMES:
    db.log_activity(tg_id, uname or str(tg_id), "MINIAPP_ADMIN_LOGIN", status="ok", metadata=f"ip={ip}")
    tok = create_auth_token({"uid": tg_id, "email": uname or str(tg_id), "name": "SHIVAM YADAV", "role": "admin"})
    return {"token": tok, "user": {"id": tg_id, "email": uname or str(tg_id), "name": "SHIVAM YADAV", "role": "admin"}}
  email = f"tg_{tg_id}@telegram.user"
  existing = db.get_web_user_by_email(email)
  if not existing:
    existing = db.create_web_user(email, full_name, hash_password(uuid.uuid4().hex))
  db.log_activity(existing["id"], email, "MINIAPP_USER_LOGIN", status="ok", metadata=f"ip={ip}")
  tok = create_auth_token({"uid": existing["id"], "email": existing["email"], "name": existing["name"], "role": existing["role"]})
  return {"token": tok, "user": {k: existing[k] for k in ("id", "email", "name", "role", "theme", "language", "default_quality", "default_format")}}


class DevUnlockReq(BaseModel):
  password: str


class DevPdfReq(BaseModel):
  password: str
  encrypt_pdf: bool = True


@app.get("/api/developer/profile")
def developer_profile():
  return get_public_skills_profile()


@app.post("/api/developer/unlock")
def developer_unlock(req: DevUnlockReq, request: Request):
  ip = _get_client_ip(request)
  if not auth_brute_limiter.allow(f"dev:{ip}"):
    db.log_activity(0, "guest", "DEV_UNLOCK_BRUTEFORCE_BLOCKED", status="blocked", metadata=f"ip={ip}")
    raise HTTPException(status_code=429, detail="Too many unlock attempts. Please wait 5 minutes.")
  expected = ADMIN_WEB_PASSWORD
  if not req.password or not hmac.compare_digest(req.password.encode("utf-8"), expected.encode("utf-8")):
    db.log_activity(0, "guest", "UNAUTHORIZED_DEV_UNLOCK", status="denied", metadata=f"ip={ip}")
    raise HTTPException(status_code=401, detail="Invalid developer password.")
  db.log_activity(8896659111, "developer", "DEV_DETAILS_UNLOCKED", status="ok", metadata=f"ip={ip}")
  return {"unlocked": True, "profile": get_unlocked_developer_profile()}


@app.post("/api/developer/resume-pdf")
def developer_resume_pdf(req: DevPdfReq, request: Request):
  ip = _get_client_ip(request)
  expected = ADMIN_WEB_PASSWORD
  if not req.password or not hmac.compare_digest(req.password.encode("utf-8"), expected.encode("utf-8")):
    db.log_activity(0, "guest", "UNAUTHORIZED_DEV_PDF", status="denied", metadata=f"ip={ip}")
    raise HTTPException(status_code=401, detail="Invalid developer password.")
  mode = "encrypted" if req.encrypt_pdf else "ats"
  pdf_bytes = build_developer_resume_pdf(encrypt_password=expected if req.encrypt_pdf else None)
  fname = "Shivam_Yadav_Resume_Protected.pdf" if req.encrypt_pdf else "Shivam_Yadav_Resume_ATS.pdf"
  db.log_activity(8896659111, "developer", "DEV_RESUME_PDF_DOWNLOADED", file_name=fname, file_type="pdf", status="ok", metadata=f"mode={mode} ip={ip}")
  return Response(
      content=pdf_bytes,
      media_type="application/pdf",
      headers={"Content-Disposition": f'attachment; filename="{fname}"', "Cache-Control": "no-store"},
  )


@app.get("/api/auth/me")
def get_me(user: dict = Depends(_require_user)):
  if user.get("role") == "admin":
    return {"user": user}
  full = db.get_web_user_by_id(int(user["uid"]))
  return {"user": {k: full[k] for k in ("id", "email", "name", "role", "theme", "language", "default_quality", "default_format")}}


@app.put("/api/auth/profile")
def update_profile(req: PrefsReq, user: dict = Depends(_require_user)):
  if user.get("role") == "admin":
    return {"user": user}
  updated = db.update_web_user_prefs(int(user["uid"]), req.model_dump(exclude_none=True))
  return {"user": {k: updated[k] for k in ("id", "email", "name", "role", "theme", "language", "default_quality", "default_format")}}


# --- DOWNLOADER ENGINE ---
def _detect_platform(url: str) -> str:
  lower = url.lower()
  mapping = [
      ("youtube.com/shorts", "YouTube Shorts"),
      ("youtube.com", "YouTube"),
      ("youtu.be", "YouTube"),
      ("instagram.com", "Instagram"),
      ("tiktok.com", "TikTok"),
      ("facebook.com", "Facebook"),
      ("fb.watch", "Facebook"),
      ("twitter.com", "X/Twitter"),
      ("x.com", "X/Twitter"),
      ("pinterest.", "Pinterest"),
      ("reddit.com", "Reddit"),
      ("linkedin.com", "LinkedIn"),
      ("vimeo.com", "Vimeo"),
      ("dailymotion.com", "Dailymotion"),
      ("twitch.tv", "Twitch"),
      ("terabox", "TeraBox"),
      ("1024tera", "TeraBox"),
  ]
  for key, label in mapping:
    if key in lower:
      return label
  return "Direct / Web"


@app.post("/api/downloads/inspect")
def inspect_url(req: InspectReq):
  ok, err = validate_public_url(req.url)
  if not ok:
    raise HTTPException(status_code=400, detail=err)

  platform = _detect_platform(req.url)
  yt_meta = normalize_youtube_url(req.url)
  target = yt_meta["url"]

  try:
    cookie_path = os.environ.get("YT_COOKIES_PATH") or os.path.join(BASE_DIR, "cookies.txt")
    insp_opts = {"quiet": True, "no_warnings": True, "socket_timeout": 15, "geo_bypass": True, "nocheckcertificate": True}
    if os.path.exists(cookie_path):
      insp_opts["cookiefile"] = cookie_path
    with yt_dlp.YoutubeDL(insp_opts) as ydl:
      info = ydl.extract_info(target, download=False)
    heights = sorted({int(f["height"]) for f in (info.get("formats") or []) if f.get("height")}, reverse=True)
    return {
        "url": req.url,
        "platform": platform,
        "media_type": "short" if yt_meta["is_short"] else "video",
        "title": info.get("title", "Media"),
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader") or info.get("channel"),
        "available_resolutions": [f"{h}p" for h in heights[:6]] or ["1080p", "720p", "480p", "360p"],
    }
  except Exception as e:
    return {
        "url": req.url,
        "platform": platform,
        "media_type": "video",
        "title": "URL Ready",
        "available_resolutions": ["1080p", "720p", "480p", "360p"],
        "warning": str(e)[:140],
    }


def _run_job(job_id: str, url: str, folder: str, fmt: str = "mp4", quality: str = "720p", uid: int = 0, uname: str = "guest", ip: str = ""):
  if JOB_FLAGS.get(job_id) == "cancelled":
    db.update_download_job(job_id, status="cancelled")
    return
  db.update_download_job(job_id, status="downloading", progress=25.0, speed="Extracting...", eta="calculating")
  try:
    cookie_path = os.environ.get("YT_COOKIES_PATH") or os.path.join(BASE_DIR, "cookies.txt")
    tb_cookie = db.get_setting("terabox_cookie", "") or os.environ.get("TERABOX_COOKIE", "")
    if (fmt or "").lower() in ("mp3", "m4a", "aac", "wav"):
      res = download_audio_only(url, WEB_FILES_DIR, FFMPEG_PATH, target_format=fmt.lower(), cookie_path=cookie_path)
    else:
      res = download_media(
          url,
          WEB_FILES_DIR,
          FFMPEG_PATH,
          cookie_path=cookie_path,
          terabox_cookie=tb_cookie,
          for_web=True,
          target_quality=quality,
          target_format=fmt,
      )
    if JOB_FLAGS.get(job_id) == "cancelled":
      shutil.rmtree(res.get("job_dir", ""), ignore_errors=True)
      db.update_download_job(job_id, status="cancelled")
      db.log_activity(uid, uname, "WEB_DOWNLOAD_FAILED", file_name=url[:80], file_type=fmt, status="cancelled", metadata=f"ip={ip};job={job_id}")
      return
    dest_dir = os.path.join(WEB_FILES_DIR, sanitize_filename(folder, "General"))
    os.makedirs(dest_dir, exist_ok=True)
    final_name = sanitize_filename(f"{job_id}_{os.path.basename(res['file_path'])}")
    final_path = os.path.join(dest_dir, final_name)
    shutil.move(res["file_path"], final_path)
    shutil.rmtree(res.get("job_dir", ""), ignore_errors=True)
    meta_rep = res.get("metadata_report") or {}
    if meta_rep:
      try:
        summary = meta_rep.get("summary") or {}
        src_info = meta_rep.get("source") or {}
        db.save_metadata_report(
            user_id=uid,
            username=uname,
            video_title=res["title"],
            platform=src_info.get("platform_name") or _detect_platform(url),
            source_url=url,
            has_gps=bool(summary.get("has_gps")),
            has_device=bool(summary.get("has_device")),
            missing_fields_count=int(summary.get("missing_fields_count") or 0),
            report_json=json.dumps(meta_rep, indent=2),
        )
      except Exception as meta_err:
        logging.getLogger("api_server").warning(f"Failed saving metadata report for job {job_id}: {meta_err}")
    db.update_download_job(
        job_id,
        title=res["title"],
        status="completed",
        progress=100.0,
        speed="Done",
        eta="0s",
        file_size=res["file_size"],
        file_path=final_path,
        metadata_json=json.dumps(meta_rep),
    )
    db.log_activity(uid, uname, "WEB_DOWNLOAD_COMPLETED", file_name=res["title"][:80], file_type=fmt, status="completed", metadata=f"ip={ip};job={job_id};bytes={res['file_size']}")
  except Exception as e:
    db.update_download_job(job_id, status="failed", progress=0.0, error_message=str(e)[:200])
    db.log_activity(uid, uname, "WEB_DOWNLOAD_FAILED", file_name=url[:80], file_type=fmt, status="failed", metadata=f"ip={ip};job={job_id};err={str(e)[:120]}")


@app.post("/api/downloads/start")
def start_downloads(req: StartDownloadReq, request: Request, user: dict | None = Depends(_get_current_user)):
  if db.get_setting("maintenance_mode", "0") == "1" and (not user or user.get("role") != "admin"):
    raise HTTPException(status_code=503, detail="Platform is in maintenance mode. Open Admin Panel -> System Settings to turn it OFF.")
  uid = int(user["uid"]) if user else None
  ip = _get_client_ip(request)
  uname = (user or {}).get("email") or "guest"
  created = []
  for raw_url in req.urls[:10]:
    u = raw_url.strip()
    if not u:
      continue
    ok, err = validate_public_url(u)
    if not ok:
      raise HTTPException(status_code=400, detail=f"{u}: {err}")
    job_id = uuid.uuid4().hex[:12]
    job = db.create_download_job({
        "id": job_id,
        "web_user_id": uid,
        "url": u,
        "platform": _detect_platform(u),
        "media_type": "short" if "/shorts/" in u.lower() else "video",
        "title": u[:60],
        "quality": req.quality,
        "format": req.format,
        "folder": req.folder,
        "status": "queued",
        "progress": 5.0,
    })
    db.log_activity(uid or 0, uname, "WEB_DOWNLOAD_START", file_name=u[:80], file_type=req.format, status="queued", metadata=f"ip={ip};job={job_id}")
    created.append(job)
    executor.submit(_run_job, job_id, u, req.folder, req.format, req.quality, uid or 0, uname, ip)
  return {"jobs": created}


@app.delete("/api/downloads/{job_id}")
def delete_download(job_id: str, request: Request, user: dict | None = Depends(_get_current_user)):
  ip = _get_client_ip(request)
  uname = (user or {}).get("email") or "guest"
  deleted = db.delete_download_job(job_id)
  if not deleted:
    raise HTTPException(status_code=404, detail="Job not found.")
  fp = deleted.get("file_path")
  if fp and os.path.exists(fp):
    try:
      os.remove(fp)
    except Exception:
      pass
  db.log_activity(
      int((user or {}).get("uid") or 0),
      uname,
      "WEB_DOWNLOAD_DELETED",
      file_name=deleted.get("title") or deleted.get("url"),
      file_type=deleted.get("format"),
      status="deleted",
      metadata=f"ip={ip};job={job_id};url={deleted.get('url')}",
  )
  return {"ok": True, "deleted_id": job_id}


@app.post("/api/telemetry/visit")
@app.post("/api/telemetry/heartbeat")
def track_visitor(req: TelemetryReq, request: Request, user: dict | None = Depends(_get_current_user)):
  ip = _get_client_ip(request)
  ua = request.headers.get("user-agent", "")
  db.upsert_web_visitor(
      session_id=req.session_id[:64],
      ip_address=ip,
      user_agent=ua,
      page=req.page,
      referrer=req.referrer,
      user_email=(user or {}).get("email") or "",
      duration_sec=req.duration_sec,
      increment_action=req.action,
  )
  return {"ok": True}


@app.get("/api/downloads/list")
def list_downloads(
    search: str | None = None,
    platform: str | None = None,
    status: str | None = None,
    favorites: bool = False,
    user: dict | None = Depends(_get_current_user),
):
  uid = int(user["uid"]) if user and user.get("role") != "admin" else None
  jobs = db.list_download_jobs(web_user_id=uid, search=search, platform=platform, status=status, favorites_only=favorites)
  return {"jobs": jobs}


@app.post("/api/downloads/{job_id}/action")
def job_action(job_id: str, req: JobActionReq, request: Request, user: dict | None = Depends(_get_current_user)):
  ip = _get_client_ip(request)
  uname = (user or {}).get("email") or "guest"
  job = db.get_download_job(job_id)
  if not job:
    raise HTTPException(status_code=404, detail="Job not found.")
  act = req.action.lower()
  if act == "cancel":
    JOB_FLAGS[job_id] = "cancelled"
    db.update_download_job(job_id, status="cancelled")
  elif act == "pause":
    JOB_FLAGS[job_id] = "paused"
    db.update_download_job(job_id, status="paused")
  elif act in ("resume", "retry"):
    JOB_FLAGS[job_id] = "active"
    db.update_download_job(job_id, status="queued", progress=5.0, error_message="")
    executor.submit(_run_job, job_id, job["url"], job.get("folder") or "General", job.get("format") or "mp4", int((user or {}).get("uid") or 0), uname, ip)
  elif act == "favorite":
    db.update_download_job(job_id, is_favorite=0 if job.get("is_favorite") else 1)
  db.log_activity(int((user or {}).get("uid") or 0), uname, "WEB_JOB_ACTION", file_name=(job.get("title") or job["url"])[:80], file_type=job.get("format") or "", status=act, metadata=f"ip={ip};job={job_id}")
  return {"job": db.get_download_job(job_id)}


@app.get("/api/downloads/file/{job_id}")
def download_job_file(job_id: str):
  job = db.get_download_job(job_id)
  if not job or not job.get("file_path") or not os.path.exists(job["file_path"]):
    raise HTTPException(status_code=404, detail="File not available.")
  return FileResponse(job["file_path"], filename=os.path.basename(job["file_path"]))


@app.get("/api/downloads/qr/{job_id}")
def job_qr_code(job_id: str, request: Request):
  target = str(request.base_url).rstrip("/") + f"/api/downloads/file/{job_id}"
  img = qrcode.make(target)
  buf = io.BytesIO()
  img.save(buf, format="PNG")
  return Response(content=buf.getvalue(), media_type="image/png")


# --- SCHEDULES & PRESETS ---
@app.get("/api/schedules")
def get_schedules(user: dict | None = Depends(_get_current_user)):
  uid = int(user["uid"]) if user and user.get("role") != "admin" else None
  return {"schedules": db.list_schedules(uid)}


@app.post("/api/schedules")
def add_schedule(req: ScheduleReq, user: dict | None = Depends(_get_current_user)):
  ok, err = validate_public_url(req.url)
  if not ok:
    raise HTTPException(status_code=400, detail=err)
  uid = int(user["uid"]) if user else None
  return {"schedule": db.create_schedule(uid, req.url, req.quality, req.format, req.run_at)}


@app.get("/api/presets")
def get_presets(user: dict | None = Depends(_get_current_user)):
  uid = int(user["uid"]) if user and user.get("role") != "admin" else None
  return {"presets": db.list_presets(uid)}


@app.post("/api/presets")
def add_preset(req: PresetReq, user: dict | None = Depends(_get_current_user)):
  uid = int(user["uid"]) if user else None
  return {"preset": db.create_preset(uid, req.name, req.platform, req.quality, req.format, req.folder)}


# --- PDF & WORD STUDIO (MULTI-FILE MERGE, BACK-TO-BACK, EDIT, CONVERT) ---
@app.post("/api/tools/pdf")
async def run_pdf_tool(
    request: Request,
    operation: str = Form(...),
    params_json: str = Form("{}"),
    files: list[UploadFile] = File(default=[]),
    user: dict | None = Depends(_get_current_user),
):
  ip = _get_client_ip(request)
  uname = (user or {}).get("email") or "guest"
  try:
    params = json.loads(params_json or "{}")
  except json.JSONDecodeError:
    params = {}

  job_dir = os.path.join(WEB_FILES_DIR, f"pdf_{uuid.uuid4().hex[:8]}")
  os.makedirs(job_dir, exist_ok=True)
  saved_paths: list[str] = []
  for idx, uf in enumerate(files):
    in_name = sanitize_filename(uf.filename or f"doc_{idx}.pdf")
    p = os.path.join(job_dir, f"{idx:02d}_{in_name}")
    with open(p, "wb") as f:
      f.write(await uf.read())
    saved_paths.append(p)

  op_l = operation.strip().lower()
  out_ext = ".docx" if op_l == "pdf_to_word" else (".zip" if op_l == "split_zip" else ".pdf")
  out_path = os.path.join(job_dir, f"shivam_pdf_{op_l}_{uuid.uuid4().hex[:6]}{out_ext}")

  try:
    res = process_pdf_tool(saved_paths, out_path, op_l, params)
    db.log_activity(
        int((user or {}).get("uid") or 0),
        uname,
        "WEB_PDF_TOOL",
        file_name=op_l,
        file_type=out_ext,
        status="completed",
        metadata=f"ip={ip};files={len(saved_paths)}",
    )
    if "metadata" in res:
      shutil.rmtree(job_dir, ignore_errors=True)
      return res
    final_file = res.get("output_path") or out_path
    return FileResponse(final_file, filename=os.path.basename(final_file))
  except Exception as e:
    shutil.rmtree(job_dir, ignore_errors=True)
    db.log_activity(int((user or {}).get("uid") or 0), uname, "WEB_PDF_TOOL", file_name=op_l, status="failed", metadata=f"ip={ip};err={str(e)[:120]}")
    raise HTTPException(status_code=400, detail=str(e)[:200])


# --- MEDIA STUDIO TOOLS (VIDEO / AUDIO / IMAGE) ---
@app.post("/api/tools/{category}")
async def run_media_tool(
    category: str,
    request: Request,
    operation: str = Form(...),
    params_json: str = Form("{}"),
    file: UploadFile = File(...),
    user: dict | None = Depends(_get_current_user),
):
  ip = _get_client_ip(request)
  uname = (user or {}).get("email") or "guest"
  uid = int((user or {}).get("uid") or 0)
  if category not in ("video", "audio", "image"):
    raise HTTPException(status_code=400, detail="Invalid tool category.")
  try:
    params = json.loads(params_json or "{}")
  except json.JSONDecodeError:
    params = {}

  job_dir = os.path.join(WEB_FILES_DIR, f"tool_{uuid.uuid4().hex[:8]}")
  os.makedirs(job_dir, exist_ok=True)
  in_name = sanitize_filename(file.filename or "input.bin")
  in_path = os.path.join(job_dir, in_name)
  with open(in_path, "wb") as f:
    f.write(await file.read())

  ext_map = {
      ("video", "convert"): f".{params.get('format', 'mp4')}",
      ("video", "thumbnail"): ".jpg",
      ("audio", "extract"): f".{params.get('format', 'mp3')}",
      ("audio", "convert"): f".{params.get('format', 'mp3')}",
      ("audio", "trim"): ".mp3",
      ("audio", "volume"): os.path.splitext(in_name)[1] or ".mp3",
      ("image", "convert"): f".{params.get('format', 'png')}",
      ("image", "compress"): os.path.splitext(in_name)[1] or ".jpg",
      ("image", "resize"): os.path.splitext(in_name)[1] or ".png",
      ("image", "crop"): os.path.splitext(in_name)[1] or ".png",
      ("image", "thumbnail"): ".jpg",
  }
  out_ext = ext_map.get((category, operation), os.path.splitext(in_name)[1] or ".mp4")
  out_path = os.path.join(job_dir, f"output_{uuid.uuid4().hex[:6]}{out_ext}")
  ev_name = f"WEB_{category.upper()}_TOOL"

  try:
    if category == "video":
      res = process_video_tool(in_path, out_path, FFMPEG_PATH, operation, params)
    elif category == "audio":
      res = process_audio_tool(in_path, out_path, FFMPEG_PATH, operation, params)
    else:
      res = process_image_tool(in_path, out_path, operation, params)

    db.log_activity(uid, uname, ev_name, file_name=f"{operation}:{in_name[:60]}", file_type=out_ext, status="completed", metadata=f"ip={ip};op={operation}")
    if "metadata" in res:
      shutil.rmtree(job_dir, ignore_errors=True)
      return res
    return FileResponse(out_path, filename=os.path.basename(out_path))
  except Exception as e:
    shutil.rmtree(job_dir, ignore_errors=True)
    db.log_activity(uid, uname, ev_name, file_name=f"{operation}:{in_name[:60]}", file_type=out_ext, status="failed", metadata=f"ip={ip};err={str(e)[:120]}")
    raise HTTPException(status_code=400, detail=str(e)[:200])


# --- ADMIN PANEL API (STRICTLY PROTECTED) ---
@app.get("/api/admin/overview")
def admin_overview(admin: dict = Depends(_require_admin)):
  tg_stats = db.get_stats()
  meta_stats = db.get_metadata_stats()
  all_jobs = db.list_download_jobs(limit=200)
  web_users = db.list_web_users(limit=100)
  projects = db.list_deployed_projects()
  act_summary = db.get_activity_summary()
  disk = shutil.disk_usage(BASE_DIR)
  return {
      "telegram_stats": tg_stats,
      "metadata_stats": meta_stats,
      "activity_summary": act_summary,
      "deployed_sites_count": sum(1 for p in projects if p.get("kind") == "site"),
      "deployed_bots_count": sum(1 for p in projects if p.get("kind") == "bot"),
      "web_users_total": len(web_users),
      "web_jobs_total": len(all_jobs),
      "web_jobs_completed": sum(1 for j in all_jobs if j["status"] == "completed"),
      "web_jobs_failed": sum(1 for j in all_jobs if j["status"] == "failed"),
      "storage_used_gb": round((disk.total - disk.free) / (1024 ** 3), 2),
      "storage_free_gb": round(disk.free / (1024 ** 3), 2),
      "settings": db.get_all_settings(),
  }


@app.get("/api/admin/users")
def admin_users(admin: dict = Depends(_require_admin)):
  return {"web_users": db.list_web_users(), "telegram_users": db.get_recent_users(50)}


@app.post("/api/admin/users/{uid}/status")
def admin_toggle_user(uid: int, status: str = "suspended", admin: dict = Depends(_require_admin)):
  if status not in ("active", "suspended"):
    raise HTTPException(status_code=400, detail="Invalid status.")
  db.set_web_user_status(uid, status)
  db.log_activity(admin["uid"], admin["email"], "ADMIN_USER_STATUS", status=status, metadata=f"target={uid}")
  return {"ok": True, "uid": uid, "status": status}


@app.get("/api/admin/logs")
def admin_logs(
    q: str = "",
    category: str = "all",
    status: str = "",
    limit: int = 200,
    admin: dict = Depends(_require_admin),
):
  hosted_bots = [p for p in db.list_deployed_projects() if p.get("kind") == "bot"]
  bot_logs = [
      {
          "id": b["id"],
          "name": b["name"],
          "status": get_bot_live_status(b["id"]).get("status", b.get("status")),
          "logs": read_bot_logs(b["project_dir"], 25),
      }
      for b in hosted_bots[:10]
  ]
  return {
      "activity_logs": db.search_admin_deeds(q=q, category=category, status=status, limit=limit),
      "security_events": db.get_security_events(limit=80),
      "download_activity": db.get_download_activity(limit=80),
      "recent_downloads": db.get_recent_downloads(limit=80),
      "web_jobs": db.list_download_jobs(limit=150),
      "web_visitors": db.list_web_visitors(limit=150),
      "broadcast_history": db.get_broadcast_history(limit=30),
      "activity_summary": db.get_activity_summary(),
      "metadata_stats": db.get_metadata_stats(),
      "metadata_reports": db.list_metadata_reports(limit=50),
      "hosted_bots_logs": bot_logs,
      "server_logs": list(SERVER_LOG_BUFFER)[-120:],
  }


@app.get("/api/admin/logs/export")
def admin_export_logs(admin: dict = Depends(_require_admin)):
  payload = {
      "exported_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
      "summary": db.get_activity_summary(),
      "activity_logs": db.search_admin_deeds(limit=500),
      "security_events": db.get_security_events(limit=200),
      "web_visitors": db.list_web_visitors(limit=300),
      "web_jobs": db.list_download_jobs(limit=300),
      "metadata_reports": db.list_metadata_reports(limit=100),
      "broadcast_history": db.get_broadcast_history(limit=50),
  }
  db.log_activity(admin["uid"], admin["email"], "ADMIN_BACKUP_EXPORTED", file_name="audit_logs.json", status="ok")
  return JSONResponse(
      content=payload,
      headers={"Content-Disposition": 'attachment; filename="reeltube_admin_audit_logs.json"'},
  )


@app.post("/api/admin/logs/cleanup")
def admin_cleanup_logs(admin: dict = Depends(_require_admin)):
  db.cleanup_old_logs()
  db.log_activity(admin["uid"], admin["email"], "ADMIN_LOGS_CLEANED", status="ok")
  return {"ok": True, "activity_summary": db.get_activity_summary()}


class AdminBroadcastReq(BaseModel):
  message: str


@app.post("/api/admin/broadcast")
def admin_web_broadcast(req: AdminBroadcastReq, request: Request, admin: dict = Depends(_require_admin)):
  text = (req.message or "").strip()
  if not text:
    raise HTTPException(status_code=400, detail="Broadcast message is required.")
  ip = _get_client_ip(request)
  recipients = list(dict.fromkeys(db.get_subscribed_user_ids()))
  ok_cnt = 0
  fail_cnt = 0
  blocked_cnt = 0
  for uid in recipients:
    try:
      r = requests.post(
          f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
          json={"chat_id": uid, "text": f"📢 **Admin Announcement:**\n\n{text}", "parse_mode": "Markdown"},
          timeout=8,
      )
      if r.ok:
        ok_cnt += 1
      elif r.status_code == 403:
        blocked_cnt += 1
        db.set_broadcast_consent(uid, False)
      else:
        fail_cnt += 1
    except Exception:
      fail_cnt += 1
  db.record_broadcast(admin["uid"], "web_text", text[:120], len(recipients), ok_cnt, fail_cnt, blocked_cnt, "completed")
  db.log_activity(admin["uid"], admin["email"], "ADMIN_WEB_BROADCAST", file_name=text[:80], status="completed", metadata=f"ip={ip};sent={ok_cnt}/{len(recipients)}")
  return {"total": len(recipients), "successful": ok_cnt, "failed": fail_cnt, "blocked": blocked_cnt}


@app.post("/api/admin/settings")
def admin_update_settings(updates: dict, admin: dict = Depends(_require_admin)):
  allowed_keys = {"maintenance_mode", "force_join_enabled", "required_chat_id", "invite_link", "log_retention_days", "notify_rate_limit_sec", "live_notifications"}
  applied = []
  for k, v in updates.items():
    if k in allowed_keys:
      db.set_setting(k, str(v))
      applied.append(f"{k}={v}")
  db.log_activity(admin["uid"], admin["email"], "ADMIN_SETTINGS_UPDATED", status="ok", metadata=";".join(applied)[:200])
  return {"settings": db.get_all_settings()}


@app.get("/api/admin/backup")
def admin_backup(admin: dict = Depends(_require_admin)):
  db.log_activity(admin["uid"], admin["email"], "ADMIN_BACKUP_EXPORTED", file_name="system_backup.json", status="ok")
  return db.export_full_backup()


# --- POSTS, VIDEOS, IMAGES & ADS MANAGER ---
def _serialize_post(p: dict) -> dict:
  item = dict(p)
  item["has_media"] = bool(item.get("media_path") and os.path.exists(item["media_path"]))
  item["media_url"] = f"/api/posts/media/{item['id']}" if item["has_media"] else ""
  item.pop("media_path", None)
  return item


@app.get("/api/posts")
def list_public_posts():
  return {"posts": [_serialize_post(p) for p in db.list_posts_ads(active_only=True, limit=40)]}


@app.get("/api/posts/media/{post_id}")
def get_post_media(post_id: int):
  p = db.get_post_ad(post_id)
  if not p or not p.get("media_path") or not os.path.exists(p["media_path"]):
    raise HTTPException(status_code=404, detail="Post media not found.")
  return FileResponse(p["media_path"])


def _record_post_engagement(post_id: int, event_type: str, status: str, request: Request, user: dict | None):
  ip = _get_client_ip(request)
  ua = request.headers.get("user-agent", "")
  post = db.get_post_ad(post_id)
  if event_type == "POST_AD_VIEWED":
    db.increment_post_view(post_id)
  else:
    db.increment_post_click(post_id)
  if post:
    db.log_activity(
        int((user or {}).get("uid") or 0),
        (user or {}).get("email") or "guest",
        event_type,
        file_name=post.get("title") or f"post#{post_id}",
        file_type=post.get("media_type") or post.get("kind") or "ad",
        status=status,
        metadata=f"ip={ip};post_id={post_id};ua={ua[:80]}",
    )


@app.post("/api/posts/{post_id}/click")
def click_post_ad(post_id: int, request: Request, user: dict | None = Depends(_get_current_user)):
  _record_post_engagement(post_id, "POST_AD_CLICKED", "clicked", request, user)
  return {"ok": True}


@app.post("/api/posts/{post_id}/view")
def view_post_ad(post_id: int, request: Request, user: dict | None = Depends(_get_current_user)):
  _record_post_engagement(post_id, "POST_AD_VIEWED", "viewed", request, user)
  return {"ok": True}


@app.get("/api/admin/posts")
def admin_list_posts(admin: dict = Depends(_require_admin)):
  return {"posts": [_serialize_post(p) for p in db.list_posts_ads(active_only=False, limit=100)]}


@app.post("/api/admin/posts")
async def admin_create_post(
    kind: str = Form(default="post"),
    title: str = Form(...),
    body: str = Form(default=""),
    cta_label: str = Form(default="Visit Link"),
    cta_url: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    admin: dict = Depends(_require_admin),
):
  media_path = ""
  media_type = "none"
  if file and file.filename:
    safe_fn = sanitize_filename(file.filename, "media.bin")
    ext = os.path.splitext(safe_fn)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".webm", ".mov"):
      raise HTTPException(status_code=400, detail="Only image/video files are allowed for posts & ads.")
    media_type = "video" if ext in (".mp4", ".webm", ".mov") else "image"
    media_path = os.path.join(POSTS_MEDIA_DIR, f"post_{uuid.uuid4().hex[:8]}_{safe_fn}")
    with open(media_path, "wb") as f:
      f.write(await file.read())
  post = db.create_post_ad(
      kind=kind if kind in ("post", "ad") else "post",
      title=title,
      body=body,
      media_type=media_type,
      media_path=media_path,
      cta_label=cta_label,
      cta_url=cta_url,
      created_by=admin.get("email") or "admin",
  )
  db.log_activity(admin["uid"], admin["email"], "ADMIN_POST_CREATED", file_name=title[:60], file_type=kind, status="ok")
  return {"post": _serialize_post(post)}


@app.post("/api/admin/posts/{post_id}/toggle")
def admin_toggle_post(post_id: int, active: int = 1, admin: dict = Depends(_require_admin)):
  db.toggle_post_active(post_id, active)
  db.log_activity(admin["uid"], admin["email"], "ADMIN_POST_TOGGLED", file_name=f"post#{post_id}", status="active" if active else "paused")
  return {"ok": True}


@app.delete("/api/admin/posts/{post_id}")
def admin_delete_post(post_id: int, admin: dict = Depends(_require_admin)):
  deleted = db.delete_post_ad(post_id)
  if not deleted:
    raise HTTPException(status_code=404, detail="Post not found.")
  if deleted.get("media_path") and os.path.exists(deleted["media_path"]):
    try:
      os.remove(deleted["media_path"])
    except Exception:
      pass
  db.log_activity(admin["uid"], admin["email"], "ADMIN_POST_DELETED", file_name=deleted.get("title"), status="deleted")
  return {"ok": True}


# --- DEPLOY HUB (HOST ANY WEBSITE ZIP/HTML & INSTANT-TOKEN PYTHON BOTS) ---
def _serialize_project(p: dict) -> dict:
  item = dict(p)
  if item["kind"] == "bot":
    item["live_status"] = get_bot_live_status(item["id"])
    item["masked_token"] = mask_token(item.get("bot_token") or "")
    item["url_path"] = ""
    uname = (item.get("bot_username") or "").lstrip("@")
    item["bot_url"] = f"https://t.me/{uname}" if uname else ""
  else:
    item["live_status"] = "live"
    item["masked_token"] = ""
    item["url_path"] = f"/sites/{item['slug']}/"
    item["bot_url"] = ""
  item.pop("bot_token", None)
  return item


def _owner_key(user: dict) -> str:
  return "admin" if user.get("role") == "admin" else f"web:{user['uid']}"


def _deploy_site_core(name: str, html_code: str, fname: str | None, raw: bytes | None, actor: dict) -> dict:
  if raw and len(raw) > 25 * 1024 * 1024:
    raise HTTPException(status_code=400, detail="Website archive must be 25 MB or smaller.")
  owner = _owner_key(actor)
  requested_slug = safe_slug(name or (os.path.splitext(os.path.basename(fname or "site"))[0]), "site")
  if requested_slug == "reel-downloader-by-shivam" and owner != "admin":
    requested_slug = f"{requested_slug}-{actor['uid']}"
  existing = db.get_deployed_project(f"site_{requested_slug}")
  if existing and owner != "admin" and existing.get("owner_id") not in ("", owner):
    requested_slug = f"{requested_slug}-{actor['uid']}"
  final_name = name.strip() or requested_slug
  try:
    info = deploy_static_site(HOSTED_SITES_DIR, requested_slug, filename=fname, content_bytes=raw, html_code=html_code)
  except Exception as e:
    raise HTTPException(status_code=400, detail=str(e)[:200])
  proj = db.save_deployed_project(
      project_id=f"site_{info['slug']}",
      kind="site",
      name=final_name,
      slug=info["slug"],
      project_dir=info["site_dir"],
      entry_file="index.html",
      status="live",
      owner_id=owner,
  )
  ev = "ADMIN_SITE_DEPLOYED" if owner == "admin" else "USER_SITE_DEPLOYED"
  db.log_activity(actor["uid"], actor.get("email", owner), ev, file_name=info["slug"], status="live", metadata=f"files={info['files_count']}")
  return {"project": _serialize_project(proj), "url_path": info["url_path"]}


def _deploy_bot_core(
    name: str,
    bot_token: str,
    code_text: str,
    auto_start: bool,
    fname: str | None,
    raw: bytes | None,
    actor: dict,
) -> dict:
  if raw and len(raw) > 25 * 1024 * 1024:
    raise HTTPException(status_code=400, detail="Bot archive must be 25 MB or smaller.")
  owner = _owner_key(actor)
  has_custom_code = bool((raw and fname) or (code_text or "").strip())
  if has_custom_code and owner != "admin":
    raise HTTPException(
        status_code=403,
        detail="Uploading custom .py/.zip bot code requires Administrator authorization. Leave code/file empty to launch an instant Starter Bot, or sign in via Admin Portal.",
    )
  pid_id = f"bot_{uuid.uuid4().hex[:8]}"
  meta = verify_telegram_bot_token(bot_token)
  bname = name.strip() or (f"@{meta['username']}" if meta.get("username") else "") or (meta.get("first_name") or "HostedBot")
  try:
    info = prepare_python_bot(
        HOSTED_BOTS_DIR, pid_id, bname, bot_token, filename=fname, content_bytes=raw, code_text=code_text
    )
    os_pid = 0
    st = "stopped"
    if auto_start:
      os_pid = start_bot_process(pid_id, info["bot_dir"], info["entry_file"], bot_token, bname)
      st = "running"
  except Exception as e:
    raise HTTPException(status_code=400, detail=str(e)[:200])

  proj = db.save_deployed_project(
      project_id=pid_id,
      kind="bot",
      name=bname,
      slug=info["slug"],
      project_dir=info["bot_dir"],
      entry_file=info["entry_file"],
      bot_token=bot_token.strip(),
      status=st,
      pid=os_pid,
      owner_id=owner,
      bot_username=meta.get("username") or "",
  )
  ev = "ADMIN_BOT_DEPLOYED" if owner == "admin" else "USER_BOT_DEPLOYED"
  db.log_activity(actor["uid"], actor.get("email", owner), ev, file_name=bname, status=st, metadata=f"entry={info['entry_file']}")
  return {"project": _serialize_project(proj)}


# Public / Workspace Deploy Hub Routes
@app.get("/api/deploy/list")
def workspace_deploy_list(user: dict | None = Depends(_get_current_user)):
  all_projects = db.list_deployed_projects()
  if user and user.get("role") == "admin":
    return {"projects": [_serialize_project(p) for p in all_projects]}
  owner = _owner_key(user) if user else None
  visible = [
      _serialize_project(p)
      for p in all_projects
      if p.get("kind") == "site" or (owner and p.get("owner_id") == owner)
  ]
  return {"projects": visible}


@app.post("/api/deploy/site")
async def workspace_deploy_site(
    name: str = Form(default=""),
    html_code: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    user: dict = Depends(_require_user),
):
  raw = await file.read() if file else None
  fname = file.filename if file else None
  return _deploy_site_core(name, html_code, fname, raw, user)


@app.post("/api/deploy/bot")
async def workspace_deploy_bot(
    name: str = Form(default=""),
    bot_token: str = Form(...),
    code_text: str = Form(default=""),
    auto_start: bool = Form(default=True),
    file: UploadFile | None = File(default=None),
    user: dict = Depends(_require_user),
):
  raw = await file.read() if file else None
  fname = file.filename if file else None
  return _deploy_bot_core(name, bot_token, code_text, auto_start, fname, raw, user)


@app.post("/api/deploy/bots/{project_id}/action")
def workspace_bot_action(project_id: str, req: JobActionReq, user: dict = Depends(_require_user)):
  proj = db.get_deployed_project(project_id)
  if not proj or proj["kind"] != "bot":
    raise HTTPException(status_code=404, detail="Hosted bot not found.")
  if user.get("role") != "admin" and proj.get("owner_id") != _owner_key(user):
    raise HTTPException(status_code=403, detail="Only the project owner or admin can control this bot.")
  act = req.action.lower()
  if act == "stop":
    stop_bot_process(project_id)
    db.update_deployed_status(project_id, "stopped", 0)
  elif act in ("start", "restart"):
    os_pid = start_bot_process(project_id, proj["project_dir"], proj["entry_file"], proj["bot_token"], proj["name"])
    db.update_deployed_status(project_id, "running", os_pid)
  else:
    raise HTTPException(status_code=400, detail="Unsupported action (start, stop, restart).")
  return {"project": _serialize_project(db.get_deployed_project(project_id))}


@app.get("/api/deploy/bots/{project_id}/logs")
def workspace_bot_logs(project_id: str, user: dict = Depends(_require_user)):
  proj = db.get_deployed_project(project_id)
  if not proj:
    raise HTTPException(status_code=404, detail="Project not found.")
  if user.get("role") != "admin" and proj.get("owner_id") != _owner_key(user):
    raise HTTPException(status_code=403, detail="Only the project owner or admin can view logs.")
  return {"logs": read_bot_logs(proj["project_dir"]), "live_status": get_bot_live_status(project_id)}


@app.delete("/api/deploy/{project_id}")
def workspace_delete_project(project_id: str, user: dict = Depends(_require_user)):
  proj = db.get_deployed_project(project_id)
  if not proj:
    raise HTTPException(status_code=404, detail="Project not found.")
  if user.get("role") != "admin" and (proj.get("owner_id") != _owner_key(user) or project_id in ("site_reel-downloader-by-shivam", "site_resume-shivam")):
    raise HTTPException(status_code=403, detail="Only the project owner or admin can delete this project.")
  deleted = db.delete_deployed_project(project_id)
  if deleted["kind"] == "bot":
    stop_bot_process(project_id)
  if deleted.get("project_dir") and os.path.exists(deleted["project_dir"]):
    shutil.rmtree(deleted["project_dir"], ignore_errors=True)
  db.log_activity(user["uid"], user.get("email", ""), "PROJECT_DELETED", file_name=deleted.get("name"), status="deleted")
  return {"ok": True}


# Strict Admin Deploy Hub Routes (Preserved)
@app.get("/api/admin/deploy/list")
def admin_deploy_list(admin: dict = Depends(_require_admin)):
  return {"projects": [_serialize_project(p) for p in db.list_deployed_projects()]}


@app.post("/api/admin/deploy/site")
async def admin_deploy_site(
    name: str = Form(...),
    html_code: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    admin: dict = Depends(_require_admin),
):
  raw = await file.read() if file else None
  fname = file.filename if file else None
  return _deploy_site_core(name, html_code, fname, raw, admin)


@app.post("/api/admin/deploy/bot")
async def admin_deploy_bot(
    name: str = Form(...),
    bot_token: str = Form(...),
    code_text: str = Form(default=""),
    auto_start: bool = Form(default=True),
    file: UploadFile | None = File(default=None),
    admin: dict = Depends(_require_admin),
):
  raw = await file.read() if file else None
  fname = file.filename if file else None
  return _deploy_bot_core(name, bot_token, code_text, auto_start, fname, raw, admin)


@app.post("/api/admin/deploy/bots/{project_id}/action")
def admin_bot_action(project_id: str, req: JobActionReq, admin: dict = Depends(_require_admin)):
  return workspace_bot_action(project_id, req, admin)


@app.get("/api/admin/deploy/bots/{project_id}/logs")
def admin_bot_logs(project_id: str, admin: dict = Depends(_require_admin)):
  return workspace_bot_logs(project_id, admin)


@app.delete("/api/admin/deploy/{project_id}")
def admin_delete_project(project_id: str, admin: dict = Depends(_require_admin)):
  return workspace_delete_project(project_id, admin)


@app.on_event("startup")
def _auto_resume_hosted_bots():
  # Auto-register and renew the flagship 3D website & Resume Shivam site in the Deploy Hub
  dist_dir = os.path.join(BASE_DIR, "web", "dist")
  if os.path.isdir(dist_dir) and os.path.exists(os.path.join(dist_dir, "index.html")):
    target_dir = os.path.join(HOSTED_SITES_DIR, "reel-downloader-by-shivam")
    shutil.copytree(dist_dir, target_dir, dirs_exist_ok=True)
    db.save_deployed_project(
        project_id="site_reel-downloader-by-shivam",
        kind="site",
        name="ReelTube by Shivam — Reels Downloader & PDF Studio",
        slug="reel-downloader-by-shivam",
        project_dir=target_dir,
        entry_file="index.html",
        status="live",
    )

  resume_site_dir = os.path.join(HOSTED_SITES_DIR, "resume-shivam")
  os.makedirs(resume_site_dir, exist_ok=True)
  with open(os.path.join(resume_site_dir, "index.html"), "w", encoding="utf-8") as rf:
    rf.write(render_resume_site_html())
  db.save_deployed_project(
      project_id="site_resume-shivam",
      kind="site",
      name="Resume Shivam — Contact @developershivvam",
      slug="resume-shivam",
      project_dir=resume_site_dir,
      entry_file="index.html",
      status="live",
  )

  # Auto-seed Official Showcase Video Ad if no posts/ads exist yet so Video Ad + analytics are immediately live
  if not db.list_posts_ads(active_only=False, limit=1):
    promo_src = next(
        (
            p
            for p in (
                os.path.join(BASE_DIR, "web", "public", "promo-shivam.mp4"),
                os.path.join(dist_dir, "promo-shivam.mp4"),
            )
            if os.path.exists(p)
        ),
        "",
    )
    if promo_src:
      promo_dest = os.path.join(POSTS_MEDIA_DIR, "promo-shivam-official.mp4")
      shutil.copy2(promo_src, promo_dest)
      db.create_post_ad(
          kind="ad",
          title="ReelTube by Shivam — Official Video Ad & Bot Showcase",
          body="Watch the ReelTube 3D Studio showcase: HD Reels/Shorts downloads with synced stereo audio, 17-tool PDF/Word Studio, ZIP Site & Bot Deploy Hub, and @Reeldownlaoderbyshivam27_bot.",
          media_type="video",
          media_path=promo_dest,
          cta_label="Open @Reeldownlaoderbyshivam27_bot",
          cta_url="https://t.me/Reeldownlaoderbyshivam27_bot",
          created_by="system",
      )

  for proj in db.list_deployed_projects():
    if proj.get("kind") == "bot" and proj.get("status") == "running" and proj.get("bot_token"):
      try:
        ep = os.path.join(proj["project_dir"], proj["entry_file"])
        if os.path.exists(ep):
          os_pid = start_bot_process(proj["id"], proj["project_dir"], proj["entry_file"], proj["bot_token"], proj["name"])
          db.update_deployed_status(proj["id"], "running", os_pid)
      except Exception:
        pass


# --- HOSTED STATIC WEBSITES ---
@app.get("/resume-shivam")
@app.get("/resume-shivam/")
def serve_resume_shivam_shortcut():
  from fastapi.responses import HTMLResponse
  return HTMLResponse(content=render_resume_site_html())


@app.get("/sites/{slug}")
@app.get("/sites/{slug}/{sub_path:path}")
def serve_hosted_site(slug: str, sub_path: str = ""):
  clean_slug = sanitize_filename(slug, "site")
  site_root = os.path.abspath(os.path.join(HOSTED_SITES_DIR, clean_slug))
  if clean_slug == "resume-shivam" and (not sub_path.lstrip("/") or sub_path.lstrip("/") == "index.html"):
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=render_resume_site_html())
  if not os.path.isdir(site_root):
    raise HTTPException(status_code=404, detail="Hosted site not found.")
  rel = sub_path.lstrip("/") or "index.html"
  candidate = os.path.abspath(os.path.join(site_root, rel))
  if not candidate.startswith(site_root + os.sep) and candidate != site_root:
    raise HTTPException(status_code=403, detail="Forbidden path.")
  if os.path.isfile(candidate):
    return FileResponse(candidate)
  index_fp = os.path.join(site_root, "index.html")
  if os.path.isfile(index_fp):
    return FileResponse(index_fp)
  raise HTTPException(status_code=404, detail="File not found.")


WEB_DIST_DIR = os.path.join(BASE_DIR, "web", "dist")
if os.path.isdir(WEB_DIST_DIR):
  from fastapi.staticfiles import StaticFiles
  assets_dir = os.path.join(WEB_DIST_DIR, "assets")
  if os.path.isdir(assets_dir):
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

  ROUTE_SEO_META = {
      "downloader": (
          "ReelTube Downloader by Shivam — Instagram Reels, YouTube Shorts & TeraBox HD",
          "Download public Instagram Reels with synced audio, YouTube Shorts, TikTok, Facebook, X & TeraBox videos in HD via ReelTube by Shivam.",
          "https://reels-bot-production-7f787b35.up.railway.app/downloader",
      ),
      "pdf-studio": (
          "ReelTube PDF & Word Studio — Merge PDFs, Back-to-Back Combiner & Word Converter",
          "Merge PDFs sequentially or back-to-back duplex, convert Word (.docx) to/from PDF, rotate, split, watermark, compress & lock PDFs free on ReelTube by Shivam.",
          "https://reels-bot-production-7f787b35.up.railway.app/pdf-studio",
      ),
      "deploy-hub": (
          "ReelTube Deploy Hub — Host Any Website (.ZIP) & Telegram Bot (BOT_TOKEN + ZIP)",
          "Import any website .zip or .html package for an instant live URL, or host a live Python Telegram Bot using BOT_TOKEN + .zip on ReelTube Deploy Hub.",
          "https://reels-bot-production-7f787b35.up.railway.app/deploy-hub",
      ),
      "developer": (
          "Developer Skills — SHIVAM YADAV (SHIVAM DEVELOPER) | ReelTube",
          "Technical and cybersecurity skills of SHIVAM YADAV: Cybersecurity, SIEM, Full-Stack Web, Python, Node.js, Databases & Cloud Deployment.",
          "https://reels-bot-production-7f787b35.up.railway.app/developer",
      ),
  }

  _SPA_HTML_CACHE: dict[str, str] = {}
  _INDEX_FILE = os.path.join(WEB_DIST_DIR, "index.html")
  if os.path.isfile(_INDEX_FILE):
    import html as _html
    import re as _re
    with open(_INDEX_FILE, "r", encoding="utf-8") as _f:
      _BASE_HTML = _f.read()
    _SPA_HTML_CACHE[""] = _BASE_HTML
    for _rkey, (_r_title, _r_desc, _r_canon) in ROUTE_SEO_META.items():
      _h = _re.sub(r"<title>.*?</title>", f"<title>{_html.escape(_r_title)}</title>", _BASE_HTML, count=1, flags=_re.S)
      _h = _re.sub(r'<link rel="canonical" href="[^"]*"\s*/?>', f'<link rel="canonical" href="{_r_canon}" />', _h, count=1)
      _h = _re.sub(r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{_html.escape(_r_desc)}" />', _h, count=1)
      _SPA_HTML_CACHE[_rkey] = _h

  @app.get("/{full_path:path}")
  async def serve_frontend(full_path: str):
    if full_path.startswith("api/"):
      raise HTTPException(status_code=404, detail="API route not found.")
    clean_p = full_path.strip("/")
    candidate = os.path.join(WEB_DIST_DIR, clean_p) if clean_p else ""
    if candidate and os.path.isfile(candidate) and os.path.abspath(candidate).startswith(os.path.abspath(WEB_DIST_DIR)):
      return FileResponse(candidate, headers={"Cache-Control": "public, max-age=3600"})
    from fastapi.responses import HTMLResponse
    cached_html = _SPA_HTML_CACHE.get(clean_p.lower()) or _SPA_HTML_CACHE.get("")
    if cached_html is not None:
      return HTMLResponse(
          content=cached_html,
          headers={"Cache-Control": "public, max-age=120, stale-while-revalidate=600"},
      )
    return FileResponse(_INDEX_FILE)
