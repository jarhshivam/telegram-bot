import os
import subprocess
from PIL import Image
from metadata_extractor import extract_video_metadata


def _run_ffmpeg(ffmpeg_path: str, args: list[str], timeout: int = 120):
  if not ffmpeg_path or not os.path.exists(ffmpeg_path):
    raise RuntimeError("FFmpeg binary not available.")
  proc = subprocess.run([ffmpeg_path, "-y", *args], capture_output=True, text=True, timeout=timeout)
  if proc.returncode != 0:
    raise RuntimeError((proc.stderr or "FFmpeg processing failed")[-300:])


def process_video_tool(
    input_path: str,
    output_path: str,
    ffmpeg_path: str,
    operation: str,
    params: dict | None = None,
) -> dict:
  p = params or {}
  if operation == "convert":
    fmt = (p.get("format") or "mp4").lower()
    if fmt == "webm":
      _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-c:a", "libopus", output_path])
    else:
      _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", output_path])
  elif operation == "resize":
    h = int(p.get("height", 720))
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-vf", f"scale=-2:{h}", "-c:a", "aac", output_path])
  elif operation == "trim":
    start = str(p.get("start", "00:00:00"))
    end = str(p.get("end", "00:00:10"))
    _run_ffmpeg(ffmpeg_path, ["-ss", start, "-to", end, "-i", input_path, "-c:v", "libx264", "-c:a", "aac", output_path])
  elif operation == "compress":
    crf = int(p.get("crf", 28))
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-c:v", "libx264", "-crf", str(crf), "-preset", "fast", "-c:a", "aac", "-b:a", "128k", output_path])
  elif operation == "rotate":
    deg = int(p.get("degrees", 90))
    vf = {90: "transpose=1", 180: "transpose=1,transpose=1", 270: "transpose=2"}.get(deg, "transpose=1")
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-vf", vf, "-c:a", "copy", output_path])
  elif operation == "crop":
    w, h = int(p.get("width", 720)), int(p.get("height", 720))
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-vf", f"crop={w}:{h}", "-c:a", "copy", output_path])
  elif operation == "thumbnail":
    ts = str(p.get("timestamp", "00:00:01"))
    _run_ffmpeg(ffmpeg_path, ["-ss", ts, "-i", input_path, "-vframes", "1", output_path])
  elif operation == "metadata":
    return {"metadata": extract_video_metadata(input_path, ffmpeg_path)}
  else:
    raise ValueError(f"Unsupported video operation: {operation}")

  return {"output_path": output_path, "size_bytes": os.path.getsize(output_path)}


def process_audio_tool(
    input_path: str,
    output_path: str,
    ffmpeg_path: str,
    operation: str,
    params: dict | None = None,
) -> dict:
  p = params or {}
  if operation in ("extract", "convert"):
    fmt = (p.get("format") or "mp3").lower()
    codec = {"mp3": "libmp3lame", "wav": "pcm_s16le", "aac": "aac"}.get(fmt, "libmp3lame")
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-vn", "-c:a", codec, "-b:a", "192k", output_path])
  elif operation == "trim":
    start = str(p.get("start", "00:00:00"))
    end = str(p.get("end", "00:00:10"))
    _run_ffmpeg(ffmpeg_path, ["-ss", start, "-to", end, "-i", input_path, "-vn", "-c:a", "libmp3lame", output_path])
  elif operation == "volume":
    vol = float(p.get("volume", 1.5))
    _run_ffmpeg(ffmpeg_path, ["-i", input_path, "-af", f"volume={vol}", output_path])
  elif operation == "metadata":
    return {"metadata": extract_video_metadata(input_path, ffmpeg_path)}
  else:
    raise ValueError(f"Unsupported audio operation: {operation}")

  return {"output_path": output_path, "size_bytes": os.path.getsize(output_path)}


def process_image_tool(
    input_path: str,
    output_path: str,
    operation: str,
    params: dict | None = None,
) -> dict:
  p = params or {}
  with Image.open(input_path) as img:
    if operation == "metadata":
      return {
          "metadata": {
              "format": img.format,
              "mode": img.mode,
              "width": img.width,
              "height": img.height,
              "info": {k: str(v)[:100] for k, v in (img.info or {}).items()},
          }
      }

    work = img.convert("RGB") if output_path.lower().endswith((".jpg", ".jpeg")) and img.mode in ("RGBA", "P") else img
    if operation == "resize":
      w, h = int(p.get("width", img.width // 2 or 1)), int(p.get("height", img.height // 2 or 1))
      work = work.resize((w, h), Image.Resampling.LANCZOS)
    elif operation == "crop":
      w, h = min(int(p.get("width", img.width)), img.width), min(int(p.get("height", img.height)), img.height)
      left, top = (img.width - w) // 2, (img.height - h) // 2
      work = work.crop((left, top, left + w, top + h))
    elif operation == "thumbnail":
      size = int(p.get("size", 320))
      work.thumbnail((size, size))

    quality = int(p.get("quality", 80 if operation == "compress" else 92))
    save_kwargs = {"quality": quality, "optimize": True} if output_path.lower().endswith((".jpg", ".jpeg", ".webp")) else {}
    work.save(output_path, **save_kwargs)

  return {"output_path": output_path, "size_bytes": os.path.getsize(output_path)}
