from contextlib import contextmanager
import logging
import sqlite3
import time
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


class BotDatabase:
  """Manages SQLite persistence, safe migrations, activity logs, and bot settings."""

  def __init__(self, db_path: str, default_group_id: int, default_invite_link: str):
    self.db_path = db_path
    self.default_group_id = str(default_group_id)
    self.default_invite_link = default_invite_link
    self._last_notify_at: dict[tuple[int, str], float] = {}
    self.init_and_migrate()

  @contextmanager
  def _connect(self):
    conn = sqlite3.connect(self.db_path, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
      yield conn
    finally:
      conn.close()

  def init_and_migrate(self):
    """Creates tables if missing and safely migrates existing tables without data loss."""
    with self._connect() as conn:
      conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
          user_id INTEGER PRIMARY KEY,
          username TEXT,
          first_name TEXT,
          joined_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      existing_cols = {
          row["name"]
          for row in conn.execute("PRAGMA table_info(users)").fetchall()
      }
      migrations = {
          "membership_status": "TEXT DEFAULT 'unknown'",
          "broadcast_consent": "INTEGER DEFAULT 1",
          "unsubscribed": "INTEGER DEFAULT 0",
          "last_active": "TIMESTAMP",
      }
      for col, col_def in migrations.items():
        if col not in existing_cols:
          conn.execute(f"ALTER TABLE users ADD COLUMN {col} {col_def}")

      conn.execute("""
        CREATE TABLE IF NOT EXISTS downloads (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER,
          username TEXT,
          first_name TEXT,
          video_url TEXT,
          video_title TEXT,
          download_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS activity_logs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          telegram_user_id INTEGER NOT NULL,
          username TEXT,
          event_type TEXT NOT NULL,
          file_name TEXT,
          file_type TEXT,
          file_id TEXT,
          timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          status TEXT,
          metadata TEXT
        )
      """)
      conn.execute(
          "CREATE INDEX IF NOT EXISTS idx_activity_user_time "
          "ON activity_logs(telegram_user_id, timestamp)"
      )
      conn.execute(
          "CREATE INDEX IF NOT EXISTS idx_activity_event_time "
          "ON activity_logs(event_type, timestamp)"
      )

      conn.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_history (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          admin_id INTEGER,
          message_type TEXT,
          preview_text TEXT,
          total_recipients INTEGER,
          successful INTEGER,
          failed INTEGER,
          blocked INTEGER,
          status TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS bot_settings (
          key TEXT PRIMARY KEY,
          value TEXT
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS metadata_reports (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL,
          username TEXT,
          video_title TEXT,
          platform TEXT,
          source_url TEXT,
          has_gps INTEGER DEFAULT 0,
          has_device INTEGER DEFAULT 0,
          missing_fields_count INTEGER DEFAULT 0,
          report_json TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)
      conn.execute(
          "CREATE INDEX IF NOT EXISTS idx_meta_user_time "
          "ON metadata_reports(user_id, created_at)"
      )

      conn.execute("""
        CREATE TABLE IF NOT EXISTS web_users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          email TEXT UNIQUE NOT NULL,
          name TEXT NOT NULL,
          password_hash TEXT NOT NULL,
          role TEXT DEFAULT 'user',
          status TEXT DEFAULT 'active',
          theme TEXT DEFAULT 'dark',
          language TEXT DEFAULT 'en',
          default_quality TEXT DEFAULT '720p',
          default_format TEXT DEFAULT 'mp4',
          daily_limit INTEGER DEFAULT 50,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS download_jobs (
          id TEXT PRIMARY KEY,
          web_user_id INTEGER,
          url TEXT NOT NULL,
          platform TEXT,
          media_type TEXT,
          title TEXT,
          quality TEXT,
          format TEXT,
          folder TEXT DEFAULT 'General',
          status TEXT DEFAULT 'queued',
          progress REAL DEFAULT 0,
          speed TEXT DEFAULT '-',
          eta TEXT DEFAULT '-',
          file_size INTEGER DEFAULT 0,
          file_path TEXT,
          is_favorite INTEGER DEFAULT 0,
          error_message TEXT,
          metadata_json TEXT,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_downloads (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          web_user_id INTEGER,
          url TEXT NOT NULL,
          quality TEXT DEFAULT '720p',
          format TEXT DEFAULT 'mp4',
          run_at TEXT NOT NULL,
          status TEXT DEFAULT 'scheduled',
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS download_presets (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          web_user_id INTEGER,
          name TEXT NOT NULL,
          platform TEXT DEFAULT 'All',
          quality TEXT DEFAULT '720p',
          format TEXT DEFAULT 'mp4',
          folder TEXT DEFAULT 'General',
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS web_visitors (
          session_id TEXT PRIMARY KEY,
          ip_address TEXT,
          user_agent TEXT,
          page TEXT,
          referrer TEXT,
          user_email TEXT,
          started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          duration_sec INTEGER DEFAULT 0,
          actions_count INTEGER DEFAULT 1
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS posts_ads (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          kind TEXT DEFAULT 'post',
          title TEXT NOT NULL,
          body TEXT DEFAULT '',
          media_type TEXT DEFAULT 'none',
          media_path TEXT DEFAULT '',
          cta_label TEXT DEFAULT 'Visit Link',
          cta_url TEXT DEFAULT '',
          is_active INTEGER DEFAULT 1,
          clicks INTEGER DEFAULT 0,
          created_by TEXT DEFAULT 'admin',
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS deployed_projects (
          id TEXT PRIMARY KEY,
          kind TEXT NOT NULL,
          name TEXT NOT NULL,
          slug TEXT NOT NULL,
          entry_file TEXT DEFAULT '',
          bot_token TEXT DEFAULT '',
          project_dir TEXT NOT NULL,
          status TEXT DEFAULT 'active',
          pid INTEGER DEFAULT 0,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      """)

      web_cols = {row[1] for row in conn.execute("PRAGMA table_info(web_users)").fetchall()}
      if "totp_secret" not in web_cols:
        conn.execute("ALTER TABLE web_users ADD COLUMN totp_secret TEXT DEFAULT ''")
      if "totp_enabled" not in web_cols:
        conn.execute("ALTER TABLE web_users ADD COLUMN totp_enabled INTEGER DEFAULT 0")

      dp_cols = {row[1] for row in conn.execute("PRAGMA table_info(deployed_projects)").fetchall()}
      if "owner_id" not in dp_cols:
        conn.execute("ALTER TABLE deployed_projects ADD COLUMN owner_id TEXT DEFAULT 'admin'")
      if "bot_username" not in dp_cols:
        conn.execute("ALTER TABLE deployed_projects ADD COLUMN bot_username TEXT DEFAULT ''")

      pa_cols = {row[1] for row in conn.execute("PRAGMA table_info(posts_ads)").fetchall()}
      if "views" not in pa_cols:
        conn.execute("ALTER TABLE posts_ads ADD COLUMN views INTEGER DEFAULT 0")

      defaults = {
          "required_chat_id": self.default_group_id,
          "invite_link": self.default_invite_link,
          "force_join_enabled": "1",
          "live_notifications": "1",
          "notify_rate_limit_sec": "10",
          "log_retention_days": "30",
          "maintenance_mode": "0",
      }
      for key, val in defaults.items():
        conn.execute(
            "INSERT OR IGNORE INTO bot_settings (key, value) VALUES (?, ?)",
            (key, val),
        )

      # Migrate old default group to new mandatory channel if unchanged
      cur_chat = conn.execute(
          "SELECT value FROM bot_settings WHERE key = 'required_chat_id'"
      ).fetchone()
      if cur_chat and cur_chat["value"] == "-1004301291393":
        conn.execute(
            "UPDATE bot_settings SET value = ? WHERE key = 'required_chat_id'",
            (self.default_group_id,),
        )
        conn.execute(
            "UPDATE bot_settings SET value = ? WHERE key = 'invite_link'",
            (self.default_invite_link,),
        )

      conn.commit()
    logger.info("Database initialized and migrated successfully.")

  # --- SETTINGS ---
  def get_setting(self, key: str, default: str = "") -> str:
    with self._connect() as conn:
      row = conn.execute(
          "SELECT value FROM bot_settings WHERE key = ?", (key,)
      ).fetchone()
      return row["value"] if row else default

  def set_setting(self, key: str, value: str):
    with self._connect() as conn:
      conn.execute(
          "INSERT INTO bot_settings (key, value) VALUES (?, ?) "
          "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
          (key, str(value)),
      )
      conn.commit()

  def get_all_settings(self) -> dict[str, str]:
    with self._connect() as conn:
      rows = conn.execute("SELECT key, value FROM bot_settings").fetchall()
      return {row["key"]: row["value"] for row in rows}

  # --- USERS & CONSENT ---
  def track_user(self, user_id: int, username: str, first_name: str):
    with self._connect() as conn:
      conn.execute(
          """
          INSERT INTO users (user_id, username, first_name, joined_date, last_active)
          VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
          ON CONFLICT(user_id) DO UPDATE SET
            username=excluded.username,
            first_name=excluded.first_name,
            last_active=CURRENT_TIMESTAMP
          """,
          (user_id, username or "", first_name or ""),
      )
      conn.commit()

  def update_membership_status(self, user_id: int, status: str):
    with self._connect() as conn:
      conn.execute(
          "UPDATE users SET membership_status = ? WHERE user_id = ?",
          (status, user_id),
      )
      conn.commit()

  def set_broadcast_consent(self, user_id: int, subscribed: bool):
    with self._connect() as conn:
      conn.execute(
          "UPDATE users SET broadcast_consent = ?, unsubscribed = ? WHERE user_id = ?",
          (1 if subscribed else 0, 0 if subscribed else 1, user_id),
      )
      conn.commit()

  def get_subscribed_user_ids(self) -> list[int]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT DISTINCT user_id FROM users "
          "WHERE COALESCE(broadcast_consent, 1) = 1 AND COALESCE(unsubscribed, 0) = 0"
      ).fetchall()
      return [row["user_id"] for row in rows]

  def get_all_user_ids(self) -> list[int]:
    with self._connect() as conn:
      rows = conn.execute("SELECT DISTINCT user_id FROM users").fetchall()
      return [row["user_id"] for row in rows]

  def get_recent_users(self, limit: int = 10) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT user_id, username, first_name, joined_date, membership_status, unsubscribed "
          "FROM users ORDER BY joined_date DESC LIMIT ?",
          (limit,),
      ).fetchall()
      return [dict(r) for r in rows]

  def get_user_stored_data(self, user_id: int) -> dict:
    with self._connect() as conn:
      user_row = conn.execute(
          "SELECT user_id, username, first_name, joined_date, membership_status, "
          "broadcast_consent, unsubscribed FROM users WHERE user_id = ?",
          (user_id,),
      ).fetchone()
      act_count = conn.execute(
          "SELECT COUNT(*) FROM activity_logs WHERE telegram_user_id = ?",
          (user_id,),
      ).fetchone()[0]
      dl_count = conn.execute(
          "SELECT COUNT(*) FROM downloads WHERE user_id = ?",
          (user_id,),
      ).fetchone()[0]
      return {
          "user": dict(user_row) if user_row else None,
          "activity_count": act_count,
          "download_count": dl_count,
      }

  # --- DOWNLOADS & STATS ---
  def track_download(
      self, user_id: int, username: str, first_name: str, url: str, title: str
  ):
    with self._connect() as conn:
      conn.execute(
          "INSERT INTO downloads (user_id, username, first_name, video_url, video_title) "
          "VALUES (?, ?, ?, ?, ?)",
          (user_id, username or "", first_name or "", url, title or ""),
      )
      conn.commit()

  def get_stats(self) -> dict:
    with self._connect() as conn:
      total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
      subscribed_users = conn.execute(
          "SELECT COUNT(*) FROM users WHERE COALESCE(broadcast_consent, 1) = 1 AND COALESCE(unsubscribed, 0) = 0"
      ).fetchone()[0]
      total_downloads = conn.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
      today_downloads = conn.execute(
          "SELECT COUNT(*) FROM downloads WHERE DATE(download_date) = DATE('now')"
      ).fetchone()[0]
      total_events = conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0]
      return {
          "total_users": total_users,
          "subscribed_users": subscribed_users,
          "total_downloads": total_downloads,
          "today_downloads": today_downloads,
          "total_events": total_events,
      }

  def get_recent_downloads(self, limit: int = 8) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT user_id, username, first_name, video_url, video_title, download_date "
          "FROM downloads ORDER BY id DESC LIMIT ?",
          (limit,),
      ).fetchall()
      return [dict(r) for r in rows]

  # --- ACTIVITY LOGGING & SECURITY MONITORING ---
  def log_activity(
      self,
      telegram_user_id: int,
      username: str,
      event_type: str,
      file_name: str = "",
      file_type: str = "",
      file_id: str = "",
      status: str = "ok",
      metadata: str = "",
  ):
    try:
      with self._connect() as conn:
        conn.execute(
            """
            INSERT INTO activity_logs
              (telegram_user_id, username, event_type, file_name, file_type, file_id, status, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                telegram_user_id,
                username or "",
                event_type,
                (file_name or "")[:200],
                (file_type or "")[:50],
                (file_id or "")[:150],
                (status or "ok")[:40],
                (metadata or "")[:400],
            ),
        )
        conn.commit()
    except Exception as e:
      logger.error(f"Activity logging failed: {e}")

  def cleanup_old_logs(self):
    days = int(self.get_setting("log_retention_days", "30") or "30")
    if days <= 0:
      return
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    with self._connect() as conn:
      conn.execute("DELETE FROM activity_logs WHERE timestamp < ?", (cutoff,))
      conn.commit()

  def search_activity_logs(
      self,
      user_id: int | None = None,
      username: str | None = None,
      event_type: str | None = None,
      file_name: str | None = None,
      start_date: str | None = None,
      end_date: str | None = None,
      limit: int = 15,
      chronological: bool = True,
  ) -> list[dict]:
    clauses = []
    params = []
    if user_id is not None:
      clauses.append("telegram_user_id = ?")
      params.append(user_id)
    if username:
      clauses.append("LOWER(username) LIKE ?")
      params.append(f"%{username.lstrip('@').lower()}%")
    if event_type:
      clauses.append("UPPER(event_type) LIKE ?")
      params.append(f"%{event_type.upper()}%")
    if file_name:
      clauses.append("LOWER(file_name) LIKE ?")
      params.append(f"%{file_name.lower()}%")
    if start_date:
      clauses.append("DATE(timestamp) >= DATE(?)")
      params.append(start_date)
    if end_date:
      clauses.append("DATE(timestamp) <= DATE(?)")
      params.append(end_date)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = "ASC" if chronological else "DESC"
    with self._connect() as conn:
      rows = conn.execute(
          f"SELECT * FROM activity_logs {where_sql} ORDER BY id {order_sql} LIMIT ?",
          (*params, limit),
      ).fetchall()
      return [dict(r) for r in rows]

  SECURITY_EVENT_TYPES = (
      "MEMBERSHIP_DENIED",
      "LEFT_COMMUNITY",
      "UNAUTHORIZED_ADMIN",
      "UNAUTHORIZED_WEB_ADMIN",
      "UNAUTHORIZED_DEV_UNLOCK",
      "UNAUTHORIZED_BOT_DEV_UNLOCK",
      "UNAUTHORIZED_DEV_PDF",
      "WEB_LOGIN_FAILED",
      "WEB_REGISTER_BLOCKED",
      "BOT_ERROR",
      "DOWNLOAD_FAILED",
      "WEB_DOWNLOAD_FAILED",
      "WEB_DOWNLOAD_DELETED",
      "PROJECT_DELETED",
      "ADMIN_POST_DELETED",
  )

  DOWNLOAD_EVENT_TYPES = (
      "YOUTUBE_DOWNLOAD_REQUESTED",
      "DOWNLOAD_REQUEST",
      "DOWNLOAD_PROCESSING_STARTED",
      "DOWNLOAD_STARTED",
      "DOWNLOAD_COMPLETED",
      "DOWNLOAD_FAILED",
      "DOWNLOAD_CANCELLED",
      "WEB_DOWNLOAD_START",
      "WEB_DOWNLOAD_COMPLETED",
      "WEB_DOWNLOAD_FAILED",
      "WEB_DOWNLOAD_DELETED",
      "WEB_JOB_ACTION",
  )

  CATEGORY_EVENT_MAP = {
      "downloads": DOWNLOAD_EVENT_TYPES,
      "security": SECURITY_EVENT_TYPES,
      "resume": (
          "DEV_DETAILS_UNLOCKED",
          "UNAUTHORIZED_DEV_UNLOCK",
          "DEV_RESUME_PDF_DOWNLOADED",
          "UNAUTHORIZED_DEV_PDF",
          "BOT_DEV_UNLOCKED",
          "UNAUTHORIZED_BOT_DEV_UNLOCK",
          "BOT_DEV_PDF_DOWNLOADED",
      ),
      "deploy": (
          "ADMIN_SITE_DEPLOYED",
          "USER_SITE_DEPLOYED",
          "ADMIN_BOT_DEPLOYED",
          "USER_BOT_DEPLOYED",
          "PROJECT_DELETED",
          "ADMIN_POST_CREATED",
          "ADMIN_POST_TOGGLED",
          "ADMIN_POST_DELETED",
      ),
      "tools": (
          "WEB_PDF_TOOL",
          "BOT_PDF_TOOL",
          "WEB_VIDEO_TOOL",
          "WEB_AUDIO_TOOL",
          "WEB_IMAGE_TOOL",
      ),
      "ads": (
          "POST_AD_VIEWED",
          "POST_AD_CLICKED",
          "ADMIN_POST_CREATED",
          "ADMIN_POST_TOGGLED",
          "ADMIN_POST_DELETED",
      ),
      "auth": (
          "BOT_START",
          "WEB_REGISTER",
          "WEB_REGISTER_BLOCKED",
          "WEB_LOGIN",
          "WEB_LOGIN_FAILED",
          "WEB_ADMIN_LOGIN",
          "MINIAPP_ADMIN_LOGIN",
          "MINIAPP_USER_LOGIN",
          "WEB_2FA_ENABLED",
          "VERIFIED_MEMBER",
          "SUBSCRIBE",
          "UNSUBSCRIBE",
          "ADMIN_USER_STATUS",
          "ADMIN_SETTINGS_UPDATED",
          "ADMIN_BACKUP_EXPORTED",
          "ADMIN_WEB_BROADCAST",
      ),
  }

  def search_admin_deeds(
      self,
      q: str = "",
      category: str = "all",
      status: str = "",
      limit: int = 200,
  ) -> list[dict]:
    """Searches all logged bot & web user deeds by query, category, and status."""
    clauses = []
    params: list = []
    q_clean = (q or "").strip().lower()
    if q_clean:
      like = f"%{q_clean}%"
      clauses.append(
          "(LOWER(COALESCE(username,'')) LIKE ? OR CAST(telegram_user_id AS TEXT) LIKE ? "
          "OR LOWER(event_type) LIKE ? OR LOWER(COALESCE(file_name,'')) LIKE ? "
          "OR LOWER(COALESCE(metadata,'')) LIKE ?)"
      )
      params.extend([like, like, like, like, like])
    cat_key = (category or "all").strip().lower()
    if cat_key != "all" and cat_key in self.CATEGORY_EVENT_MAP:
      ev_list = self.CATEGORY_EVENT_MAP[cat_key]
      ph = ",".join("?" for _ in ev_list)
      clauses.append(f"event_type IN ({ph})")
      params.extend(ev_list)
    st_clean = (status or "").strip().lower()
    if st_clean and st_clean != "all":
      clauses.append("LOWER(COALESCE(status,'')) = ?")
      params.append(st_clean)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with self._connect() as conn:
      rows = conn.execute(
          f"SELECT * FROM activity_logs {where_sql} ORDER BY id DESC LIMIT ?",
          (*params, max(1, min(int(limit or 200), 500))),
      ).fetchall()
      return [dict(r) for r in rows]

  def get_activity_summary(self) -> dict:
    """Returns summary counts across all activity, security, download, tool, and visitor logs."""
    cutoff_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    with self._connect() as conn:
      total_events = conn.execute("SELECT COUNT(*) FROM activity_logs").fetchone()[0]
      events_24h = conn.execute(
          "SELECT COUNT(*) FROM activity_logs WHERE timestamp >= ?", (cutoff_24h,)
      ).fetchone()[0]

      def _cnt(types: tuple[str, ...]) -> int:
        ph = ",".join("?" for _ in types)
        return conn.execute(f"SELECT COUNT(*) FROM activity_logs WHERE event_type IN ({ph})", types).fetchone()[0]

      vis_row = conn.execute(
          "SELECT COUNT(*), COUNT(DISTINCT ip_address), COALESCE(SUM(duration_sec), 0) FROM web_visitors"
      ).fetchone()
      return {
          "total_events": total_events,
          "events_24h": events_24h,
          "security_events": _cnt(self.SECURITY_EVENT_TYPES),
          "download_events": _cnt(self.DOWNLOAD_EVENT_TYPES),
          "resume_events": _cnt(self.CATEGORY_EVENT_MAP["resume"]),
          "deploy_events": _cnt(self.CATEGORY_EVENT_MAP["deploy"]),
          "tool_events": _cnt(self.CATEGORY_EVENT_MAP["tools"]),
          "auth_events": _cnt(self.CATEGORY_EVENT_MAP["auth"]),
          "total_visitor_sessions": vis_row[0] or 0,
          "unique_visitor_ips": vis_row[1] or 0,
          "total_visitor_time_sec": vis_row[2] or 0,
      }

  def get_security_events(self, limit: int = 10) -> list[dict]:
    placeholders = ",".join("?" for _ in self.SECURITY_EVENT_TYPES)
    with self._connect() as conn:
      rows = conn.execute(
          f"SELECT * FROM activity_logs WHERE event_type IN ({placeholders}) "
          "ORDER BY id DESC LIMIT ?",
          (*self.SECURITY_EVENT_TYPES, limit),
      ).fetchall()
      return [dict(r) for r in rows]

  def get_download_activity(self, limit: int = 12) -> list[dict]:
    placeholders = ",".join("?" for _ in self.DOWNLOAD_EVENT_TYPES)
    with self._connect() as conn:
      rows = conn.execute(
          f"SELECT * FROM activity_logs WHERE event_type IN ({placeholders}) "
          "ORDER BY id DESC LIMIT ?",
          (*self.DOWNLOAD_EVENT_TYPES, limit),
      ).fetchall()
      return [dict(r) for r in rows]

  # --- BROADCAST HISTORY ---
  def record_broadcast(
      self,
      admin_id: int,
      message_type: str,
      preview_text: str,
      total_recipients: int,
      successful: int,
      failed: int,
      blocked: int,
      status: str,
  ):
    with self._connect() as conn:
      conn.execute(
          """
          INSERT INTO broadcast_history
            (admin_id, message_type, preview_text, total_recipients, successful, failed, blocked, status)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              admin_id,
              message_type,
              (preview_text or "")[:120],
              total_recipients,
              successful,
              failed,
              blocked,
              status,
          ),
      )
      conn.commit()

  def get_broadcast_history(self, limit: int = 10) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT * FROM broadcast_history ORDER BY id DESC LIMIT ?", (limit,)
      ).fetchall()
      return [dict(r) for r in rows]

  # --- ADMIN NOTIFICATION RATE LIMITING ---
  def should_notify_admin(self, user_id: int, event_type: str) -> bool:
    if self.get_setting("live_notifications", "1") != "1":
      return False
    cooldown = int(self.get_setting("notify_rate_limit_sec", "10") or "10")
    now = time.monotonic()
    key = (user_id, event_type)
    last = self._last_notify_at.get(key, 0.0)
    if now - last < cooldown:
      return False
    self._last_notify_at[key] = now
    return True

  # --- METADATA REPORTS ---
  def save_metadata_report(
      self,
      user_id: int,
      username: str,
      video_title: str,
      platform: str,
      source_url: str,
      has_gps: bool,
      has_device: bool,
      missing_fields_count: int,
      report_json: str,
  ) -> int:
    with self._connect() as conn:
      cur = conn.execute(
          """
          INSERT INTO metadata_reports
            (user_id, username, video_title, platform, source_url, has_gps, has_device, missing_fields_count, report_json)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              user_id,
              username or "",
              (video_title or "")[:150],
              (platform or "Unknown")[:50],
              (source_url or "")[:300],
              1 if has_gps else 0,
              1 if has_device else 0,
              missing_fields_count,
              report_json,
          ),
      )
      conn.commit()
      return int(cur.lastrowid)

  def get_metadata_report(self, report_id: int, requester_id: int, is_admin: bool) -> dict | None:
    with self._connect() as conn:
      row = conn.execute(
          "SELECT * FROM metadata_reports WHERE id = ?", (report_id,)
      ).fetchone()
      if not row:
        return None
      if not is_admin and row["user_id"] != requester_id:
        return None
      return dict(row)

  def list_metadata_reports(self, limit: int = 50) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT * FROM metadata_reports ORDER BY id DESC LIMIT ?", (limit,)
      ).fetchall()
      return [dict(r) for r in rows]

  def get_metadata_stats(self) -> dict:
    with self._connect() as conn:
      total = conn.execute("SELECT COUNT(*) FROM metadata_reports").fetchone()[0]
      gps_count = conn.execute("SELECT COUNT(*) FROM metadata_reports WHERE has_gps = 1").fetchone()[0]
      dev_count = conn.execute("SELECT COUNT(*) FROM metadata_reports WHERE has_device = 1").fetchone()[0]
      avg_missing = conn.execute("SELECT COALESCE(AVG(missing_fields_count), 0) FROM metadata_reports").fetchone()[0]
      proc_errors = conn.execute(
          "SELECT COUNT(*) FROM activity_logs WHERE event_type IN ('DOWNLOAD_FAILED', 'BOT_ERROR')"
      ).fetchone()[0]
      platforms = conn.execute(
          "SELECT platform, COUNT(*) AS cnt FROM metadata_reports GROUP BY platform ORDER BY cnt DESC LIMIT 5"
      ).fetchall()
      recent = conn.execute(
          "SELECT id, user_id, username, video_title, platform, has_gps, has_device, created_at "
          "FROM metadata_reports ORDER BY id DESC LIMIT 6"
      ).fetchall()
      return {
          "total_reports": total,
          "gps_found": gps_count,
          "device_found": dev_count,
          "avg_missing": round(float(avg_missing), 1),
          "processing_errors": proc_errors,
          "platforms": [dict(r) for r in platforms],
          "recent": [dict(r) for r in recent],
      }

  # --- WEB SAAS USERS, JOBS, SCHEDULES & PRESETS ---
  def create_web_user(self, email: str, name: str, password_hash: str, role: str = "user") -> dict:
    with self._connect() as conn:
      cur = conn.execute(
          "INSERT INTO web_users (email, name, password_hash, role) VALUES (?, ?, ?, ?)",
          (email.lower().strip(), name.strip(), password_hash, role),
      )
      conn.commit()
      uid = int(cur.lastrowid)
      row = conn.execute("SELECT * FROM web_users WHERE id = ?", (uid,)).fetchone()
      return dict(row)

  def get_web_user_by_email(self, email: str) -> dict | None:
    with self._connect() as conn:
      row = conn.execute(
          "SELECT * FROM web_users WHERE email = ?", (email.lower().strip(),)
      ).fetchone()
      return dict(row) if row else None

  def get_web_user_by_id(self, uid: int) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM web_users WHERE id = ?", (uid,)).fetchone()
      return dict(row) if row else None

  def update_web_user_prefs(self, uid: int, updates: dict) -> dict | None:
    allowed = {"name", "theme", "language", "default_quality", "default_format"}
    fields = {k: v for k, v in updates.items() if k in allowed}
    if not fields:
      return self.get_web_user_by_id(uid)
    set_sql = ", ".join(f"{k} = ?" for k in fields)
    with self._connect() as conn:
      conn.execute(f"UPDATE web_users SET {set_sql} WHERE id = ?", (*fields.values(), uid))
      conn.commit()
    return self.get_web_user_by_id(uid)

  def list_web_users(self, limit: int = 50) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute(
          "SELECT id, email, name, role, status, daily_limit, created_at FROM web_users ORDER BY id DESC LIMIT ?",
          (limit,),
      ).fetchall()
      return [dict(r) for r in rows]

  def set_web_user_status(self, uid: int, status: str):
    with self._connect() as conn:
      conn.execute("UPDATE web_users SET status = ? WHERE id = ?", (status, uid))
      conn.commit()

  def create_download_job(self, job: dict) -> dict:
    with self._connect() as conn:
      conn.execute(
          """
          INSERT INTO download_jobs
            (id, web_user_id, url, platform, media_type, title, quality, format, folder, status, progress)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              job["id"],
              job.get("web_user_id"),
              job["url"],
              job.get("platform", "Auto"),
              job.get("media_type", "video"),
              job.get("title", "Pending..."),
              job.get("quality", "720p"),
              job.get("format", "mp4"),
              job.get("folder", "General"),
              job.get("status", "queued"),
              job.get("progress", 0.0),
          ),
      )
      conn.commit()
    return self.get_download_job(job["id"])

  def update_download_job(self, job_id: str, **fields):
    if not fields:
      return
    set_sql = ", ".join(f"{k} = ?" for k in fields)
    with self._connect() as conn:
      conn.execute(
          f"UPDATE download_jobs SET {set_sql}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
          (*fields.values(), job_id),
      )
      conn.commit()

  def get_download_job(self, job_id: str) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM download_jobs WHERE id = ?", (job_id,)).fetchone()
      return dict(row) if row else None

  def list_download_jobs(
      self,
      web_user_id: int | None = None,
      search: str | None = None,
      platform: str | None = None,
      status: str | None = None,
      favorites_only: bool = False,
      limit: int = 50,
  ) -> list[dict]:
    clauses = []
    params = []
    if web_user_id is not None:
      clauses.append("web_user_id = ?")
      params.append(web_user_id)
    if search:
      clauses.append("(LOWER(title) LIKE ? OR LOWER(url) LIKE ?)")
      params.extend([f"%{search.lower()}%", f"%{search.lower()}%"])
    if platform and platform.lower() != "all":
      clauses.append("LOWER(platform) = ?")
      params.append(platform.lower())
    if status and status.lower() != "all":
      clauses.append("LOWER(status) = ?")
      params.append(status.lower())
    if favorites_only:
      clauses.append("is_favorite = 1")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with self._connect() as conn:
      rows = conn.execute(
          f"SELECT * FROM download_jobs {where} ORDER BY created_at DESC LIMIT ?",
          (*params, limit),
      ).fetchall()
      return [dict(r) for r in rows]

  def create_schedule(self, web_user_id: int | None, url: str, quality: str, fmt: str, run_at: str) -> dict:
    with self._connect() as conn:
      cur = conn.execute(
          "INSERT INTO scheduled_downloads (web_user_id, url, quality, format, run_at) VALUES (?, ?, ?, ?, ?)",
          (web_user_id, url, quality, fmt, run_at),
      )
      conn.commit()
      row = conn.execute("SELECT * FROM scheduled_downloads WHERE id = ?", (int(cur.lastrowid),)).fetchone()
      return dict(row)

  def list_schedules(self, web_user_id: int | None = None) -> list[dict]:
    with self._connect() as conn:
      if web_user_id is not None:
        rows = conn.execute("SELECT * FROM scheduled_downloads WHERE web_user_id = ? ORDER BY id DESC", (web_user_id,)).fetchall()
      else:
        rows = conn.execute("SELECT * FROM scheduled_downloads ORDER BY id DESC").fetchall()
      return [dict(r) for r in rows]

  def create_preset(self, web_user_id: int | None, name: str, platform: str, quality: str, fmt: str, folder: str) -> dict:
    with self._connect() as conn:
      cur = conn.execute(
          "INSERT INTO download_presets (web_user_id, name, platform, quality, format, folder) VALUES (?, ?, ?, ?, ?, ?)",
          (web_user_id, name, platform, quality, fmt, folder),
      )
      conn.commit()
      row = conn.execute("SELECT * FROM download_presets WHERE id = ?", (int(cur.lastrowid),)).fetchone()
      return dict(row)

  def list_presets(self, web_user_id: int | None = None) -> list[dict]:
    with self._connect() as conn:
      if web_user_id is not None:
        rows = conn.execute("SELECT * FROM download_presets WHERE web_user_id = ? ORDER BY id DESC", (web_user_id,)).fetchall()
      else:
        rows = conn.execute("SELECT * FROM download_presets ORDER BY id DESC").fetchall()
      return [dict(r) for r in rows]

  def export_full_backup(self) -> dict:
    with self._connect() as conn:
      return {
          "telegram_users": [dict(r) for r in conn.execute("SELECT * FROM users").fetchall()],
          "web_users": [dict(r) for r in conn.execute("SELECT id, email, name, role, status, totp_enabled, created_at FROM web_users").fetchall()],
          "web_visitors": [dict(r) for r in conn.execute("SELECT * FROM web_visitors ORDER BY last_seen_at DESC LIMIT 200").fetchall()],
          "settings": self.get_all_settings(),
          "stats": self.get_stats(),
      }

  def set_web_user_totp(self, uid: int, secret: str, enabled: bool):
    with self._connect() as conn:
      conn.execute(
          "UPDATE web_users SET totp_secret = ?, totp_enabled = ? WHERE id = ?",
          (secret, 1 if enabled else 0, uid),
      )
      conn.commit()

  def delete_download_job(self, job_id: str) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM download_jobs WHERE id = ?", (job_id,)).fetchone()
      if not row:
        return None
      conn.execute("DELETE FROM download_jobs WHERE id = ?", (job_id,))
      conn.commit()
      return dict(row)

  def upsert_web_visitor(
      self,
      session_id: str,
      ip_address: str,
      user_agent: str,
      page: str,
      referrer: str = "",
      user_email: str = "",
      duration_sec: int = 0,
      increment_action: bool = False,
  ):
    with self._connect() as conn:
      existing = conn.execute("SELECT session_id, duration_sec, actions_count FROM web_visitors WHERE session_id = ?", (session_id,)).fetchone()
      if existing:
        new_dur = max(int(existing["duration_sec"] or 0), int(duration_sec or 0))
        new_act = int(existing["actions_count"] or 1) + (1 if increment_action else 0)
        conn.execute(
            """
            UPDATE web_visitors
            SET ip_address = COALESCE(NULLIF(?, ''), ip_address),
                page = COALESCE(NULLIF(?, ''), page),
                user_email = COALESCE(NULLIF(?, ''), user_email),
                last_seen_at = CURRENT_TIMESTAMP,
                duration_sec = ?,
                actions_count = ?
            WHERE session_id = ?
            """,
            (ip_address, page, user_email, new_dur, new_act, session_id),
        )
      else:
        conn.execute(
            """
            INSERT INTO web_visitors (session_id, ip_address, user_agent, page, referrer, user_email, duration_sec, actions_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (session_id, ip_address, user_agent[:250], page[:100], referrer[:250], user_email[:120], int(duration_sec or 0)),
        )
      conn.commit()

  def list_web_visitors(self, limit: int = 100) -> list[dict]:
    with self._connect() as conn:
      rows = conn.execute("SELECT * FROM web_visitors ORDER BY last_seen_at DESC LIMIT ?", (limit,)).fetchall()
      return [dict(r) for r in rows]

  # --- POSTS & ADS MANAGEMENT ---
  def create_post_ad(
      self,
      kind: str,
      title: str,
      body: str = "",
      media_type: str = "none",
      media_path: str = "",
      cta_label: str = "Learn More",
      cta_url: str = "",
      created_by: str = "admin",
  ) -> dict:
    with self._connect() as conn:
      cur = conn.execute(
          """
          INSERT INTO posts_ads (kind, title, body, media_type, media_path, cta_label, cta_url, created_by)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (kind, title[:120], body[:2000], media_type, media_path, cta_label[:40], cta_url[:500], created_by),
      )
      conn.commit()
      row = conn.execute("SELECT * FROM posts_ads WHERE id = ?", (int(cur.lastrowid),)).fetchone()
      return dict(row)

  def list_posts_ads(self, active_only: bool = True, limit: int = 50) -> list[dict]:
    with self._connect() as conn:
      if active_only:
        rows = conn.execute("SELECT * FROM posts_ads WHERE is_active = 1 ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
      else:
        rows = conn.execute("SELECT * FROM posts_ads ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
      return [dict(r) for r in rows]

  def get_post_ad(self, post_id: int) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM posts_ads WHERE id = ?", (post_id,)).fetchone()
      return dict(row) if row else None

  def increment_post_click(self, post_id: int):
    with self._connect() as conn:
      conn.execute("UPDATE posts_ads SET clicks = clicks + 1 WHERE id = ?", (post_id,))
      conn.commit()

  def increment_post_view(self, post_id: int):
    with self._connect() as conn:
      conn.execute("UPDATE posts_ads SET views = COALESCE(views, 0) + 1 WHERE id = ?", (post_id,))
      conn.commit()

  def toggle_post_active(self, post_id: int, is_active: int):
    with self._connect() as conn:
      conn.execute("UPDATE posts_ads SET is_active = ? WHERE id = ?", (1 if is_active else 0, post_id))
      conn.commit()

  def delete_post_ad(self, post_id: int) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM posts_ads WHERE id = ?", (post_id,)).fetchone()
      if not row:
        return None
      conn.execute("DELETE FROM posts_ads WHERE id = ?", (post_id,))
      conn.commit()
      return dict(row)

  # --- DEPLOYED SITES & BOTS REGISTRY ---
  def save_deployed_project(
      self,
      project_id: str,
      kind: str,
      name: str,
      slug: str,
      project_dir: str,
      entry_file: str = "",
      bot_token: str = "",
      status: str = "active",
      pid: int = 0,
      owner_id: str = "admin",
      bot_username: str = "",
  ) -> dict:
    with self._connect() as conn:
      conn.execute(
          """
          INSERT INTO deployed_projects (id, kind, name, slug, entry_file, bot_token, project_dir, status, pid, owner_id, bot_username)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            entry_file = excluded.entry_file,
            bot_token = CASE WHEN excluded.bot_token != '' THEN excluded.bot_token ELSE deployed_projects.bot_token END,
            project_dir = excluded.project_dir,
            status = excluded.status,
            pid = excluded.pid,
            owner_id = CASE WHEN excluded.owner_id != '' THEN excluded.owner_id ELSE deployed_projects.owner_id END,
            bot_username = CASE WHEN excluded.bot_username != '' THEN excluded.bot_username ELSE deployed_projects.bot_username END,
            updated_at = CURRENT_TIMESTAMP
          """,
          (project_id, kind, name, slug, entry_file, bot_token, project_dir, status, int(pid or 0), owner_id, bot_username),
      )
      conn.commit()
      row = conn.execute("SELECT * FROM deployed_projects WHERE id = ?", (project_id,)).fetchone()
      return dict(row)

  def list_deployed_projects(self, owner_id: str | None = None) -> list[dict]:
    with self._connect() as conn:
      if owner_id:
        rows = conn.execute(
            "SELECT * FROM deployed_projects WHERE owner_id = ? ORDER BY updated_at DESC",
            (owner_id,),
        ).fetchall()
      else:
        rows = conn.execute("SELECT * FROM deployed_projects ORDER BY updated_at DESC").fetchall()
      return [dict(r) for r in rows]

  def get_deployed_project(self, project_id: str) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM deployed_projects WHERE id = ?", (project_id,)).fetchone()
      return dict(row) if row else None

  def update_deployed_status(self, project_id: str, status: str, pid: int = 0):
    with self._connect() as conn:
      conn.execute(
          "UPDATE deployed_projects SET status = ?, pid = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
          (status, int(pid or 0), project_id),
      )
      conn.commit()

  def delete_deployed_project(self, project_id: str) -> dict | None:
    with self._connect() as conn:
      row = conn.execute("SELECT * FROM deployed_projects WHERE id = ?", (project_id,)).fetchone()
      if not row:
        return None
      conn.execute("DELETE FROM deployed_projects WHERE id = ?", (project_id,))
      conn.commit()
      return dict(row)
