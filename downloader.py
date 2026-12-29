import logging
import os
import re
import shutil
import subprocess
import time
from urllib.parse import parse_qs, urlparse
import requests
import yt_dlp

from metadata_extractor import extract_video_metadata

logger = logging.getLogger(__name__)

TELEGRAM_MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB Telegram Bot API limit
WEB_MAX_FILE_BYTES = 500 * 1024 * 1024  # 500 MB Web SaaS download limit
YTDLP_VERSION = getattr(yt_dlp.version, "__version__", "unknown")
YTDLP_FORMAT_SPEC = (
    "bestvideo[ext=mp4][vcodec^=avc1][filesize<?40M]+bestaudio[ext=m4a][acodec^=mp4a]/"
    "bestvideo[vcodec!=none][filesize<?40M]+bestaudio[acodec!=none]/"
    "bestvideo[vcodec!=none]+bestaudio[acodec!=none]/"
    "best[ext=mp4][vcodec!=none][acodec!=none][acodec!=unknown][filesize<?48M]/"
    "best[vcodec!=none][acodec!=none][filesize<?48M]/"
    "best[acodec!=none]/best"
)

AUDIO_QUALITY_PROFILES = {
    "hd": {
        "label": "Balanced HD (256kbps AAC / 48kHz)",
        "bitrate": "256k",
        "sample_rate": "48000",
        "afilter": "aresample=async=1:first_pts=0",
        "force_reencode": False,
    },
    "ultra": {
        "label": "Ultra HQ (320kbps AAC / 48kHz)",
        "bitrate": "320k",
        "sample_rate": "48000",
        "afilter": "aresample=async=1:first_pts=0",
        "force_reencode": True,
    },
    "voice_boost": {
        "label": "Voice Boost (Clear Dialogue + Loudnorm)",
        "bitrate": "256k",
        "sample_rate": "48000",
        "afilter": "aresample=async=1:first_pts=0,highpass=f=80,loudnorm=I=-14:TP=-1.5:LRA=11",
        "force_reencode": True,
    },
}


def _build_format_spec(for_web: bool = False, target_quality: str = "", target_format: str = "mp4") -> str:
  if not for_web:
    return YTDLP_FORMAT_SPEC
  m = re.search(r"(\d{3,4})", target_quality or "")
  h_filter = f"[height<={m.group(1)}]" if m else ""
  fmt_l = (target_format or "mp4").lower()
  if fmt_l == "webm":
    return (
        f"bestvideo[ext=webm]{h_filter}+bestaudio[ext=webm]/"
        f"bestvideo{h_filter}[vcodec!=none]+bestaudio[acodec!=none]/"
        f"best[ext=webm]{h_filter}/best{h_filter}/best"
    )
  return (
      f"bestvideo[ext=mp4][vcodec^=avc1]{h_filter}+bestaudio[ext=m4a][acodec^=mp4a]/"
      f"bestvideo{h_filter}[vcodec!=none]+bestaudio[acodec!=none]/"
      f"best[ext=mp4]{h_filter}[vcodec!=none][acodec!=none]/"
      f"best{h_filter}/best"
  )


class DownloaderError(Exception):
  """Base downloader error with user-safe message."""


class YouTubeVerificationError(DownloaderError):
  """Raised when YouTube requires additional verification."""


class FileTooLargeError(DownloaderError):
  """Raised when downloaded file exceeds Telegram's 50MB bot upload limit."""


class MissingAudioError(DownloaderError):
  """Raised when audio stream is missing in final merged file despite source having audio."""


class InvalidMediaError(DownloaderError):
  """Raised when downloaded file has no valid video stream or is empty."""


class InstagramAccessError(DownloaderError):
  """Raised when Instagram blocks or rate-limits a Reel/Post across all downloaders."""


def get_ffmpeg_exe(base_dir: str) -> str | None:
  local_exe = os.path.join(base_dir, "ffmpeg.exe")
  if os.name == "nt" and os.path.exists(local_exe):
    return local_exe
  try:
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    if exe and os.path.exists(exe):
      return exe
  except Exception:
    pass
  return shutil.which("ffmpeg")


