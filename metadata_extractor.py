import json
import logging
import math
import mimetypes
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

STATUS_FOUND = "FOUND"
STATUS_NOT_AVAILABLE = "NOT AVAILABLE"
STATUS_NOT_EXPOSED = "NOT EXPOSED BY SOURCE"


def _field(value, status_when_missing=STATUS_NOT_AVAILABLE) -> dict:
  if value is None or value == "" or value == []:
    return {"value": None, "status": status_when_missing}
  return {"value": value, "status": STATUS_FOUND}


def _parse_iso6709_location(loc_str: str) -> tuple[float | None, float | None, float | None]:
  """Parses ISO 6709 GPS string such as '+28.6139+077.2090+216.0/'."""
  if not loc_str:
    return None, None, None
  m = re.match(r"^\s*([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)?", loc_str.strip())
  if not m:
    return None, None, None
  try:
    lat = float(m.group(1))
    lon = float(m.group(2))
    alt = float(m.group(3)) if m.group(3) else None
    if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
      return lat, lon, alt
  except ValueError:
    pass
  return None, None, None


def _scan_mp4_xyz_atom(file_path: str) -> str | None:
  """Scans MP4/MOV file header/footer for ISO 6709 GPS atom (©xyz) if ffprobe/exiftool missed it."""
  try:
    size = os.path.getsize(file_path)
    chunks = []
    with open(file_path, "rb") as f:
      chunks.append(f.read(min(size, 512 * 1024)))
      if size > 512 * 1024:
        f.seek(max(0, size - 512 * 1024))
        chunks.append(f.read(512 * 1024))
    blob = b"".join(chunks)
    m = re.search(rb"\xa9xyz.{2,8}?([+-]\d+\.\d+[+-]\d+\.\d+(?:[+-]\d+\.\d+)?/)", blob)
    if m:
      return m.group(1).decode("ascii", errors="ignore")
  except Exception:
    pass
  return None


def _reverse_geocode(lat: float, lon: float) -> str | None:
  """Resolves human-readable address from valid embedded GPS coordinates only."""
  try:
    import requests
    r = requests.get(
        "https://nominatim.openstreetmap.org/reverse",
        params={"format": "jsonv2", "lat": lat, "lon": lon},
        headers={"User-Agent": "ReelDownloaderByShivam/1.0"},
        timeout=5,
    )
    if r.ok:
      data = r.json()
      return data.get("display_name")
  except Exception:
    pass
  return None


