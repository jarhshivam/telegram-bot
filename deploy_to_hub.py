"""One-command CLI tool to deploy any static website (.zip/.html) or Telegram bot (.py/.zip/token) from Antigravity to your live Deploy Hub."""
import argparse
import os
import requests

DEFAULT_HUB = os.environ.get("HUB_API_BASE", "https://reels-bot-production-7f787b35.up.railway.app")
DEFAULT_ADMIN_USER = os.environ.get("ADMIN_USERNAME", "developershivvam")
DEFAULT_ADMIN_PASS = os.environ.get("ADMIN_WEB_PASSWORD", "shivam@2007")


def login_admin(base: str, user: str, pwd: str) -> str:
  r = requests.post(f"{base}/api/auth/admin/login", json={"username": user, "password": pwd}, timeout=20)
  r.raise_for_status()
  return r.json()["token"]


def main():
  p = argparse.ArgumentParser(description="Deploy site or bot to Reel Downloader & PDF Merger Deploy Hub")
  sub = p.add_subparsers(dest="cmd", required=True)

  s = sub.add_parser("site", help="Deploy a static website (.zip or .html)")
  s.add_argument("--name", required=True)
  s.add_argument("--file", required=True)

  b = sub.add_parser("bot", help="Deploy a Python Telegram bot (token only, .py, or .zip)")
  b.add_argument("--name", required=True)
  b.add_argument("--token", required=True)
  b.add_argument("--file", default="")

  args = p.parse_args()
  token = login_admin(DEFAULT_HUB, DEFAULT_ADMIN_USER, DEFAULT_ADMIN_PASS)
  headers = {"Authorization": f"Bearer {token}"}

  if args.cmd == "site":
    with open(args.file, "rb") as f:
      r = requests.post(
          f"{DEFAULT_HUB}/api/admin/deploy/site",
          headers=headers,
          data={"name": args.name},
          files={"file": (os.path.basename(args.file), f)},
          timeout=60,
      )
    r.raise_for_status()
    data = r.json()
    print(f"DEPLOYED SITE LIVE: {DEFAULT_HUB}{data['url_path']}")
  elif args.cmd == "bot":
    files = {}
    if args.file:
      f = open(args.file, "rb")
      files["file"] = (os.path.basename(args.file), f)
    try:
      r = requests.post(
          f"{DEFAULT_HUB}/api/admin/deploy/bot",
          headers=headers,
          data={"name": args.name, "bot_token": args.token, "auto_start": "true"},
          files=files or None,
          timeout=60,
      )
      r.raise_for_status()
      print("DEPLOYED BOT LIVE:", r.json()["project"])
    finally:
      if files:
        files["file"][1].close()


if __name__ == "__main__":
  main()