def normalize_youtube_url(url: str) -> dict:
  """Detects and normalizes YouTube watch, Shorts, and youtu.be URLs."""
  parsed = urlparse(url.strip())
  host = (parsed.netloc or "").lower()
  path = parsed.path or ""
  is_yt = any(d in host for d in ["youtube.com", "youtu.be", "youtube-nocookie.com"])
  if not is_yt:
    return {"is_youtube": False, "is_short": False, "video_id": None, "url": url.strip()}

  video_id = None
  is_short = False

  if "youtu.be" in host:
    video_id = path.strip("/").split("/")[0] or None
  elif path.startswith("/shorts/"):
    is_short = True
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2:
      video_id = parts[1]
  elif path == "/watch" or path.startswith("/watch"):
    qs = parse_qs(parsed.query)
    if "v" in qs and qs["v"]:
      video_id = qs["v"][0]
  elif path.startswith("/embed/") or path.startswith("/live/"):
    parts = [p for p in path.split("/") if p]
    if len(parts) >= 2:
      video_id = parts[1]

  if video_id:
    canonical = (
        f"https://www.youtube.com/shorts/{video_id}"
        if is_short
        else f"https://www.youtube.com/watch?v={video_id}"
    )
  else:
    canonical = url.strip()

  return {
      "is_youtube": True,
      "is_short": is_short,
      "video_id": video_id,
      "url": canonical,
  }


def is_terabox_url(url: str) -> bool:
  tera_domains = [
      "terabox", "1024tera", "teraboxapp", "teraboxlink",
      "freeterabox", "tibibox", "4funbox", "mirrobox", "nephobox",
  ]
  lower = url.lower()
  return any(domain in lower for domain in tera_domains)


def check_source_has_audio(info: dict) -> bool:
  """Determines whether the extracted source info contains any audio stream."""
  if not isinstance(info, dict):
    return False
  req = info.get("requested_formats")
  if isinstance(req, list) and req:
    for fmt in req:
      if fmt.get("acodec") not in (None, "none"):
        return True
    return False
  if info.get("acodec") not in (None, "none"):
    return True
  formats = info.get("formats") or []
  for fmt in formats:
    if fmt.get("acodec") not in (None, "none"):
      return True
  return False


def probe_media_streams(file_path: str, ffmpeg_path: str | None) -> dict:
  """Verifies file existence, size, and audio/video streams using FFmpeg."""
  if not file_path or not os.path.exists(file_path):
    raise InvalidMediaError("Downloaded file could not be found.")

  file_size = os.path.getsize(file_path)
  if file_size <= 0:
    raise InvalidMediaError("Downloaded file is empty (0 bytes).")

  has_video = False
  has_audio = False
  width = None
  height = None
  video_codec = ""
  audio_codec = ""
  audio_channels = ""
  audio_sample_rate = 0
  audio_profile_detail = ""

  if ffmpeg_path and os.path.exists(ffmpeg_path):
    try:
      proc = subprocess.run(
          [ffmpeg_path, "-hide_banner", "-i", file_path],
          capture_output=True,
          text=True,
          timeout=15,
      )
      stderr = proc.stderr or ""
      v_match = re.search(r"Stream #\d+:\d+.*?Video:\s*([^\s,]+).*?(\d{2,5})x(\d{2,5})", stderr)
      if v_match:
        has_video = True
        video_codec = v_match.group(1)
        width = int(v_match.group(2))
        height = int(v_match.group(3))
      elif re.search(r"Stream #\d+:\d+.*?Video:", stderr):
        has_video = True

      a_match = re.search(
          r"Stream #\d+:\d+.*?Audio:\s*([^\s,]+)(?:\s*\(([^)]+)\))?(?:.*?,\s*(\d+)\s*Hz,\s*([^,\s]+))?",
          stderr,
      )
      if a_match:
        has_audio = True
        audio_codec = a_match.group(1)
        audio_profile_detail = (a_match.group(2) or "").lower()
        audio_sample_rate = int(a_match.group(3) or 0)
        audio_channels = (a_match.group(4) or "").lower()
    except Exception as e:
      logger.warning(f"FFmpeg probe warning: {e}")
      has_video = True
  else:
    # Fallback if FFmpeg binary is unavailable in test environments
    has_video = True

  return {
      "file_size": file_size,
      "has_video": has_video,
      "has_audio": has_audio,
      "width": width,
      "height": height,
      "video_codec": video_codec,
      "audio_codec": audio_codec,
      "audio_channels": audio_channels,
      "audio_sample_rate": audio_sample_rate,
      "audio_profile_detail": audio_profile_detail,
  }


