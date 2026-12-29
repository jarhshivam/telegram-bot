import io
import os
import re
import shutil
import subprocess
import sys
import zipfile

RUNNING_BOTS: dict[str, subprocess.Popen] = {}

STARTER_BOT_TEMPLATE = '''import os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
BOT_NAME = os.environ.get("HOSTED_BOT_NAME", "Shivam Hosted Bot")

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Welcome to {BOT_NAME}!\\nHosted & Powered by Reel Downloader & PDF Merger By Shivam.\\nSend /help or any message."
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"{BOT_NAME} is running live! Use /start to begin or visit https://reels-bot-production-7f787b35.up.railway.app/"
    )

async def echo_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text or ""
    await update.message.reply_text(f"[{BOT_NAME}] Received: {txt}")

def main():
    if not TOKEN:
        raise RuntimeError("Missing BOT_TOKEN environment variable.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo_msg))
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
'''


def safe_slug(name: str, fallback: str = "project") -> str:
  cleaned = re.sub(r"[^a-z0-9-]+", "-", (name or "").strip().lower()).strip("-")
  return cleaned[:48] or fallback


def mask_token(tok: str) -> str:
  if not tok or len(tok) < 10:
    return "***"
  return f"{tok[:6]}...{tok[-4:]}"


def verify_telegram_bot_token(bot_token: str) -> dict:
  """Best-effort Telegram getMe lookup so hosted bots get their live @username & t.me link."""
  tok = (bot_token or "").strip()
  if not tok or ":" not in tok:
    return {"verified": False, "username": "", "first_name": ""}
  try:
    import requests
    r = requests.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=5)
    data = r.json() if r.ok else {}
    if data.get("ok") and data.get("result"):
      res = data["result"]
      return {
          "verified": True,
          "username": res.get("username") or "",
          "first_name": res.get("first_name") or "",
      }
  except Exception:
    pass
  return {"verified": False, "username": "", "first_name": ""}


def _flatten_single_subdir(target_dir: str, marker_files: tuple[str, ...]) -> None:
  """Flattens up to 2 single-folder wrappers inside extracted archives."""
  for _ in range(2):
    if any(os.path.exists(os.path.join(target_dir, m)) for m in marker_files):
      break
    entries = [e for e in os.listdir(target_dir) if not e.startswith(".")]
    subdirs = [e for e in entries if os.path.isdir(os.path.join(target_dir, e))]
    if len(subdirs) >= 1:
      picked = None
      for sd in subdirs:
        sub_p = os.path.join(target_dir, sd)
        if any(os.path.exists(os.path.join(sub_p, m)) for m in marker_files):
          picked = sub_p
          break
      if not picked and len(entries) == 1 and os.path.isdir(os.path.join(target_dir, entries[0])):
        picked = os.path.join(target_dir, entries[0])
      if picked:
        for item in os.listdir(picked):
          dst = os.path.join(target_dir, item)
          if not os.path.exists(dst):
            shutil.move(os.path.join(picked, item), dst)
        shutil.rmtree(picked, ignore_errors=True)
      else:
        break
    else:
      break


def safe_extract_zip(zip_bytes: bytes, dest_dir: str) -> list[str]:
  """Extracts a ZIP safely, blocking Zip-Slip path traversal."""
  os.makedirs(dest_dir, exist_ok=True)
  base_abs = os.path.abspath(dest_dir)
  extracted: list[str] = []
  with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
    for member in zf.infolist():
      name = member.filename.replace("\\", "/")
      if name.endswith("/") or "__macosx" in name.lower() or "node_modules/" in name.lower():
        continue
      target = os.path.abspath(os.path.join(base_abs, name))
      if not target.startswith(base_abs + os.sep) and target != base_abs:
        raise ValueError(f"Unsafe path in ZIP archive: {name}")
      os.makedirs(os.path.dirname(target), exist_ok=True)
      with zf.open(member) as src, open(target, "wb") as dst:
        shutil.copyfileobj(src, dst)
      extracted.append(target)
  return extracted


def deploy_static_site(sites_root: str, site_name: str, filename: str | None = None, content_bytes: bytes | None = None, html_code: str = "") -> dict:
  """Deploys an HTML file, HTML string, or static website ZIP into sites_root/<slug>/."""
  derived_name = (site_name or "").strip() or os.path.splitext(os.path.basename(filename or "site"))[0]
  slug = safe_slug(derived_name, "site")
  site_dir = os.path.join(sites_root, slug)
  if os.path.exists(site_dir):
    shutil.rmtree(site_dir, ignore_errors=True)
  os.makedirs(site_dir, exist_ok=True)

  fname = (filename or "").lower()
  files_count = 0
  if content_bytes and fname.endswith(".zip"):
    extracted = safe_extract_zip(content_bytes, site_dir)
    files_count = len(extracted)
    _flatten_single_subdir(site_dir, ("index.html", "index.htm"))
    if not os.path.exists(os.path.join(site_dir, "index.html")):
      if os.path.exists(os.path.join(site_dir, "index.htm")):
        shutil.copy2(os.path.join(site_dir, "index.htm"), os.path.join(site_dir, "index.html"))
      else:
        html_files = sorted(f for f in os.listdir(site_dir) if f.lower().endswith((".html", ".htm")))
        if len(html_files) == 1:
          shutil.copy2(os.path.join(site_dir, html_files[0]), os.path.join(site_dir, "index.html"))
  elif content_bytes and (fname.endswith(".html") or fname.endswith(".htm")):
    with open(os.path.join(site_dir, "index.html"), "wb") as f:
      f.write(content_bytes)
    files_count = 1
  elif html_code.strip():
    with open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8") as f:
      f.write(html_code)
    files_count = 1
  elif content_bytes and fname:
    safe_fn = os.path.basename(filename)
    with open(os.path.join(site_dir, safe_fn), "wb") as f:
      f.write(content_bytes)
    with open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8") as f:
      f.write(f"<!doctype html><html><body><h2>{site_name}</h2><a href='./{safe_fn}'>Open {safe_fn}</a></body></html>")
    files_count = 2
  else:
    raise ValueError("Upload a website .zip, index.html, or paste HTML code.")

  if not os.path.exists(os.path.join(site_dir, "index.html")):
    raise ValueError("Static site package must include an index.html file.")

  return {"slug": slug, "site_dir": site_dir, "files_count": files_count, "url_path": f"/sites/{slug}/"}


