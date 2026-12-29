import os
import urllib.request
import urllib.parse
import json

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
print("You must first deploy the ZIP to Netlify, then it will give you a URL.")
NETLIFY_URL = input("Enter your Netlify URL (e.g. https://my-site.netlify.app): ").strip()
if NETLIFY_URL.endswith('/'):
    NETLIFY_URL = NETLIFY_URL[:-1]

webhook_url = f"{NETLIFY_URL}/.netlify/functions/bot"
print(f"Setting webhook to: {webhook_url}")

url = f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook"
data = json.dumps({"url": webhook_url}).encode('utf-8')
req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})

with urllib.request.urlopen(req) as response:
    print("Response from Telegram:")
    print(response.read().decode('utf-8'))
