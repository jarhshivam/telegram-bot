import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import downloader as dl
import metadata_extractor as me
from monitoring import BotDatabase


def _make_video(ffmpeg_exe: str, out_path: str, extra_meta: list[str] | None = None):
  cmd = [
      ffmpeg_exe, "-y",
      "-f", "lavfi", "-i", "color=c=green:s=720x1280:d=1",
      "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1",
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
  ]
  if extra_meta:
    cmd += extra_meta
  cmd.append(out_path)
  subprocess.run(cmd, capture_output=True, check=True)


class TestMetadataExtractor(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.ffmpeg = dl.get_ffmpeg_exe(os.path.dirname(os.path.abspath(__file__)))
    self.db = BotDatabase(
        os.path.join(self.tmp.name, "test.db"),
        "@reeldownloadershivam",
        "https://t.me/reeldownloadershivam",
    )

  def tearDown(self):
    self.tmp.cleanup()

  def test_complete_metadata_with_gps_and_device(self):
    fp = os.path.join(self.tmp.name, "complete.mp4")
    _make_video(
        self.ffmpeg,
        fp,
        [
            "-movflags", "use_metadata_tags",
            "-metadata", "creation_time=2026-10-01T12:00:00Z",
            "-metadata", "location=+28.6139+077.2090+216.0/",
            "-metadata", "make=Apple",
            "-metadata", "model=iPhone 15 Pro",
            "-metadata", "encoder=Lavf61.0",
        ],
    )
    pinfo = {
        "original_url": "https://www.youtube.com/shorts/abc",
        "platform": "Youtube",
        "webpage_url": "https://www.youtube.com/shorts/abc",
        "uploader": "TestChannel",
        "upload_date": "20261001",
        "video_id": "abc",
    }
    with patch("metadata_extractor._reverse_geocode", return_value="New Delhi, Delhi, India"):
      rep = me.extract_video_metadata(fp, self.ffmpeg, platform_info=pinfo)
    self.assertEqual(rep["technical"]["resolution"]["value"], "720x1280")
    self.assertEqual(rep["technical"]["aspect_ratio"]["value"], "9:16")
    self.assertEqual(rep["timestamps"]["embedded_creation_date"]["status"], "FOUND")
    self.assertEqual(rep["timestamps"]["timezone"]["value"], "Z")
    self.assertTrue(rep["summary"]["has_gps"])
    self.assertEqual(rep["gps"]["latitude"]["value"], 28.6139)
    self.assertEqual(rep["gps"]["longitude"]["value"], 77.209)
    self.assertEqual(rep["gps"]["address"]["value"], "New Delhi, Delhi, India")
    self.assertIn("maps.google.com/?q=28.6139,77.209", rep["gps"]["google_maps_link"]["value"])
    self.assertTrue(rep["summary"]["has_device"])

    formatted = me.format_metadata_report(rep)
    self.assertIn("DETAILED VIDEO METADATA REPORT", formatted)
    self.assertIn("Open Embedded Coordinates", formatted)

  def test_partial_and_missing_metadata_never_guessed(self):
    fp = os.path.join(self.tmp.name, "stripped.mp4")
    _make_video(self.ffmpeg, fp)
    rep = me.extract_video_metadata(fp, self.ffmpeg, platform_info=None)
    self.assertEqual(rep["gps"]["latitude"]["status"], "NOT AVAILABLE")
    self.assertEqual(rep["gps"]["google_maps_link"]["status"], "NOT AVAILABLE")
    self.assertEqual(rep["device"]["camera_manufacturer"]["status"], "NOT AVAILABLE")
    self.assertEqual(rep["platform"]["platform_name"]["status"], "NOT EXPOSED BY SOURCE")
    self.assertFalse(rep["summary"]["has_gps"])

  def test_metadata_report_db_isolation_and_stats(self):
    rid = self.db.save_metadata_report(
        101, "user1", "Sample", "Youtube", "https://youtu.be/1", True, False, 5, json.dumps({"ok": True})
    )
    # Other non-admin user cannot access user1's report
    self.assertIsNone(self.db.get_metadata_report(rid, 202, is_admin=False))
    # Owner and admin can access
    self.assertIsNotNone(self.db.get_metadata_report(rid, 101, is_admin=False))
    self.assertIsNotNone(self.db.get_metadata_report(rid, 999, is_admin=True))
    stats = self.db.get_metadata_stats()
    self.assertEqual(stats["total_reports"], 1)
    self.assertEqual(stats["gps_found"], 1)


if __name__ == "__main__":
  unittest.main(verbosity=2)
