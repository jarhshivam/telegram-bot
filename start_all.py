import os
import threading
import uvicorn
import bot as telegram_bot


def run_telegram_bot():
  telegram_bot.main(use_signals=False)


if __name__ == "__main__":
  t = threading.Thread(target=run_telegram_bot, daemon=True)
  t.start()
  port = int(os.environ.get("PORT", "8000"))
  uvicorn.run("api_server:app", host="0.0.0.0", port=port, log_level="info")