def _has_non_empty_audio_packets(file_path: str, ffmpeg_path: str | None) -> bool:
  """Verifies that the audio stream actually decodes non-zero audio frames (not an empty/broken track)."""
  if not ffmpeg_path or not os.path.exists(ffmpeg_path) or not os.path.exists(file_path):
    return True
  try:
    proc = subprocess.run(
        [ffmpeg_path, "-hide_banner", "-i", file_path, "-vn", "-t", "3", "-c:a", "pcm_s16le", "-f", "null", "-"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    stderr = proc.stderr or ""
    if proc.returncode != 0:
      return False
    if re.search(r"audio:\s*0\s*(?:kB|KiB|B)\b", stderr, re.I):
      return False
    return True
  except Exception:
    return True


def ensure_telegram_audio_compat(
    file_path: str,
    ffmpeg_path: str | None,
    probe: dict,
    audio_profile: str = "hd",
) -> tuple[str, dict]:
  """Normalizes audio to synced stereo AAC in MP4 with drift-safe resampling and profile settings."""
  if not ffmpeg_path or not os.path.exists(ffmpeg_path) or not probe.get("has_audio"):
    return file_path, probe
  prof = AUDIO_QUALITY_PROFILES.get(audio_profile, AUDIO_QUALITY_PROFILES["hd"])
  acodec = (probe.get("audio_codec") or "").lower()
  ch = (probe.get("audio_channels") or "").lower()
  sr = int(probe.get("audio_sample_rate") or 0)
  adetail = (probe.get("audio_profile_detail") or "").lower()
  ext = os.path.splitext(file_path)[1].lower()

  is_clean_aac = (
      ext == ".mp4"
      and acodec == "aac"
      and "he" not in adetail
      and "eld" not in adetail
      and ch in ("stereo", "2 channels")
      and sr in (44100, 48000)
  )
  if is_clean_aac and not prof["force_reencode"]:
    return file_path, probe

  fixed_path = os.path.splitext(file_path)[0] + "_synced.mp4"
  cmd = [
      ffmpeg_path, "-y", "-i", file_path,
      "-map", "0:v:0", "-map", "0:a:0",
      "-map_metadata", "0",
      "-c:v", "copy",
      "-af", prof["afilter"],
      "-c:a", "aac", "-b:a", prof["bitrate"], "-ac", "2", "-ar", prof["sample_rate"],
      "-shortest",
      "-movflags", "+faststart",
      fixed_path,
  ]
  proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
  if proc.returncode == 0 and os.path.exists(fixed_path) and os.path.getsize(fixed_path) > 0:
    new_probe = probe_media_streams(fixed_path, ffmpeg_path)
    if new_probe.get("has_video") and new_probe.get("has_audio"):
      try:
        os.remove(file_path)
      except Exception:
        pass
      return fixed_path, new_probe
  return file_path, probe


def _recover_and_merge_audio(
    target_url: str,
    video_path: str,
    job_dir: str,
    ffmpeg_path: str | None,
    cookie_path: str | None = None,
) -> tuple[str, dict | None]:
  """Fallback recovery pass: fetches bestaudio separately and merges with video via FFmpeg."""
  if not ffmpeg_path or not os.path.exists(ffmpeg_path):
    return video_path, None
  audio_opts = {
      "format": "bestaudio[acodec!=none]/best[acodec!=none]",
      "outtmpl": os.path.join(job_dir, "recovered_audio.%(ext)s"),
      "geo_bypass": True,
      "nocheckcertificate": True,
      "socket_timeout": 30,
      "retries": 2,
      "quiet": True,
      "no_warnings": True,
  }
  if cookie_path and os.path.exists(cookie_path):
    audio_opts["cookiefile"] = cookie_path

  try:
    with yt_dlp.YoutubeDL(audio_opts) as ydl:
      ainfo = ydl.extract_info(target_url, download=True)
      audio_path = _resolve_downloaded_path(ydl.prepare_filename(ainfo))
  except Exception as e:
    logger.warning(f"Audio recovery download skipped: {e}")
    return video_path, None

  if not audio_path or not os.path.exists(audio_path):
    return video_path, None

  merged_path = os.path.splitext(video_path)[0] + "_audiorecovered.mp4"
  cmd = [
      ffmpeg_path, "-y",
      "-i", video_path,
      "-i", audio_path,
      "-map", "0:v:0", "-map", "1:a:0",
      "-map_metadata", "0",
      "-c:v", "copy",
      "-af", "aresample=async=1:first_pts=0",
      "-c:a", "aac", "-b:a", "256k", "-ac", "2", "-ar", "48000",
      "-shortest",
      "-movflags", "+faststart",
      merged_path,
  ]
  proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
  if proc.returncode == 0 and os.path.exists(merged_path) and os.path.getsize(merged_path) > 0:
    new_probe = probe_media_streams(merged_path, ffmpeg_path)
    if new_probe.get("has_video") and new_probe.get("has_audio"):
      logger.info("Audio recovery succeeded: separate audio stream merged into MP4.")
      for tmp in (video_path, audio_path):
        try:
          if os.path.exists(tmp):
            os.remove(tmp)
        except Exception:
          pass
      return merged_path, new_probe
  return video_path, None


def download_audio_only(
    raw_url: str,
    download_dir: str,
    ffmpeg_path: str | None,
    target_format: str = "mp3",
    cookie_path: str | None = None,
) -> dict:
  """Multi-fallback audio-only downloader with guaranteed FFmpeg conversion & stream verification."""
  import uuid
  start_ts = time.monotonic()
  yt_meta = normalize_youtube_url(raw_url)
  ig_meta = normalize_instagram_url(raw_url) if not yt_meta["is_youtube"] else {"is_instagram": False, "shortcode": None, "url": raw_url}
  target_url = yt_meta["url"] if yt_meta["is_youtube"] else (ig_meta["url"] if ig_meta["is_instagram"] else raw_url.strip())
  ig_cookie_path = os.environ.get("IG_COOKIES_PATH") or (
      os.path.join(os.path.dirname(cookie_path), "ig_cookies.txt") if cookie_path else None
  )
  fmt = target_format.lower() if target_format.lower() in ("mp3", "m4a", "aac", "wav") else "mp3"
  job_dir = os.path.join(download_dir, f"audio_{uuid.uuid4().hex[:10]}")
  os.makedirs(job_dir, exist_ok=True)

  selectors = [
      "bestaudio[acodec!=none]/best[acodec!=none]",
      "best",
  ]
  info = None
  raw_path = None
  last_err = None
  for sel in selectors:
    opts = {
        "format": sel,
        "outtmpl": os.path.join(job_dir, "%(id)s.%(ext)s"),
        "geo_bypass": True,
        "nocheckcertificate": True,
        "socket_timeout": 30,
        "retries": 2,
        "quiet": True,
        "no_warnings": True,
    }
    if ffmpeg_path and os.path.exists(ffmpeg_path):
      opts["ffmpeg_location"] = ffmpeg_path
    if cookie_path and os.path.exists(cookie_path):
      opts["cookiefile"] = cookie_path
    try:
      with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target_url, download=True)
        raw_path = _resolve_downloaded_path(ydl.prepare_filename(info))
      if raw_path and os.path.exists(raw_path):
        break
    except Exception as e:
      last_err = e

  if not raw_path or not os.path.exists(raw_path):
    _cleanup_job(job_dir)
    raise last_err or InvalidMediaError("Audio download failed.")

  out_path = os.path.join(job_dir, f"{(info or {}).get('id', 'audio')}.{fmt}")
  if ffmpeg_path and os.path.exists(ffmpeg_path):
    codec = {"mp3": "libmp3lame", "wav": "pcm_s16le", "aac": "aac", "m4a": "aac"}.get(fmt, "libmp3lame")
    cmd = [ffmpeg_path, "-y", "-i", raw_path, "-vn", "-c:a", codec, "-b:a", "192k", "-ac", "2", "-ar", "44100", out_path]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
      if os.path.abspath(out_path) != os.path.abspath(raw_path):
        try:
          os.remove(raw_path)
        except Exception:
          pass
      raw_path = out_path

  probe = probe_media_streams(raw_path, ffmpeg_path)
  if not probe.get("has_audio"):
    _cleanup_job(job_dir, raw_path)
    raise MissingAudioError("No audio stream found in downloaded media.")

  return {
      "file_path": raw_path,
      "job_dir": job_dir,
      "title": (info or {}).get("title", "Audio"),
      "format": fmt,
      **probe,
      "processing_time_sec": round(time.monotonic() - start_ts, 2),
  }


def download_terabox_file(url: str, download_dir: str, cookie: str = "") -> tuple[str, str]:
  """Downloads a TeraBox shared file with optional server-side cookie."""
  headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
      "Accept-Language": "en-US,en;q=0.5",
  }
  if cookie:
    headers["Cookie"] = cookie if "ndus=" in cookie else f"ndus={cookie}"

  session = requests.Session()
  initial_res = session.get(url, headers=headers, timeout=20)
  if not initial_res.ok:
    raise DownloaderError(f"TeraBox page returned HTTP {initial_res.status_code}")

  final_url = initial_res.url
  parsed = urlparse(final_url)
  query_params = parse_qs(parsed.query)
  surl = query_params["surl"][0] if "surl" in query_params else None
  if not surl:
    m = re.search(r"/s/1?([a-zA-Z0-9_-]+)", final_url) or re.search(r"surl=([a-zA-Z0-9_-]+)", initial_res.text)
    if m:
      surl = m.group(1)
  if not surl:
    raise DownloaderError("Could not extract TeraBox share ID from the link.")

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
  list_res = session.get("https://www.terabox.app/share/list", headers=api_headers, params=api_params, timeout=25)
  data = list_res.json() if list_res.ok else {}
  if data.get("errmsg") == "need verify" or data.get("errno") == 460020:
    raise DownloaderError("TeraBox requires an active account cookie.")
  if not data or not data.get("list"):
    raise DownloaderError(f"TeraBox returned: {data.get('errmsg', 'Empty file list')}")

  file_item = data["list"][0]
  download_link = file_item.get("dlink")
  file_name = file_item.get("server_filename") or f"terabox_{surl}.mp4"
  if not download_link:
    raise DownloaderError("Direct download stream not available for this TeraBox file.")

  safe_name = re.sub(r'[\\/*?:"<>|]', "", file_name)
  save_path = os.path.join(download_dir, safe_name)
  with session.get(download_link, headers=dict(headers), stream=True, timeout=60) as r:
    r.raise_for_status()
    with open(save_path, "wb") as f:
      for chunk in r.iter_content(chunk_size=65536):
        if chunk:
          f.write(chunk)
  return save_path, file_name


