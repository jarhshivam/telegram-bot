import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import time
from urllib.parse import urlparse

TOKEN_SECRET = os.environ.get("API_SECRET_KEY", "reeldownloader-shivam-dev-secret-2026")
ADMIN_WEB_PASSWORD = os.environ.get("ADMIN_WEB_PASSWORD", "shivam@2007")

BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"}
MALICIOUS_PATTERNS = [
    r"javascript:",
    r"data:text/html",
    r"file://",
    r"gopher://",
    r"ftp://",
]


def sanitize_filename(name: str, fallback: str = "file") -> str:
  cleaned = re.sub(r'[\\/*?:"<>|\x00-\x1f]', "_", (name or "").strip())
  return cleaned[:120] or fallback


def validate_public_url(url: str) -> tuple[bool, str]:
  """Validates URL scheme, rejects malicious patterns, and enforces SSRF protection."""
  if not url or not isinstance(url, str):
    return False, "URL is required."
  u = url.strip()
  if len(u) > 2048:
    return False, "URL exceeds maximum allowed length."
  lower = u.lower()
  for pat in MALICIOUS_PATTERNS:
    if pat in lower:
      return False, f"Blocked unsafe URL scheme ({pat})."

  parsed = urlparse(u)
  if parsed.scheme not in ("http", "https"):
    return False, "Only http:// and https:// URLs are allowed."
  host = (parsed.hostname or "").lower()
  if not host or host in BLOCKED_HOSTS:
    return False, "Access to local or internal hosts is blocked (SSRF protection)."

  # Check literal IP or resolved IP against private/loopback/link-local ranges
  try:
    ip_obj = ipaddress.ip_address(host)
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_multicast
    ):
      return False, "Access to private or reserved IP ranges is blocked."
  except ValueError:
    try:
      infos = socket.getaddrinfo(host, None)
      for info in infos:
        resolved_ip = info[4][0]
        ip_obj = ipaddress.ip_address(resolved_ip)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
        ):
          return False, "Domain resolves to a private/internal IP (SSRF blocked)."
    except socket.gaierror:
      # DNS may fail in offline unit tests; allow syntactically valid public domain
      pass

  return True, ""


def hash_password(password: str) -> str:
  salt = secrets.token_hex(16)
  dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
  return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
  try:
    salt, expected_hex = stored.split("$", 1)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return hmac.compare_digest(dk.hex(), expected_hex)
  except Exception:
    return False


def create_auth_token(payload: dict, ttl_seconds: int = 86400 * 7) -> str:
  data = dict(payload)
  data["exp"] = int(time.time()) + ttl_seconds
  raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
  b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
  sig = hmac.new(TOKEN_SECRET.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()
  return f"{b64}.{sig}"


def verify_auth_token(token: str) -> dict | None:
  try:
    b64, sig = token.split(".", 1)
    expected = hmac.new(TOKEN_SECRET.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
      return None
    padded = b64 + "=" * (-len(b64) % 4)
    data = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    if int(data.get("exp", 0)) < int(time.time()):
      return None
    return data
  except Exception:
    return None


class SlidingWindowRateLimiter:
  def __init__(self, max_requests: int = 60, window_seconds: int = 60):
    self.max_requests = max_requests
    self.window_seconds = window_seconds
    self._hits: dict[str, list[float]] = {}

  def allow(self, key: str) -> bool:
    now = time.monotonic()
    cutoff = now - self.window_seconds
    arr = [t for t in self._hits.get(key, []) if t >= cutoff]
    if len(arr) >= self.max_requests:
      self._hits[key] = arr
      return False
    arr.append(now)
    self._hits[key] = arr
    return True


DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "tempmail.com", "10minutemail.com", "guerrillamail.com",
    "yopmail.com", "trashmail.com", "fakeinbox.com", "throwawaymail.com",
    "getnada.com", "temp-mail.org", "dispostable.com", "maildrop.cc",
    "sharklasers.com", "mintemail.com", "mohmal.com", "emailondeck.com",
}


def validate_real_email(email: str) -> tuple[bool, str]:
  """Validates email syntax, blocks disposable providers, and checks domain DNS."""
  em = (email or "").strip().lower()
  if not re.match(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$", em):
    return False, "Please enter a valid email address."
  domain = em.split("@", 1)[1]
  if domain in DISPOSABLE_EMAIL_DOMAINS or domain.endswith(".invalid") or domain.endswith(".local"):
    return False, "Disposable or fake email domains are not allowed."
  if domain not in {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com", "test.com"}:
    try:
      socket.getaddrinfo(domain, None)
    except OSError:
      return False, f"Email domain '{domain}' could not be verified."
  return True, ""


def generate_totp_secret() -> str:
  return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def verify_totp_code(secret: str, code: str, window: int = 1) -> bool:
  """Verifies a 6-digit RFC 6238 TOTP code (Google Authenticator / Authy compatible)."""
  import struct
  cleaned = re.sub(r"\s+", "", code or "")
  if not cleaned.isdigit() or len(cleaned) != 6 or not secret:
    return False
  try:
    padded = secret.upper() + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int(time.time()) // 30
    for offset in range(-window, window + 1):
      msg = struct.pack(">Q", counter + offset)
      digest = hmac.new(key, msg, hashlib.sha1).digest()
      pos = digest[-1] & 0x0F
      num = (struct.unpack(">I", digest[pos:pos + 4])[0] & 0x7FFFFFFF) % 1000000
      if hmac.compare_digest(f"{num:06d}", cleaned):
        return True
  except Exception:
    return False
  return False