def _run_ffprobe(file_path: str) -> dict | None:
  ffprobe_exe = shutil.which("ffprobe")
  if not ffprobe_exe:
    return None
  try:
    proc = subprocess.run(
        [ffprobe_exe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", file_path],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode == 0 and proc.stdout:
      return json.loads(proc.stdout)
  except Exception as e:
    logger.warning(f"ffprobe failed: {e}")
  return None


def _run_exiftool(file_path: str) -> dict | None:
  exiftool_exe = shutil.which("exiftool")
  if not exiftool_exe:
    return None
  try:
    proc = subprocess.run(
        [exiftool_exe, "-j", "-n", file_path],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode == 0 and proc.stdout:
      data = json.loads(proc.stdout)
      if isinstance(data, list) and data:
        return data[0]
  except Exception as e:
    logger.warning(f"exiftool failed: {e}")
  return None


def _run_ffmpeg_tags(file_path: str, ffmpeg_path: str | None) -> tuple[dict, dict]:
  """Extracts container tags via `ffmpeg -f ffmetadata` and stream specs from stderr."""
  tags: dict[str, str] = {}
  specs: dict = {}
  if not ffmpeg_path or not os.path.exists(ffmpeg_path):
    return tags, specs

  try:
    meta_proc = subprocess.run(
        [ffmpeg_path, "-hide_banner", "-v", "error", "-i", file_path, "-f", "ffmetadata", "pipe:1"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    for line in (meta_proc.stdout or "").splitlines():
      if "=" in line and not line.startswith(";") and not line.startswith("["):
        k, v = line.split("=", 1)
        tags[k.strip().lower()] = v.strip()
  except Exception as e:
    logger.warning(f"ffmpeg ffmetadata failed: {e}")

  try:
    info_proc = subprocess.run(
        [ffmpeg_path, "-hide_banner", "-i", file_path],
        capture_output=True,
        text=True,
        timeout=15,
    )
    stderr = info_proc.stderr or ""
    dur_m = re.search(r"Duration:\s*(\d{2}:\d{2}:\d{2}(?:\.\d+)?).*?bitrate:\s*(\d+)\s*kb/s", stderr)
    if dur_m:
      specs["duration"] = dur_m.group(1)
      specs["bitrate"] = f"{dur_m.group(2)} kb/s"
    else:
      dur_only = re.search(r"Duration:\s*(\d{2}:\d{2}:\d{2}(?:\.\d+)?)", stderr)
      if dur_only:
        specs["duration"] = dur_only.group(1)

    v_m = re.search(r"Stream #\d+:\d+.*?Video:\s*([^\s,]+).*?(\d{2,5})x(\d{2,5})(?:.*?(\d+(?:\.\d+)?)\s*fps)?", stderr)
    if v_m:
      specs["video_codec"] = v_m.group(1)
      w, h = int(v_m.group(2)), int(v_m.group(3))
      specs["width"] = w
      specs["height"] = h
      specs["resolution"] = f"{w}x{h}"
      g = math.gcd(w, h)
      specs["aspect_ratio"] = f"{w // g}:{h // g}"
      if v_m.group(4):
        specs["fps"] = f"{v_m.group(4)} fps"

    a_m = re.search(r"Stream #\d+:\d+.*?Audio:\s*([^\s,]+)(?:.*?,\s*\d+\s*Hz,\s*([^,\s]+))?", stderr)
    if a_m:
      specs["audio_codec"] = a_m.group(1)
      if a_m.group(2):
        specs["audio_channels"] = a_m.group(2)
  except Exception as e:
    logger.warning(f"ffmpeg stderr probe failed: {e}")

  return tags, specs


def extract_video_metadata(
    file_path: str,
    ffmpeg_path: str | None = None,
    platform_info: dict | None = None,
    download_timestamp: str | None = None,
) -> dict:
  """Extracts technical, timestamp, GPS, device, and platform metadata with strict status labels."""
  pinfo = platform_info or {}
  dl_ts = download_timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

  filename = os.path.basename(file_path)
  ext = os.path.splitext(filename)[1].lstrip(".").lower()
  mime_type, _ = mimetypes.guess_type(filename)
  stat = os.stat(file_path)
  file_size_bytes = stat.st_size
  file_mod_ts = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

  ffprobe_data = _run_ffprobe(file_path)
  exif_data = _run_exiftool(file_path)
  ffmpeg_tags, specs = _run_ffmpeg_tags(file_path, ffmpeg_path)

  # Merge ffprobe tags if available
  all_tags = dict(ffmpeg_tags)
  if ffprobe_data:
    fmt = ffprobe_data.get("format", {})
    for k, v in (fmt.get("tags") or {}).items():
      all_tags.setdefault(k.lower(), str(v))
    if not specs.get("duration") and fmt.get("duration"):
      specs["duration"] = f"{float(fmt['duration']):.2f}s"
    if not specs.get("bitrate") and fmt.get("bit_rate"):
      specs["bitrate"] = f"{int(fmt['bit_rate']) // 1000} kb/s"
    for s in ffprobe_data.get("streams", []):
      if s.get("codec_type") == "video" and not specs.get("video_codec"):
        specs["video_codec"] = s.get("codec_name")
        if s.get("width") and s.get("height"):
          w, h = int(s["width"]), int(s["height"])
          specs["resolution"] = f"{w}x{h}"
          g = math.gcd(w, h)
          specs["aspect_ratio"] = f"{w // g}:{h // g}"
      elif s.get("codec_type") == "audio" and not specs.get("audio_codec"):
        specs["audio_codec"] = s.get("codec_name")
        if s.get("channel_layout") or s.get("channels"):
          specs["audio_channels"] = s.get("channel_layout") or str(s.get("channels"))

  # Embedded creation date & timezone
  creation_raw = (
      all_tags.get("creation_time")
      or (exif_data or {}).get("CreateDate")
      or (exif_data or {}).get("MediaCreateDate")
  )
  tz_val = None
  if creation_raw and ("+" in str(creation_raw) or str(creation_raw).endswith("Z")):
    tz_m = re.search(r"(Z|[+-]\d{2}:?\d{2})$", str(creation_raw))
    if tz_m:
      tz_val = tz_m.group(1)

  # GPS & Location (strictly embedded metadata only)
  lat = (exif_data or {}).get("GPSLatitude")
  lon = (exif_data or {}).get("GPSLongitude")
  alt = (exif_data or {}).get("GPSAltitude")
  gps_ts = (exif_data or {}).get("GPSDateTime") or (exif_data or {}).get("GPSTimeStamp")
  loc_tag = (
      all_tags.get("location")
      or all_tags.get("location-eng")
      or all_tags.get("com.apple.quicktime.location.iso6709")
      or all_tags.get("\xa9xyz")
  )
  if not loc_tag:
    loc_tag = _scan_mp4_xyz_atom(file_path)
  if (lat is None or lon is None) and loc_tag:
    lat, lon, parsed_alt = _parse_iso6709_location(loc_tag)
    if alt is None:
      alt = parsed_alt

  has_valid_gps = (
      isinstance(lat, (int, float))
      and isinstance(lon, (int, float))
      and -90.0 <= float(lat) <= 90.0
      and -180.0 <= float(lon) <= 180.0
  )
  maps_url = f"https://maps.google.com/?q={lat},{lon}" if has_valid_gps else None
  address = _reverse_geocode(float(lat), float(lon)) if has_valid_gps else None

  # Device & Camera metadata
  cam_make = (exif_data or {}).get("Make") or all_tags.get("com.apple.quicktime.make") or all_tags.get("make")
  cam_model = (exif_data or {}).get("Model") or all_tags.get("com.apple.quicktime.model") or all_tags.get("model")
  device_model = all_tags.get("com.apple.quicktime.model") or all_tags.get("device") or cam_model
  rec_sw = (exif_data or {}).get("Software") or all_tags.get("com.apple.quicktime.software") or all_tags.get("software")
  edit_sw = all_tags.get("writing_library") or all_tags.get("handler_name")
  encoder = all_tags.get("encoder") or (exif_data or {}).get("CompressorID")

  has_device_meta = any([cam_make, cam_model, device_model, rec_sw])

  # Source / Platform metadata (strictly separated from embedded file tags)
  raw_upload_date = pinfo.get("upload_date")
  if raw_upload_date and len(str(raw_upload_date)) == 8 and str(raw_upload_date).isdigit():
    s = str(raw_upload_date)
    raw_upload_date = f"{s[:4]}-{s[4:6]}-{s[6:8]}"
  elif pinfo.get("timestamp"):
    raw_upload_date = datetime.fromtimestamp(int(pinfo["timestamp"]), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

  report = {
      "technical": {
          "filename": _field(filename),
          "file_format": _field(ext.upper() if ext else None),
          "mime_type": _field(mime_type or (f"video/{ext}" if ext else None)),
          "file_size": _field(f"{file_size_bytes / (1024 * 1024):.2f} MB ({file_size_bytes} bytes)"),
          "duration": _field(specs.get("duration")),
          "resolution": _field(specs.get("resolution")),
          "aspect_ratio": _field(specs.get("aspect_ratio")),
          "fps": _field(specs.get("fps")),
          "video_codec": _field(specs.get("video_codec")),
          "audio_codec": _field(specs.get("audio_codec")),
          "bitrate": _field(specs.get("bitrate")),
          "audio_channels": _field(specs.get("audio_channels")),
          "embedded_tags_count": _field(len(all_tags) if all_tags else None),
          "encoder": _field(encoder),
      },
      "timestamps": {
          "embedded_creation_date": _field(creation_raw),
          "file_modification_date": _field(file_mod_ts),
          "download_timestamp": _field(dl_ts),
          "platform_upload_date": _field(raw_upload_date, STATUS_NOT_EXPOSED),
          "timezone": _field(tz_val),
      },
      "gps": {
          "source_label": "Embedded File Metadata",
          "latitude": _field(lat if has_valid_gps else None),
          "longitude": _field(lon if has_valid_gps else None),
          "altitude": _field(alt if has_valid_gps and alt is not None else None),
          "gps_timestamp": _field(gps_ts if has_valid_gps else None),
          "location_tag": _field(loc_tag),
          "address": _field(address),
          "google_maps_link": _field(maps_url),
      },
      "device": {
          "camera_manufacturer": _field(cam_make),
          "camera_model": _field(cam_model),
          "device_model": _field(device_model),
          "recording_software": _field(rec_sw),
          "editing_software": _field(edit_sw),
          "encoder": _field(encoder),
      },
      "platform": {
          "original_source_url": _field(pinfo.get("original_url"), STATUS_NOT_EXPOSED),
          "platform_name": _field(pinfo.get("platform"), STATUS_NOT_EXPOSED),
          "public_post_url": _field(pinfo.get("webpage_url"), STATUS_NOT_EXPOSED),
          "public_uploader": _field(pinfo.get("uploader"), STATUS_NOT_EXPOSED),
          "public_upload_timestamp": _field(raw_upload_date, STATUS_NOT_EXPOSED),
          "video_id": _field(pinfo.get("video_id"), STATUS_NOT_EXPOSED),
      },
      "summary": {
          "has_gps": has_valid_gps,
          "has_device": has_device_meta,
          "embedded_tags": all_tags,
      },
  }

  # Count missing fields across sections for admin statistics
  missing_count = 0
  for sec in ("technical", "timestamps", "gps", "device", "platform"):
    for item in report[sec].values():
      if isinstance(item, dict) and item.get("status") != STATUS_FOUND:
        missing_count += 1
  report["summary"]["missing_fields_count"] = missing_count
  return report


def _fmt_line(label: str, entry: dict) -> str:
  if entry["status"] == STATUS_FOUND:
    return f"• **{label}:** `{entry['value']}` (`FOUND`)"
  return f"• **{label}:** `{entry['status']}`"


def format_metadata_report(report: dict) -> str:
  """Formats the extracted metadata report into a clean, readable Telegram message."""
  t = report["technical"]
  ts = report["timestamps"]
  g = report["gps"]
  d = report["device"]
  p = report["platform"]

  lines = [
      "📊 **DETAILED VIDEO METADATA REPORT**",
      "━━━━━━━━━━━━━━━━━━━━",
      "**1. Technical Metadata**",
      _fmt_line("Filename", t["filename"]),
      _fmt_line("Format / MIME", {"value": f"{t['file_format']['value']} ({t['mime_type']['value']})", "status": t["file_format"]["status"]}),
      _fmt_line("File Size", t["file_size"]),
      _fmt_line("Duration", t["duration"]),
      _fmt_line("Resolution", t["resolution"]),
      _fmt_line("Aspect Ratio", t["aspect_ratio"]),
      _fmt_line("FPS", t["fps"]),
      _fmt_line("Video Codec", t["video_codec"]),
      _fmt_line("Audio Codec", t["audio_codec"]),
      _fmt_line("Audio Channels", t["audio_channels"]),
      _fmt_line("Bitrate", t["bitrate"]),
      _fmt_line("Encoder", t["encoder"]),
      "",
      "**2. Dates & Timestamps**",
      _fmt_line("Embedded Creation Date", ts["embedded_creation_date"]),
      _fmt_line("File Modification Date", ts["file_modification_date"]),
      _fmt_line("Download Timestamp", ts["download_timestamp"]),
      _fmt_line("Platform Upload Date", ts["platform_upload_date"]),
      _fmt_line("Timezone", ts["timezone"]),
      "",
      "**3. GPS & Location (Embedded File Metadata)**",
      _fmt_line("Latitude", g["latitude"]),
      _fmt_line("Longitude", g["longitude"]),
      _fmt_line("Altitude", g["altitude"]),
      _fmt_line("GPS Timestamp", g["gps_timestamp"]),
      _fmt_line("Location Tag", g["location_tag"]),
      _fmt_line("Address (from Embedded GPS)", g["address"]),
  ]
  if g["google_maps_link"]["status"] == STATUS_FOUND:
    lines.append(f"• **Google Maps:** [Open Embedded Coordinates]({g['google_maps_link']['value']}) (`FOUND`)")

  lines += [
      "",
      "**4. Device & Camera Metadata**",
      _fmt_line("Manufacturer", d["camera_manufacturer"]),
      _fmt_line("Camera Model", d["camera_model"]),
      _fmt_line("Device Model", d["device_model"]),
      _fmt_line("Recording Software", d["recording_software"]),
      _fmt_line("Editing Software", d["editing_software"]),
      "",
      "**5. Public Source & Platform Info**",
      _fmt_line("Platform", p["platform_name"]),
      _fmt_line("Video ID", p["video_id"]),
      _fmt_line("Public Uploader", p["public_uploader"]),
      _fmt_line("Public Post URL", p["public_post_url"]),
      "━━━━━━━━━━━━━━━━━━━━",
      "_Notice: Only embedded file metadata & public source info are shown. Missing fields are never guessed._",
  ]
  return "\n".join(lines)[:4000]
