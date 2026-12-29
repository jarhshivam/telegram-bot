import io
import os
import subprocess
import sys
import unittest
from PIL import Image
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import api_server
from downloader import get_ffmpeg_exe
from security_utils import validate_public_url


class TestWebEcosystem(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.client = TestClient(api_server.app)
    cls.ffmpeg = get_ffmpeg_exe(os.path.dirname(os.path.abspath(__file__)))

  def test_1_health_and_ssrf_protection(self):
    r = self.client.get("/api/health")
    self.assertEqual(r.status_code, 200)
    self.assertEqual(r.json()["status"], "ok")

    for bad in ["http://127.0.0.1:8000/admin", "http://169.254.169.254/latest", "javascript:alert(1)", "file:///etc/passwd"]:
      ok, _ = validate_public_url(bad)
      self.assertFalse(ok)
      resp = self.client.post("/api/downloads/inspect", json={"url": bad})
      self.assertEqual(resp.status_code, 400)

    from downloader import _build_format_spec
    web_1080 = _build_format_spec(for_web=True, target_quality="1080p", target_format="mp4")
    self.assertIn("[height<=1080]", web_1080)
    self.assertNotIn("filesize<?48M", web_1080)
    web_webm = _build_format_spec(for_web=True, target_quality="720p", target_format="webm")
    self.assertIn("[ext=webm][height<=720]", web_webm)

  def test_2_user_auth_and_admin_rbac(self):
    email = f"user_{os.getpid()}@test.com"
    reg = self.client.post("/api/auth/register", json={"email": email, "name": "Tester", "password": "secret123"})
    self.assertIn(reg.status_code, (200, 409))
    login = self.client.post("/api/auth/login", json={"email": email, "password": "secret123"})
    self.assertEqual(login.status_code, 200)
    user_token = login.json()["token"]

    # Normal user blocked from admin route
    adm_block = self.client.get("/api/admin/overview", headers={"Authorization": f"Bearer {user_token}"})
    self.assertEqual(adm_block.status_code, 403)

    # Admin login succeeds
    adm_login = self.client.post("/api/auth/admin/login", json={"username": "developershivvam", "password": api_server.ADMIN_WEB_PASSWORD})
    self.assertEqual(adm_login.status_code, 200)
    adm_token = adm_login.json()["token"]
    adm_ok = self.client.get("/api/admin/overview", headers={"Authorization": f"Bearer {adm_token}"})
    self.assertEqual(adm_ok.status_code, 200)
    self.assertIn("telegram_stats", adm_ok.json())
    self.assertEqual(adm_ok.headers.get("X-Content-Type-Options"), "nosniff")
    self.assertEqual(adm_ok.headers.get("X-Frame-Options"), "SAMEORIGIN")
    self.assertIn("default-src 'self'", adm_ok.headers.get("Content-Security-Policy", ""))

  def test_3_image_video_audio_media_studio(self):
    # Image tool (PNG -> WebP)
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), color="blue").save(buf, format="PNG")
    buf.seek(0)
    r_img = self.client.post(
        "/api/tools/image",
        data={"operation": "convert", "params_json": '{"format":"webp"}'},
        files={"file": ("test.png", buf, "image/png")},
    )
    self.assertEqual(r_img.status_code, 200)
    self.assertGreater(len(r_img.content), 10)

    # Video & Audio tools via FFmpeg
    tmp_mp4 = os.path.join(api_server.WEB_FILES_DIR, "sample_studio.mp4")
    subprocess.run([
        self.ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=red:s=320x240:d=1",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", tmp_mp4,
    ], capture_output=True, check=True)
    try:
      with open(tmp_mp4, "rb") as f:
        r_vid = self.client.post(
            "/api/tools/video",
            data={"operation": "metadata", "params_json": "{}"},
            files={"file": ("sample.mp4", f, "video/mp4")},
        )
      self.assertEqual(r_vid.status_code, 200)
      self.assertEqual(r_vid.json()["metadata"]["technical"]["resolution"]["value"], "320x240")

      with open(tmp_mp4, "rb") as f:
        r_aud = self.client.post(
            "/api/tools/audio",
            data={"operation": "extract", "params_json": '{"format":"mp3"}'},
            files={"file": ("sample.mp4", f, "video/mp4")},
        )
      self.assertEqual(r_aud.status_code, 200)
      self.assertGreater(len(r_aud.content), 100)
    finally:
      if os.path.exists(tmp_mp4):
        os.remove(tmp_mp4)

  def test_4_pdf_merge_interleave_and_word_converter(self):
    # Create two sample PDFs via text_to_pdf
    r1 = self.client.post("/api/tools/pdf", data={"operation": "text_to_pdf", "params_json": '{"text":"Front Page One"}'})
    self.assertEqual(r1.status_code, 200)
    r2 = self.client.post("/api/tools/pdf", data={"operation": "text_to_pdf", "params_json": '{"text":"Back Page Two"}'})
    self.assertEqual(r2.status_code, 200)

    # Sequential Merge
    rm = self.client.post(
        "/api/tools/pdf",
        data={"operation": "merge", "params_json": "{}"},
        files=[("files", ("a.pdf", r1.content, "application/pdf")), ("files", ("b.pdf", r2.content, "application/pdf"))],
    )
    self.assertEqual(rm.status_code, 200)
    self.assertGreater(len(rm.content), 200)

    # Back-to-Back Interleave
    ri = self.client.post(
        "/api/tools/pdf",
        data={"operation": "interleave", "params_json": "{}"},
        files=[("files", ("front.pdf", r1.content, "application/pdf")), ("files", ("back.pdf", r2.content, "application/pdf"))],
    )
    self.assertEqual(ri.status_code, 200)

    # Watermark + Page Numbers + Rotate + Compress
    rs = self.client.post(
        "/api/tools/pdf",
        data={"operation": "stamp", "params_json": '{"watermark":"SHIVAM DEVELOPER","page_numbers":"1"}'},
        files=[("files", ("merged.pdf", rm.content, "application/pdf"))],
    )
    self.assertEqual(rs.status_code, 200)

    # PDF -> Word (.docx) and Word -> PDF
    r_docx = self.client.post(
        "/api/tools/pdf",
        data={"operation": "pdf_to_word", "params_json": "{}"},
        files=[("files", ("merged.pdf", rm.content, "application/pdf"))],
    )
    self.assertEqual(r_docx.status_code, 200)
    r_back_pdf = self.client.post(
        "/api/tools/pdf",
        data={"operation": "word_to_pdf", "params_json": "{}"},
        files=[("files", ("doc.docx", r_docx.content, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
    )
    self.assertEqual(r_back_pdf.status_code, 200)
    self.assertGreater(len(r_back_pdf.content), 200)

  def test_5_posts_ads_and_admin_deploy_hub(self):
    import zipfile
    # Unauthenticated deploy/post blocked
    self.assertEqual(self.client.post("/api/admin/deploy/site", data={"name": "unauth", "html_code": "<h1>x</h1>"}).status_code, 403)
    adm_login = self.client.post("/api/auth/admin/login", json={"username": "developershivvam", "password": api_server.ADMIN_WEB_PASSWORD})
    headers = {"Authorization": f"Bearer {adm_login.json()['token']}"}

    # Publish Sponsored Ad with image + click tracking
    img_buf = io.BytesIO()
    Image.new("RGB", (120, 80), color="purple").save(img_buf, format="PNG")
    img_buf.seek(0)
    rp = self.client.post(
        "/api/admin/posts",
        headers=headers,
        data={"kind": "ad", "title": "Promo Banner", "body": "Try our bot", "cta_label": "Open", "cta_url": "https://t.me/Reeldownlaoderbyshivam27_bot"},
        files={"file": ("banner.png", img_buf, "image/png")},
    )
    self.assertEqual(rp.status_code, 200)
    post_id = rp.json()["post"]["id"]
    self.assertEqual(self.client.post(f"/api/posts/{post_id}/view").status_code, 200)
    self.assertEqual(self.client.post(f"/api/posts/{post_id}/click").status_code, 200)
    pub = self.client.get("/api/posts")
    self.assertEqual(pub.status_code, 200)
    self.assertTrue(any(p["id"] == post_id and p["clicks"] >= 1 and p.get("views", 0) >= 1 for p in pub.json()["posts"]))
    ads_logs = self.client.get("/api/admin/logs?category=ads", headers=headers)
    self.assertEqual(ads_logs.status_code, 200)
    ad_evs = {r["event_type"] for r in ads_logs.json()["activity_logs"]}
    self.assertIn("POST_AD_VIEWED", ad_evs)
    self.assertIn("POST_AD_CLICKED", ad_evs)
    self.assertIn("metadata_reports", ads_logs.json())
    self.assertEqual(self.client.delete(f"/api/admin/posts/{post_id}", headers=headers).status_code, 200)

    # Deploy static website ZIP & serve live
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
      zf.writestr("site/index.html", "<!doctype html><html><body><h1>Shivam Hosted Site OK</h1></body></html>")
    zbuf.seek(0)
    rs = self.client.post(
        "/api/admin/deploy/site",
        headers=headers,
        data={"name": "test-demo-site"},
        files={"file": ("site.zip", zbuf, "application/zip")},
    )
    self.assertEqual(rs.status_code, 200)
    site_url = rs.json()["url_path"]
    served = self.client.get(site_url)
    self.assertEqual(served.status_code, 200)
    self.assertIn("Shivam Hosted Site OK", served.text)
    self.assertEqual(self.client.delete(f"/api/admin/deploy/{rs.json()['project']['id']}", headers=headers).status_code, 200)

    # Zip-Slip traversal blocked
    bad_z = io.BytesIO()
    with zipfile.ZipFile(bad_z, "w") as zf:
      zf.writestr("../../evil.html", "bad")
    bad_z.seek(0)
    self.assertEqual(
        self.client.post("/api/admin/deploy/site", headers=headers, data={"name": "badzip"}, files={"file": ("bad.zip", bad_z, "application/zip")}).status_code,
        400,
    )

    # Token-only instant bot deploy + delete
    rb = self.client.post(
        "/api/admin/deploy/bot",
        headers=headers,
        data={"name": "InstantTestBot", "bot_token": "123456:TESTTOKEN_ABC", "auto_start": "false"},
    )
    self.assertEqual(rb.status_code, 200)
    bot_id = rb.json()["project"]["id"]
    self.assertIn("...", rb.json()["project"]["masked_token"])
    self.assertEqual(self.client.delete(f"/api/admin/deploy/{bot_id}", headers=headers).status_code, 200)

  def test_6_developer_profile_workspace_deploy_and_webapp_hmac(self):
    import hashlib
    import hmac
    import json
    import time
    import urllib.parse
    import zipfile

    # 1. Public Developer Skills endpoint (personal/resume details locked)
    dp = self.client.get("/api/developer/profile")
    self.assertEqual(dp.status_code, 200)
    prof = dp.json()
    self.assertEqual(prof["name"], "SHIVAM YADAV")
    self.assertTrue(prof.get("locked"))
    self.assertIn("Cybersecurity & Security Operations", prof["skills"])
    for hidden_key in ("email", "phone", "location", "education", "projects", "resume_pdf"):
      self.assertNotIn(hidden_key, prof)

    # 1b. Protected Developer Details unlock & Resume PDF download via shivam@2007
    bad_unlock = self.client.post("/api/developer/unlock", json={"password": "wrong-password"})
    self.assertEqual(bad_unlock.status_code, 401)
    good_unlock = self.client.post("/api/developer/unlock", json={"password": "shivam@2007"})
    self.assertEqual(good_unlock.status_code, 200)
    ujson = good_unlock.json()
    self.assertTrue(ujson.get("unlocked"))
    uprof = ujson["profile"]
    self.assertEqual(uprof["email"], "jarhshivam@gmail.com")
    self.assertEqual(uprof["internship"]["company"], "MasterSoft ERP Solutions")
    self.assertTrue(any("FraudShield" in p["title"] for p in uprof["projects"]))
    self.assertTrue(any("Book Management" in p["title"] for p in uprof["projects"]))
    self.assertNotIn("resume_pdf", uprof)

    # 1c. Password-protected & ATS Resume PDF generation endpoints
    from pypdf import PdfReader as _PdfReader
    bad_pdf = self.client.post("/api/developer/resume-pdf", json={"password": "wrong", "encrypt_pdf": True})
    self.assertEqual(bad_pdf.status_code, 401)

    enc_pdf_res = self.client.post("/api/developer/resume-pdf", json={"password": "shivam@2007", "encrypt_pdf": True})
    self.assertEqual(enc_pdf_res.status_code, 200)
    self.assertIn("application/pdf", enc_pdf_res.headers.get("content-type", ""))
    enc_reader = _PdfReader(io.BytesIO(enc_pdf_res.content))
    self.assertTrue(enc_reader.is_encrypted)
    self.assertEqual(enc_reader.decrypt("wrong"), 0)
    self.assertGreater(enc_reader.decrypt("shivam@2007"), 0)

    ats_pdf_res = self.client.post("/api/developer/resume-pdf", json={"password": "shivam@2007", "encrypt_pdf": False})
    self.assertEqual(ats_pdf_res.status_code, 200)
    ats_reader = _PdfReader(io.BytesIO(ats_pdf_res.content))
    self.assertFalse(ats_reader.is_encrypted)
    ats_text = "\n".join(pg.extract_text() or "" for pg in ats_reader.pages)
    self.assertIn("MasterSoft ERP Solutions", ats_text)
    self.assertIn("Book Management System", ats_text)

    # 2. Signed-in standard user can deploy website ZIP & starter bot, blocked on custom bot code
    email = f"deployuser_{os.getpid()}@test.com"
    reg = self.client.post("/api/auth/register", json={"email": email, "name": "Deployer", "password": "secret123"})
    tok = reg.json()["token"] if reg.status_code == 200 else self.client.post("/api/auth/login", json={"email": email, "password": "secret123"}).json()["token"]
    uheaders = {"Authorization": f"Bearer {tok}"}

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
      zf.writestr("my-app/index.html", "<!doctype html><html><body>Workspace ZIP Live OK</body></html>")
    zbuf.seek(0)
    rs = self.client.post(
        "/api/deploy/site",
        headers=uheaders,
        data={"name": "user-demo-site"},
        files={"file": ("my-app.zip", zbuf, "application/zip")},
    )
    self.assertEqual(rs.status_code, 200)
    site_url = rs.json()["url_path"]
    self.assertEqual(self.client.get(site_url).status_code, 200)
    self.assertEqual(self.client.delete(f"/api/deploy/{rs.json()['project']['id']}", headers=uheaders).status_code, 200)

    # Custom .py bot blocked for non-admin, starter bot allowed
    custom_blocked = self.client.post(
        "/api/deploy/bot",
        headers=uheaders,
        data={"name": "CustomNonAdmin", "bot_token": "123456:TESTTOKEN_NONADM", "code_text": "print(1)", "auto_start": "false"},
    )
    self.assertEqual(custom_blocked.status_code, 403)
    starter_ok = self.client.post(
        "/api/deploy/bot",
        headers=uheaders,
        data={"name": "StarterUserBot", "bot_token": "123456:TESTTOKEN_USEROK", "auto_start": "false"},
    )
    self.assertEqual(starter_ok.status_code, 200)
    self.assertEqual(self.client.delete(f"/api/deploy/{starter_ok.json()['project']['id']}", headers=uheaders).status_code, 200)

    # 3. Telegram WebApp HMAC auth
    if not api_server.BOT_TOKEN:
      api_server.BOT_TOKEN = "123456:TEST_WEBAPP_HMAC_TOKEN"
    self.assertEqual(self.client.post("/api/auth/telegram-webapp", json={"init_data": "hash=bad"}).status_code, 401)
    tg_user = json.dumps({"id": 8896659111, "username": "developershivvam", "first_name": "Shivam"})
    fields = {"auth_date": str(int(time.time())), "user": tg_user}
    check_str = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", api_server.BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
    init_data = urllib.parse.urlencode(fields)
    wa = self.client.post("/api/auth/telegram-webapp", json={"init_data": init_data})
    self.assertEqual(wa.status_code, 200)
    self.assertEqual(wa.json()["user"]["role"], "admin")

    # 4. Route-level SEO & Google Search Console verification file checks (if built dist exists)
    if os.path.isdir(api_server.WEB_DIST_DIR):
      gfile = self.client.get("/google1724f12ad0982500.html")
      self.assertEqual(gfile.status_code, 200)
      self.assertIn("google1724f12ad0982500.html", gfile.text)
      sm = self.client.get("/sitemap.xml")
      self.assertEqual(sm.status_code, 200)
      self.assertIn("https://reels-bot-production-7f787b35.up.railway.app/developer", sm.text)
      self.assertIn("https://reels-bot-production-7f787b35.up.railway.app/sites/resume-shivam/", sm.text)
      self.assertNotIn("Shivam_Yadav_SOC_Analyst_Resume.pdf", sm.text)
      old_pdf = self.client.get("/Shivam_Yadav_SOC_Analyst_Resume.pdf")
      self.assertNotIn("application/pdf", old_pdf.headers.get("content-type", ""))
      self.assertFalse(old_pdf.content.startswith(b"%PDF"))

    # 5. Dedicated password-gated Resume Shivam website link (/sites/resume-shivam/ & /resume-shivam)
    for route in ("/sites/resume-shivam/", "/resume-shivam"):
      rsite = self.client.get(route)
      self.assertEqual(rsite.status_code, 200)
      self.assertIn("Resume Shivam", rsite.text)
      self.assertIn("@developershivvam", rsite.text)
      self.assertIn("https://t.me/developershivvam", rsite.text)
      for secret_tok in ("shivam@2007", "jarhshivam@gmail.com", "8960395474", "MasterSoft"):
        self.assertNotIn(secret_tok, rsite.text)

    # 6. Admin Logs, Deeds, Category Filtering, Visitors & Audit Export
    vis = self.client.post(
        "/api/telemetry/heartbeat",
        json={"session_id": "test_sid_deeds", "page": "resume-shivam", "duration_sec": 42, "action": True},
    )
    self.assertEqual(vis.status_code, 200)

    adm_login = self.client.post("/api/auth/admin/login", json={"username": "developershivvam", "password": api_server.ADMIN_WEB_PASSWORD})
    self.assertEqual(adm_login.status_code, 200)
    aheaders = {"Authorization": f"Bearer {adm_login.json()['token']}"}

    ov_res = self.client.get("/api/admin/overview", headers=aheaders)
    self.assertEqual(ov_res.status_code, 200)
    ov_json = ov_res.json()
    self.assertIn("activity_summary", ov_json)
    self.assertGreaterEqual(ov_json["activity_summary"]["resume_events"], 2)

    all_logs = self.client.get("/api/admin/logs", headers=aheaders)
    self.assertEqual(all_logs.status_code, 200)
    ljson = all_logs.json()
    sec_types = {e["event_type"] for e in ljson["security_events"]}
    self.assertIn("UNAUTHORIZED_DEV_UNLOCK", sec_types)
    self.assertIn("UNAUTHORIZED_DEV_PDF", sec_types)
    self.assertTrue(any(v["page"] == "resume-shivam" for v in ljson["web_visitors"]))
    self.assertIn("server_logs", ljson)

    res_cat = self.client.get("/api/admin/logs?category=resume&q=DEV_", headers=aheaders)
    self.assertEqual(res_cat.status_code, 200)
    self.assertTrue(any(r["event_type"] == "DEV_DETAILS_UNLOCKED" for r in res_cat.json()["activity_logs"]))

    exp = self.client.get("/api/admin/logs/export", headers=aheaders)
    self.assertEqual(exp.status_code, 200)
    self.assertIn("activity_logs", exp.json())
    self.assertIn("web_visitors", exp.json())

    # Standard user blocked from admin audit export & cleanup
    self.assertEqual(self.client.get("/api/admin/logs/export", headers=uheaders).status_code, 403)
    self.assertEqual(self.client.post("/api/admin/logs/cleanup", headers=aheaders).status_code, 200)


if __name__ == "__main__":
  unittest.main(verbosity=2)
