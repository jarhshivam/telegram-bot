import asyncio
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from monitoring import BotDatabase
import bot as bot_mod


class TestBotFeatures(unittest.TestCase):
  def setUp(self):
    self.tmp_dir = tempfile.TemporaryDirectory()
    self.db_path = os.path.join(self.tmp_dir.name, "test.db")
    conn = sqlite3.connect(self.db_path)
    try:
      conn.execute("""
        CREATE TABLE users (
          user_id INTEGER PRIMARY KEY,
          username TEXT,
          first_name TEXT,
          joined_date TIMESTAMP
        )
      """)
      conn.execute(
          "INSERT INTO users VALUES (111, 'legacy_user', 'Legacy', '2026-01-01 00:00:00')"
      )
      conn.commit()
    finally:
      conn.close()
    self.db = BotDatabase(
        self.db_path, "@reeldownloadershivam", "https://t.me/reeldownloadershivam"
    )
    bot_mod.db = self.db

  def tearDown(self):
    self.tmp_dir.cleanup()

  def test_safe_migration_preserves_existing_users(self):
    users = self.db.get_all_user_ids()
    self.assertIn(111, users)
    data = self.db.get_user_stored_data(111)
    self.assertEqual(data["user"]["username"], "legacy_user")
    self.assertEqual(data["user"]["broadcast_consent"], 1)

  def test_admin_username_developershivvam(self):
    admin_u = MagicMock(id=7777777, username="developershivvam", first_name="Shivam")
    normal_u = MagicMock(id=8888888, username="randomuser", first_name="Random")
    self.assertTrue(bot_mod._is_admin(admin_u))
    self.assertFalse(bot_mod._is_admin(normal_u))

  def test_activity_logging_and_chronological_search(self):
    self.db.log_activity(222, "alice", "BOT_START", status="ok")
    self.db.log_activity(222, "alice", "YOUTUBE_DOWNLOAD_REQUESTED", file_name="https://youtube.com/shorts/abc", file_type="youtube", status="requested")
    self.db.log_activity(222, "alice", "DOWNLOAD_COMPLETED", file_name="clip.mp4", file_type="mp4", status="completed")
    self.db.log_activity(333, "bob", "DOCUMENT_UPLOAD", file_name="doc.pdf", file_type="application/pdf", status="received")

    res_uid = self.db.search_activity_logs(user_id=222, chronological=True)
    self.assertEqual([r["event_type"] for r in res_uid], ["BOT_START", "YOUTUBE_DOWNLOAD_REQUESTED", "DOWNLOAD_COMPLETED"])

    dl_rows = self.db.get_download_activity(limit=10)
    self.assertEqual(len(dl_rows), 2)

  def test_notification_rate_limiting_and_toggle(self):
    self.assertTrue(self.db.should_notify_admin(555, "DOWNLOAD_REQUEST"))
    self.assertFalse(self.db.should_notify_admin(555, "DOWNLOAD_REQUEST"))
    self.db.set_setting("live_notifications", "0")
    self.assertFalse(self.db.should_notify_admin(556, "BOT_START"))

  def test_force_join_and_youtube_error_handling(self):
    async def run_async_checks():
      ctx = MagicMock()
      ctx.bot.send_message = AsyncMock()
      ctx.bot.edit_message_text = AsyncMock()

      # 1. Non-joined ('left') user blocked with exact message & buttons
      ctx.bot.get_chat_member = AsyncMock(return_value=MagicMock(status="left"))
      upd = MagicMock()
      upd.effective_user = MagicMock(id=999, username="nonmember", first_name="Non")
      upd.effective_chat = MagicMock(id=999)
      upd.message = MagicMock(reply_text=AsyncMock())
      upd.callback_query = None
      self.assertFalse(await bot_mod.check_membership(upd, ctx))
      msg_text, msg_kwargs = upd.message.reply_text.call_args[0][0], upd.message.reply_text.call_args[1]
      self.assertIn("JOIN OUR CHANNEL FIRST", msg_text)
      btn_labels = [b.text for row in msg_kwargs["reply_markup"].inline_keyboard for b in row]
      self.assertIn("📢 JOIN CHANNEL", btn_labels)
      self.assertIn("✅ VERIFY JOIN", btn_labels)

      # 2. API error MUST NOT grant access
      ctx.bot.get_chat_member = AsyncMock(side_effect=Exception("Bad Request: member list is inaccessible"))
      upd.message.reply_text.reset_mock()
      self.assertFalse(await bot_mod.check_membership(upd, ctx))
      self.assertIn("MEMBERSHIP VERIFICATION FAILED", upd.message.reply_text.call_args[0][0])

      # 3. Joined ('member') user allowed & /start works + Deploy & Developer buttons visible
      ctx.bot.get_chat_member = AsyncMock(return_value=MagicMock(status="member"))
      self.assertTrue(await bot_mod.check_membership(upd, ctx))
      await bot_mod.start(upd, ctx)
      self.assertIn("WELCOME TO DEVELOPER BOT", upd.message.reply_text.call_args[0][0])
      start_btns = [b.text for row in upd.message.reply_text.call_args[1]["reply_markup"].inline_keyboard for b in row]
      self.assertIn("🌐 Deploy Website (ZIP)", start_btns)
      self.assertIn("🤖 Deploy Bot (Token+ZIP)", start_btns)
      self.assertIn("👨‍💻 Developer Skills", start_btns)

      # 3b. Developer command shows Skills only without personal contact/address/resume details
      upd.message.reply_text.reset_mock()
      await bot_mod.developer_command(upd, ctx)
      dev_msg = upd.message.reply_text.call_args[0][0]
      self.assertIn("DEVELOPER SKILLS", dev_msg)
      self.assertIn("Cybersecurity", dev_msg)
      self.assertNotIn("Bhavan's College", dev_msg)
      self.assertNotIn("FraudShield", dev_msg)
      self.assertNotIn("jarhshivam@gmail.com", dev_msg)
      self.assertNotIn("8960395474", dev_msg)

      # 3c. Password-protected Developer Details unlock via shivam@2007
      ctx.user_data = {"deploy_state": "dev_unlock_password"}
      upd.message.text = "wrongpass"
      upd.message.delete = AsyncMock()
      upd.message.reply_text.reset_mock()
      handled_bad = await bot_mod._handle_deploy_state_input(upd, ctx)
      self.assertTrue(handled_bad)
      self.assertIn("Incorrect password", upd.message.reply_text.call_args[0][0])

      ctx.user_data = {"deploy_state": "dev_unlock_password"}
      upd.message.text = "shivam@2007"
      upd.message.reply_text.reset_mock()
      handled_good = await bot_mod._handle_deploy_state_input(upd, ctx)
      self.assertTrue(handled_good)
      self.assertTrue(ctx.user_data.get("dev_unlocked"))
      unlocked_msg = upd.message.reply_text.call_args[0][0]
      self.assertIn("UNLOCKED DEVELOPER DETAILS", unlocked_msg)
      self.assertIn("MasterSoft ERP Solutions", unlocked_msg)
      self.assertIn("7.25", unlocked_msg)
      self.assertIn("Book Management System (NoSQL)", unlocked_msg)
      self.assertIn("jarhshivam@gmail.com", unlocked_msg)
      unlocked_btns = [b.text for row in upd.message.reply_text.call_args[1]["reply_markup"].inline_keyboard for b in row]
      self.assertIn("🔐 Download Locked Resume PDF", unlocked_btns)
      self.assertIn("📄 Download ATS Resume PDF", unlocked_btns)
      self.assertIn("🌐 Resume Shivam Site", unlocked_btns)

      # 3d. Resume PDF download button requires unlocked session & sends encrypted PDF when unlocked
      from pypdf import PdfReader as _PdfReader
      upd.callback_query = MagicMock(
          data="dev_pdf_locked",
          answer=AsyncMock(),
          message=MagicMock(reply_text=AsyncMock(), reply_document=AsyncMock()),
      )
      ctx.user_data = {}
      await bot_mod.button_callback(upd, ctx)
      self.assertIn("Protected Resume PDF", upd.callback_query.message.reply_text.call_args[0][0])
      self.assertEqual(ctx.user_data.get("pending_dev_pdf"), "locked")

      ctx.user_data = {"dev_unlocked": True}
      upd.callback_query.message.reply_document.reset_mock()
      await bot_mod.button_callback(upd, ctx)
      doc_call = upd.callback_query.message.reply_document.call_args[1]
      enc_r = _PdfReader(doc_call["document"])
      self.assertTrue(enc_r.is_encrypted)
      self.assertGreater(enc_r.decrypt("shivam@2007"), 0)
      upd.callback_query = None

      # 3c. Member 1-step ZIP website deploy inside Telegram Bot -> live URL + button
      import io
      import zipfile
      zbuf = io.BytesIO()
      with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("index.html", "<!doctype html><html><body>TG Bot Site Live</body></html>")
      ctx.user_data = {}
      ctx.args = []
      await bot_mod.deploysite_command(upd, ctx)
      self.assertEqual(ctx.user_data.get("deploy_state"), "hub_site_name")
      upd.message.reply_text.reset_mock()
      mock_doc = MagicMock(file_name="tg-portfolio.zip", file_size=256)
      mock_doc.get_file = AsyncMock(return_value=MagicMock(download_as_bytearray=AsyncMock(return_value=bytearray(zbuf.getvalue()))))
      upd.message.document = mock_doc
      self.assertTrue(await bot_mod._handle_deploy_state_input(upd, ctx))
      site_msg = upd.message.reply_text.call_args[0][0]
      self.assertIn("Website Deployed & LIVE", site_msg)
      self.assertIn("/sites/tg-portfolio", site_msg)
      upd.message.document = None
      self.db.delete_deployed_project("site_tg-portfolio")

      # 4. YouTube verification error shows friendly message & logs failure
      upd.message.text = "https://www.youtube.com/shorts/ndCF7K9260U"
      upd.message.reply_text = AsyncMock(return_value=MagicMock(message_id=42))
      ctx.user_data = {}
      with patch("yt_dlp.YoutubeDL") as mock_ydl:
        mock_ydl.return_value.__enter__.return_value.extract_info.side_effect = Exception(
            "ERROR: [youtube] ndCF7K9260U: Sign in to confirm you're not a bot."
        )
        await bot_mod.handle_message(upd, ctx)
      edited_text = ctx.bot.edit_message_text.call_args.kwargs["text"]
      self.assertIn("YouTube Download Temporarily Unavailable", edited_text)
      self.assertNotIn("Sign in to confirm", edited_text)
      failed_logs = self.db.search_activity_logs(user_id=999, event_type="DOWNLOAD_FAILED")
      self.assertEqual(len(failed_logs), 1)
      self.assertIn("yt-dlp=", failed_logs[0]["metadata"])

      # 5. Admin @developershivvam allowed /admin + deeds/visitors monitoring
      upd.effective_user = MagicMock(id=7777777, username="developershivvam", first_name="Shivam")
      upd.message.reply_text.reset_mock()
      await bot_mod.admin_portal(upd, ctx)
      self.assertIn("ADMIN CONTROL PORTAL", upd.message.reply_text.call_args[0][0])

      self.db.upsert_web_visitor("sess_bot_vis", "203.0.113.5", "UA", "resume-shivam", duration_sec=19)
      upd.callback_query = MagicMock(data="sec_deeds", answer=AsyncMock(), message=MagicMock(edit_text=AsyncMock()))
      await bot_mod.button_callback(upd, ctx)
      self.assertIn("RECENT WEB, VIDEO AD, RESUME & DEPLOY DEEDS", upd.callback_query.message.edit_text.call_args[0][0])

      upd.callback_query = MagicMock(data="sec_visitors", answer=AsyncMock(), message=MagicMock(edit_text=AsyncMock()))
      await bot_mod.button_callback(upd, ctx)
      vis_txt = upd.callback_query.message.edit_text.call_args[0][0]
      self.assertIn("203.0.113.5", vis_txt)
      self.assertIn("resume-shivam", vis_txt)
      upd.callback_query = None

    asyncio.run(run_async_checks())


if __name__ == "__main__":
  unittest.main(verbosity=2)