def prepare_python_bot(
    bots_root: str,
    project_id: str,
    bot_name: str,
    bot_token: str,
    filename: str | None = None,
    content_bytes: bytes | None = None,
    code_text: str = "",
) -> dict:
  """Prepares a Python Telegram bot directory from a .zip, .py, code snippet, or instant starter template."""
  if not bot_token or ":" not in bot_token.strip():
    raise ValueError("Valid Telegram BOT_TOKEN is required (e.g. 123456:ABC...).")

  slug = safe_slug(bot_name, project_id)
  bot_dir = os.path.join(bots_root, project_id)
  os.makedirs(bot_dir, exist_ok=True)
  fname = (filename or "").lower()
  entry_file = ""

  if content_bytes and fname.endswith(".zip"):
    safe_extract_zip(content_bytes, bot_dir)
    _flatten_single_subdir(bot_dir, ("bot.py", "main.py", "app.py", "run.py"))
    for cand in ["bot.py", "main.py", "app.py", "run.py"]:
      if os.path.exists(os.path.join(bot_dir, cand)):
        entry_file = cand
        break
    if not entry_file:
      py_files = [f for f in os.listdir(bot_dir) if f.endswith(".py")]
      if py_files:
        entry_file = py_files[0]
    req_path = os.path.join(bot_dir, "requirements.txt")
    if os.path.exists(req_path):
      subprocess.run([sys.executable, "-m", "pip", "install", "--no-input", "-q", "-r", req_path], capture_output=True, timeout=90)
  elif content_bytes and fname.endswith(".py"):
    entry_file = "bot.py"
    with open(os.path.join(bot_dir, entry_file), "wb") as f:
      f.write(content_bytes)
  elif code_text.strip():
    entry_file = "bot.py"
    with open(os.path.join(bot_dir, entry_file), "w", encoding="utf-8") as f:
      f.write(code_text)
  else:
    # Instant Token-Only Deploy!
    entry_file = "bot.py"
    with open(os.path.join(bot_dir, entry_file), "w", encoding="utf-8") as f:
      f.write(STARTER_BOT_TEMPLATE)

  if not entry_file or not os.path.exists(os.path.join(bot_dir, entry_file)):
    raise ValueError("Could not find a Python entrypoint (bot.py / main.py) in uploaded files.")

  return {"slug": slug, "bot_dir": bot_dir, "entry_file": entry_file}


def start_bot_process(project_id: str, bot_dir: str, entry_file: str, bot_token: str, bot_name: str = "Hosted Bot") -> int:
  stop_bot_process(project_id)
  log_path = os.path.join(bot_dir, "bot.log")
  env = os.environ.copy()
  env["BOT_TOKEN"] = bot_token.strip()
  env["TELEGRAM_BOT_TOKEN"] = bot_token.strip()
  env["HOSTED_BOT_NAME"] = bot_name
  env["PYTHONUNBUFFERED"] = "1"
  log_f = open(log_path, "ab")
  proc = subprocess.Popen(
      [sys.executable, os.path.join(bot_dir, entry_file)],
      cwd=bot_dir,
      env=env,
      stdout=log_f,
      stderr=subprocess.STDOUT,
  )
  RUNNING_BOTS[project_id] = proc
  return proc.pid


def stop_bot_process(project_id: str) -> bool:
  proc = RUNNING_BOTS.pop(project_id, None)
  if proc and proc.poll() is None:
    proc.terminate()
    try:
      proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
      proc.kill()
    return True
  return False


def get_bot_live_status(project_id: str) -> str:
  proc = RUNNING_BOTS.get(project_id)
  if not proc:
    return "stopped"
  rc = proc.poll()
  return "running" if rc is None else f"exited ({rc})"


def read_bot_logs(bot_dir: str, tail_lines: int = 40) -> str:
  log_path = os.path.join(bot_dir, "bot.log")
  if not os.path.exists(log_path):
    return "No logs recorded yet."
  try:
    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
      lines = f.readlines()
    return "".join(lines[-tail_lines:]) or "(empty log)"
  except Exception as e:
    return f"Could not read logs: {e}"