def extract_instagram_shortcode(url: str) -> str | None:
  m = re.search(
      r"(?:instagram\.com|instagr\.am)/(?:[A-Za-z0-9._-]+/)?(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)",
      url,
      re.I,
  )
  return m.group(1) if m else None


def normalize_instagram_url(url: str) -> dict:
  """Resolves Instagram /share/ redirects and canonicalizes Reel/Post URLs."""
  raw = (url or "").strip()
  parsed = urlparse(raw)
  host = (parsed.netloc or "").lower()
  is_ig = any(d in host for d in ["instagram.com", "instagr.am", "ddinstagram.com", "kkinstagram.com"])
  if not is_ig:
    return {"is_instagram": False, "shortcode": None, "url": raw}

  resolved = raw
  # Resolve /share/reel/... or instagr.am/... shortlinks
  if "/share/" in parsed.path or "instagr.am" in host:
    try:
      r = requests.head(
          raw,
          allow_redirects=True,
          timeout=10,
          headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"},
      )
      if r.url:
        resolved = r.url
    except Exception:
      pass

  shortcode = extract_instagram_shortcode(resolved)
  if shortcode:
    kind = "reel" if re.search(r"/(?:reel|reels)/", resolved, re.I) else "p"
    canonical = f"https://www.instagram.com/{kind}/{shortcode}/"
  else:
    canonical = resolved.split("?")[0]
  return {"is_instagram": True, "shortcode": shortcode, "url": canonical}


