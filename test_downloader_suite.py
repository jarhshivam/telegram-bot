import asyncio
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import downloader as dl
import bot as bot_mod
from monitoring import BotDatabase


def _make_sample_mp4(ffmpeg_exe: str, out_path: str, width: int, height: int, with_audio: bool):
  cmd = [
      ffmpeg_exe, "-y", "-f", "lavfi", "-i", f"color=c=blue:s={width}x{height}:d=1",
  ]
  if with_audio:
    cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1", "-c:a", "aac"]
  cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", out_path]
  subprocess.run(cmd, capture_output=True, check=True)


class TestYouTubeDownloaderSuite(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.ffmpeg = dl.get_ffmpeg_exe(os.path.dirname(os.path.abspath(__file__)))
    self.db = BotDatabase(
        os.path.join(self.tmp.name, "test.db"),
        "@reeldownloadershivam",
        "https://t.me/reeldownloadershivam",
    )
    bot_mod.db = self.db

  def tearDown(self):
    self.tmp.cleanup()

  def test_1_shorts_with_audio_and_vertical_aspect(self):
    sample = os.path.join(self.tmp.name, "short_av.mp4")
    _make_sample_mp4(self.ffmpeg, sample, 720, 1280, with_audio=True)
    meta = dl.normalize_youtube_url("https://www.youtube.com/shorts/abc123?si=xyz")
    self.assertTrue(meta["is_short"])
    self.assertEqual(meta["url"], "https://www.youtube.com/shorts/abc123")

    with patch("yt_dlp.YoutubeDL") as mock_ydl:
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = {"title": "Vertical Short", "acodec": "mp4a.40.2"}
      inst.prepare_filename.return_value = sample
      res = dl.download_media(meta["url"], self.tmp.name, self.ffmpeg)
    self.assertTrue(res["has_video"])
    self.assertTrue(res["has_audio"])
    self.assertEqual(res["width"], 720)
    self.assertEqual(res["height"], 1280)

  def test_2_shorts_without_audio_stream_and_missing_audio_guard(self):
    silent_sample = os.path.join(self.tmp.name, "short_silent.mp4")
    _make_sample_mp4(self.ffmpeg, silent_sample, 720, 1280, with_audio=False)

    # Case 2a: source itself has no audio -> allowed
    with patch("yt_dlp.YoutubeDL") as mock_ydl:
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = {"title": "Silent Short", "acodec": "none", "formats": []}
      inst.prepare_filename.return_value = silent_sample
      res = dl.download_media("https://youtube.com/shorts/silent1", self.tmp.name, self.ffmpeg)
    self.assertFalse(res["has_audio"])

    # Case 2b: source expected audio, but merged file lacks audio -> MissingAudioError
    with patch("yt_dlp.YoutubeDL") as mock_ydl:
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = {"title": "Broken Audio", "acodec": "mp4a.40.2"}
      inst.prepare_filename.return_value = silent_sample
      with self.assertRaises(dl.MissingAudioError):
        dl.download_media("https://youtube.com/shorts/broken1", self.tmp.name, self.ffmpeg)

  def test_3_normal_youtube_video_with_audio(self):
    sample = os.path.join(self.tmp.name, "normal_av.mp4")
    _make_sample_mp4(self.ffmpeg, sample, 1280, 720, with_audio=True)
    meta = dl.normalize_youtube_url("https://youtu.be/jNQXAC9IVRw?t=5")
    self.assertFalse(meta["is_short"])
    self.assertEqual(meta["url"], "https://www.youtube.com/watch?v=jNQXAC9IVRw")

    with patch("yt_dlp.YoutubeDL") as mock_ydl:
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = {"title": "Normal Video", "acodec": "mp4a.40.2"}
      inst.prepare_filename.return_value = sample
      res = dl.download_media(meta["url"], self.tmp.name, self.ffmpeg)
    self.assertTrue(res["has_video"])
    self.assertTrue(res["has_audio"])

  def test_4_normal_video_separate_streams_merged(self):
    sample = os.path.join(self.tmp.name, "merged_av.mp4")
    _make_sample_mp4(self.ffmpeg, sample, 1280, 720, with_audio=True)
    info = {
        "title": "Separate Streams",
        "requested_formats": [{"vcodec": "avc1", "acodec": "none"}, {"vcodec": "none", "acodec": "mp4a.40.2"}],
    }
    self.assertTrue(dl.check_source_has_audio(info))
    with patch("yt_dlp.YoutubeDL") as mock_ydl:
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = info
      inst.prepare_filename.return_value = sample
      res = dl.download_media("https://www.youtube.com/watch?v=sep123", self.tmp.name, self.ffmpeg)
    self.assertTrue(res["has_audio"])

  def test_5_long_lecture_over_telegram_limit(self):
    oversized = os.path.join(self.tmp.name, "lecture_big.mp4")
    _make_sample_mp4(self.ffmpeg, oversized, 640, 360, with_audio=True)
    with patch("yt_dlp.YoutubeDL") as mock_ydl, patch("downloader.TELEGRAM_MAX_FILE_BYTES", 100):
      inst = mock_ydl.return_value.__enter__.return_value
      inst.extract_info.return_value = {"title": "3-Hour Lecture", "acodec": "mp4a.40.2"}
      inst.prepare_filename.return_value = oversized
      with self.assertRaises(dl.FileTooLargeError):
        dl.download_media("https://www.youtube.com/watch?v=lec1", self.tmp.name, self.ffmpeg)
    self.assertFalse(os.path.exists(oversized))

  def test_6_unsupported_format_and_7_verification_error_and_8_upload_failure(self):
    async def run_bot_error_tests():
      ctx = MagicMock()
      ctx.bot.get_chat_member = AsyncMock(return_value=MagicMock(status="member"))
      ctx.bot.send_message = AsyncMock()
      ctx.bot.edit_message_text = AsyncMock()
      upd = MagicMock()
      upd.effective_user = MagicMock(id=999, username="tester", first_name="Test")
      upd.effective_chat = MagicMock(id=999)
      upd.message = MagicMock()
      upd.message.reply_text = AsyncMock(return_value=MagicMock(message_id=50))
      ctx.user_data = {}

      # Case 6: Unsupported format
      upd.message.text = "https://www.youtube.com/watch?v=unsup1"
      with patch("bot.download_media", side_effect=Exception("Requested format is not available")):
        await bot_mod.handle_message(upd, ctx)
      self.assertIn("Unsupported Format", ctx.bot.edit_message_text.call_args.kwargs["text"])

      # Case 7: YouTube verification error
      upd.message.text = "https://www.youtube.com/shorts/ver1"
      with patch("bot.download_media", side_effect=dl.YouTubeVerificationError("verify")):
        await bot_mod.handle_message(upd, ctx)
      self.assertIn("YouTube Download Temporarily Unavailable", ctx.bot.edit_message_text.call_args.kwargs["text"])

      # Case 8: Telegram upload failure cleans up temp file
      sample = os.path.join(self.tmp.name, "upload_fail.mp4")
      _make_sample_mp4(self.ffmpeg, sample, 640, 360, with_audio=True)
      upd.message.text = "https://www.youtube.com/watch?v=upfail"
      upd.message.reply_video = AsyncMock(side_effect=Exception("TimedOut"))
      upd.message.reply_document = AsyncMock(side_effect=Exception("NetworkError"))
      with patch("bot.download_media", return_value={
          "file_path": sample, "title": "FailUpload", "is_youtube": True, "is_short": False,
          "selected_quality": "360p", "has_video": True, "has_audio": True,
          "width": 640, "height": 360, "processing_time_sec": 0.5,
      }):
        await bot_mod.handle_message(upd, ctx)
      self.assertFalse(os.path.exists(sample))
      self.assertIn("Download Failed", ctx.bot.edit_message_text.call_args.kwargs["text"])

    asyncio.run(run_bot_error_tests())

  def test_7_audio_quality_profiles_and_mono_to_stereo_48khz(self):
    for prof_name in ("hd", "ultra", "voice_boost"):
      mono_sample = os.path.join(self.tmp.name, f"mono_{prof_name}.mp4")
      subprocess.run([
          self.ffmpeg, "-y",
          "-f", "lavfi", "-i", "color=c=black:s=640x360:d=1",
          "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=22050:duration=1",
          "-c:v", "libx264", "-pix_fmt", "yuv420p",
          "-c:a", "aac", "-ac", "1", "-ar", "22050",
          mono_sample,
      ], capture_output=True, check=True)
      probe = dl.probe_media_streams(mono_sample, self.ffmpeg)
      self.assertTrue(probe["has_audio"])
      fixed_path, fixed_probe = dl.ensure_telegram_audio_compat(
          mono_sample, self.ffmpeg, probe, audio_profile=prof_name
      )
      self.assertTrue(os.path.exists(fixed_path))
      self.assertTrue(fixed_probe["has_audio"])
      self.assertEqual(fixed_probe["audio_codec"], "aac")
      self.assertEqual(fixed_probe["audio_sample_rate"], 48000)
      self.assertEqual(fixed_probe["audio_channels"], "stereo")

  def test_8_instagram_url_normalization_and_embed_fallback(self):
    self.assertEqual(
        dl.extract_instagram_shortcode("https://www.instagram.com/developershivvam/reel/C9abc123XYZ/?igsh=123"),
        "C9abc123XYZ",
    )
    norm = dl.normalize_instagram_url("https://www.instagram.com/reels/D1xyz999/?utm_source=ig")
    self.assertTrue(norm["is_instagram"])
    self.assertEqual(norm["shortcode"], "D1xyz999")
    self.assertEqual(norm["url"], "https://www.instagram.com/reel/D1xyz999/")


if __name__ == "__main__":
  unittest.main(verbosity=2)