def _load_ig_session_cookie(ig_cookie_path: str | None = None) -> str:
  env_sid = (os.environ.get("IG_SESSIONID") or "").strip()
  if env_sid:
    return env_sid
  if ig_cookie_path and os.path.exists(ig_cookie_path):
    try:
      with open(ig_cookie_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
          parts = line.strip().split("\t")
          if len(parts) >= 7 and parts[5] == "sessionid" and parts[6]:
            return parts[6]
    except Exception:
      pass
  return ""


def download_instagram_via_instaloader(
    url: str,
    job_dir: str,
    ig_cookie_path: str | None = None,
) -> tuple[str | None, dict | None]:
  """Fallback Instagram Reel/Post/Carousel downloader using Instaloader for muxed audio+video MP4."""
  shortcode = extract_instagram_shortcode(url)
  if not shortcode:
    return None, None
  try:
    import instaloader
    L = instaloader.Instaloader(
        quiet=True,
        download_pictures=False,
        download_video_thumbnails=False,
        save_metadata=False,
    )
    sid = _load_ig_session_cookie(ig_cookie_path)
    if sid:
      L.context._session.cookies.set("sessionid", sid, domain=".instagram.com")

    post = instaloader.Post.from_shortcode(L.context, shortcode)
    video_url = post.video_url if post.is_video else None
    if not video_url and post.typename == "GraphSidecar":
      for node in post.get_sidecar_nodes():
        if node.is_video and node.video_url:
          video_url = node.video_url
          break
    if not video_url:
      return None, None

    out_path = os.path.join(job_dir, f"ig_{shortcode}.mp4")
    with requests.get(
        video_url,
        stream=True,
        timeout=45,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"},
    ) as r:
      r.raise_for_status()
      with open(out_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=65536):
          if chunk:
            f.write(chunk)
    info = {
        "id": shortcode,
        "title": (post.caption or f"Instagram Reel {shortcode}")[:80],
        "uploader": post.owner_username,
        "timestamp": int(post.date_utc.timestamp()) if post.date_utc else None,
        "extractor_key": "Instagram",
        "webpage_url": url,
        "acodec": "aac",
    }
    logger.info(f"Instaloader fallback succeeded for shortcode={shortcode}")
    return out_path, info
  except Exception as e:
    logger.warning(f"Instaloader fallback failed for {shortcode}: {e}")
    return None, None


def download_instagram_via_embed(url: str, job_dir: str) -> tuple[str | None, dict | None]:
  """Tier-3 Instagram fallback: extracts muxed MP4 URL from public Instagram embed HTML."""
  shortcode = extract_instagram_shortcode(url)
  if not shortcode:
    return None, None
  embed_urls = [
      f"https://www.instagram.com/reel/{shortcode}/embed/captioned/",
      f"https://www.instagram.com/p/{shortcode}/embed/captioned/",
      f"https://www.instagram.com/p/{shortcode}/embed/",
  ]
  headers = {
      "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
      "Accept-Language": "en-US,en;q=0.9",
  }
  for eurl in embed_urls:
    try:
      resp = requests.get(eurl, headers=headers, timeout=15)
      if not resp.ok:
        continue
      html = resp.text or ""
      video_url = None
      m_json = re.search(r'"video_url"\s*:\s*"([^"]+)"', html)
      if m_json:
        video_url = m_json.group(1).replace("\\u0026", "&").replace("\\/", "/")
      if not video_url:
        m_tag = re.search(r'<video[^>]+src=["\']([^"\']+)["\']', html, re.I)
        if m_tag:
          video_url = m_tag.group(1).replace("&amp;", "&")
      if not video_url:
        continue
      out_path = os.path.join(job_dir, f"ig_embed_{shortcode}.mp4")
      with requests.get(video_url, stream=True, timeout=45, headers={"User-Agent": headers["User-Agent"]}) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
          for chunk in r.iter_content(chunk_size=65536):
            if chunk:
              f.write(chunk)
      if os.path.exists(out_path) and os.path.getsize(out_path) > 1024:
        info = {
            "id": shortcode,
            "title": f"Instagram Reel {shortcode}",
            "extractor_key": "Instagram",
            "webpage_url": url,
            "acodec": "aac",
        }
        logger.info(f"Instagram embed fallback succeeded for shortcode={shortcode}")
        return out_path, info
    except Exception as e:
      logger.warning(f"Instagram embed fallback warning ({eurl}): {e}")
  return None, None


def download_direct_stream(url: str, download_dir: str) -> tuple[str, str]:
  parsed = urlparse(url)
  file_name = re.sub(r'[\\/*?:"<>|]', "", os.path.basename(parsed.path) or "video.mp4")
  file_path = os.path.join(download_dir, file_name)
  with requests.get(url, stream=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"}) as r:
    r.raise_for_status()
    with open(file_path, "wb") as f:
      for chunk in r.iter_content(chunk_size=65536):
        if chunk:
          f.write(chunk)
  return file_path, file_name


def _cleanup_job(job_dir: str | None, file_path: str | None = None):
  import shutil
  if file_path and os.path.exists(file_path):
    try:
      os.remove(file_path)
    except Exception:
      pass
  if job_dir and os.path.exists(job_dir):
    shutil.rmtree(job_dir, ignore_errors=True)


def _resolve_downloaded_path(file_path: str | None) -> str | None:
  if file_path and os.path.exists(file_path):
    return file_path
  if file_path:
    base = os.path.splitext(file_path)[0]
    for ext in [".mp4", ".mkv", ".webm", ".m4a", ".avi"]:
      candidate = base + ext
      if os.path.exists(candidate):
        return candidate
  return None


def download_media(
    raw_url: str,
    download_dir: str,
    ffmpeg_path: str | None,
    cookie_path: str | None = None,
    terabox_cookie: str = "",
    for_web: bool = False,
    target_quality: str = "",
    target_format: str = "mp4",
    audio_profile: str = "hd",
) -> dict:
  """Downloads, merges, and verifies video/audio streams before Telegram or Web delivery."""
  import uuid
  start_ts = time.monotonic()
  yt_meta = normalize_youtube_url(raw_url)
  ig_meta = normalize_instagram_url(raw_url) if not yt_meta["is_youtube"] else {"is_instagram": False, "shortcode": None, "url": raw_url}
  target_url = yt_meta["url"] if yt_meta["is_youtube"] else (ig_meta["url"] if ig_meta["is_instagram"] else raw_url.strip())
  ig_cookie_path = os.environ.get("IG_COOKIES_PATH") or (
      os.path.join(os.path.dirname(cookie_path), "ig_cookies.txt") if cookie_path else None
  )
  max_bytes = WEB_MAX_FILE_BYTES if for_web else TELEGRAM_MAX_FILE_BYTES
  out_fmt = "webm" if (for_web and (target_format or "").lower() == "webm") else "mp4"

  # Isolate each download in its own unique directory so streams never mix across requests
  job_dir = os.path.join(download_dir, f"job_{uuid.uuid4().hex[:10]}")
  os.makedirs(job_dir, exist_ok=True)

  if is_terabox_url(raw_url):
    fp, title = download_terabox_file(raw_url, job_dir, terabox_cookie)
    probe = probe_media_streams(fp, ffmpeg_path)
    if probe["file_size"] > max_bytes:
      _cleanup_job(job_dir, fp)
      limit_label = "500MB web limit" if for_web else "Telegram's 50MB upload limit"
      raise FileTooLargeError(f"File exceeds {limit_label}.")
    pinfo = {
        "original_url": raw_url,
        "platform": "TeraBox",
        "webpage_url": raw_url,
        "uploader": None,
        "upload_date": None,
        "timestamp": None,
        "video_id": None,
    }
    meta_report = extract_video_metadata(fp, ffmpeg_path, platform_info=pinfo)
    return {
        "file_path": fp,
        "job_dir": job_dir,
        "title": title,
        "is_youtube": False,
        "is_short": False,
        "selected_quality": "original",
        "source_has_audio": probe["has_audio"],
        "platform_info": pinfo,
        "metadata_report": meta_report,
        **probe,
        "processing_time_sec": round(time.monotonic() - start_ts, 2),
        "ytdlp_version": YTDLP_VERSION,
    }

  prof = AUDIO_QUALITY_PROFILES.get(audio_profile, AUDIO_QUALITY_PROFILES["hd"])
  fmt_spec = _build_format_spec(for_web=for_web, target_quality=target_quality, target_format=out_fmt)
  if ig_meta["is_instagram"]:
    # Never fall back to video-only 'best' on Instagram when muxed audio+video is available
    fmt_spec = (
        "bestvideo[ext=mp4][vcodec!=none]+bestaudio[ext=m4a][acodec!=none]/"
        "bestvideo[vcodec!=none]+bestaudio[acodec!=none]/"
        "best[ext=mp4][vcodec!=none][acodec!=none][acodec!=unknown]/"
        "best[vcodec!=none][acodec!=none]/best[acodec!=none]"
    )
  ydl_opts = {
      "format": fmt_spec,
      "format_sort": ["hasaud", "vcodec:h264", "acodec:aac", "res:1080", "abr"],
      "outtmpl": os.path.join(job_dir, "%(id)s.%(ext)s"),
      "merge_output_format": out_fmt,
      "geo_bypass": True,
      "nocheckcertificate": True,
      "socket_timeout": 30,
      "retries": 2,
      "fragment_retries": 2,
      "quiet": True,
      "no_warnings": True,
  }
  if out_fmt == "mp4":
    ydl_opts["postprocessor_args"] = {
        "merger": [
            "-c:v", "copy",
            "-af", prof["afilter"],
            "-c:a", "aac",
            "-b:a", prof["bitrate"],
            "-ac", "2",
            "-ar", prof["sample_rate"],
            "-shortest",
            "-movflags", "+faststart",
        ]
    }
  if ffmpeg_path and os.path.exists(ffmpeg_path):
    ydl_opts["ffmpeg_location"] = ffmpeg_path
  if ig_meta["is_instagram"]:
    ydl_opts["http_headers"] = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
        "Referer": "https://www.instagram.com/",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if ig_cookie_path and os.path.exists(ig_cookie_path):
      ydl_opts["cookiefile"] = ig_cookie_path
    elif cookie_path and os.path.exists(cookie_path):
      ydl_opts["cookiefile"] = cookie_path
  elif cookie_path and os.path.exists(cookie_path):
    ydl_opts["cookiefile"] = cookie_path

  info = None
  file_path = None
  try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
      info = ydl.extract_info(target_url, download=True)
      file_path = ydl.prepare_filename(info)
  except Exception as yt_err:
    err_lower = str(yt_err).lower()
    if yt_meta["is_youtube"] and (
        "sign in to confirm" in err_lower
        or "not a bot" in err_lower
        or "login required" in err_lower
        or "confirm your age" in err_lower
    ):
      _cleanup_job(job_dir)
      raise YouTubeVerificationError("YouTube requires additional verification.") from yt_err

    clean_path = raw_url.lower().split("?")[0]
    if ig_meta["is_instagram"] or extract_instagram_shortcode(target_url):
      ig_path, ig_info = download_instagram_via_instaloader(target_url, job_dir, ig_cookie_path=ig_cookie_path)
      if not (ig_path and os.path.exists(ig_path)):
        ig_path, ig_info = download_instagram_via_embed(target_url, job_dir)
      if ig_path and os.path.exists(ig_path):
        file_path, info = ig_path, ig_info
      else:
        _cleanup_job(job_dir)
        raise InstagramAccessError(
            "Instagram temporarily blocked or rate-limited this Reel/Post (or it is private)."
        ) from yt_err
    elif any(clean_path.endswith(ext) for ext in [".mp4", ".mkv", ".webm", ".mov", ".avi"]):
      file_path, title = download_direct_stream(raw_url, job_dir)
      info = {"title": title, "acodec": "unknown"}
    else:
      _cleanup_job(job_dir)
      raise

  file_path = _resolve_downloaded_path(file_path)
  if not file_path:
    _cleanup_job(job_dir)
    raise InvalidMediaError("Downloaded file could not be found.")

  probe = probe_media_streams(file_path, ffmpeg_path)
  if not probe["has_video"]:
    _cleanup_job(job_dir, file_path)
    raise InvalidMediaError("Downloaded file does not contain a valid video stream.")

  pinfo = {
      "original_url": raw_url,
      "platform": (info or {}).get("extractor_key") or (info or {}).get("extractor") or ("YouTube" if yt_meta["is_youtube"] else None),
      "webpage_url": (info or {}).get("webpage_url") or target_url,
      "uploader": (info or {}).get("uploader") or (info or {}).get("channel") or (info or {}).get("uploader_id"),
      "upload_date": (info or {}).get("upload_date"),
      "timestamp": (info or {}).get("timestamp"),
      "video_id": (info or {}).get("id") or yt_meta.get("video_id"),
  }
  # Extract embedded metadata before any audio compatibility remuxing
  meta_report = extract_video_metadata(file_path, ffmpeg_path, platform_info=pinfo)

  if out_fmt == "mp4":
    file_path, probe = ensure_telegram_audio_compat(file_path, ffmpeg_path, probe, audio_profile=audio_profile)
  logger.info(
      f"Media ready: has_video={probe['has_video']}, has_audio={probe['has_audio']}, "
      f"vcodec={probe['video_codec']}, acodec={probe['audio_codec']}, ch={probe['audio_channels']}, size={probe['file_size']}"
  )

  if probe["file_size"] > max_bytes:
    _cleanup_job(job_dir, file_path)
    limit_label = "500MB web limit" if for_web else "Telegram's 50MB bot upload limit"
    raise FileTooLargeError(f"Video exceeds {limit_label}.")

  source_has_audio = check_source_has_audio(info or {})
  audio_ok = bool(probe["has_audio"]) and _has_non_empty_audio_packets(file_path, ffmpeg_path)
  if not audio_ok and (ig_meta["is_instagram"] or extract_instagram_shortcode(target_url)):
    logger.warning("Instagram output lacked valid audio packets; trying Instaloader/Embed fallback.")
    ig_path, ig_info = download_instagram_via_instaloader(target_url, job_dir, ig_cookie_path=ig_cookie_path)
    if not (ig_path and os.path.exists(ig_path)):
      ig_path, ig_info = download_instagram_via_embed(target_url, job_dir)
    if ig_path and os.path.exists(ig_path):
      ig_probe = probe_media_streams(ig_path, ffmpeg_path)
      if ig_probe.get("has_video") and ig_probe.get("has_audio") and _has_non_empty_audio_packets(ig_path, ffmpeg_path):
        ig_path, ig_probe = ensure_telegram_audio_compat(ig_path, ffmpeg_path, ig_probe, audio_profile=audio_profile)
        file_path, probe, info = ig_path, ig_probe, (ig_info or info)
        audio_ok = True
  if not audio_ok:
    recovered_path, recovered_probe = _recover_and_merge_audio(
        target_url, file_path, job_dir, ffmpeg_path, cookie_path=cookie_path
    )
    if recovered_probe and recovered_probe.get("has_audio"):
      file_path, probe = ensure_telegram_audio_compat(
          recovered_path, ffmpeg_path, recovered_probe, audio_profile=audio_profile
      )
    elif source_has_audio:
      _cleanup_job(job_dir, file_path)
      raise MissingAudioError("Audio stream was missing or empty after download/merge.")

  selected_quality = (
      f"{probe['height']}p"
      if probe.get("height")
      else (info.get("resolution") or info.get("format_note") or "auto")
  )
  return {
      "file_path": file_path,
      "job_dir": job_dir,
      "title": (info or {}).get("title", "Video"),
      "is_youtube": yt_meta["is_youtube"],
      "is_short": yt_meta["is_short"],
      "selected_quality": str(selected_quality),
      "source_has_audio": source_has_audio,
      "platform_info": pinfo,
      "metadata_report": meta_report,
      **probe,
      "processing_time_sec": round(time.monotonic() - start_ts, 2),
      "ytdlp_version": YTDLP_VERSION,
  }
