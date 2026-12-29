"""Defensive Cybersecurity & SOC Triage Toolkit for ReelTube Bot.

All tools perform strictly passive, authorized, or local cryptographic checks:
- URL Safety, SSRF, Security Headers & TLS Check
- Password Strength & Entropy Analyzer (never stored/logged)
- Cryptographic Hash Generator (MD5, SHA-1, SHA-256, SHA-512)
- Email Domain, Disposable Check, MX/SPF/DMARC Inspection
- Passive Domain/IP DNS & SSL Certificate Recon
"""

import hashlib
import ipaddress
import math
import re
import socket
import ssl
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse

from security_utils import DISPOSABLE_EMAIL_DOMAINS, validate_public_url, validate_real_email

COMMON_WEAK_PASSWORDS = {
    "123456", "12345678", "123456789", "password", "qwerty", "admin",
    "letmein", "welcome", "111111", "abc123", "iloveyou", "pass@123",
    "admin@123", "shivam", "shivam@123",
}


def _safe_domain(host: str) -> str:
  cleaned = (host or "").strip().lower()
  if cleaned.startswith("[") and cleaned.endswith("]"):
    cleaned = cleaned[1:-1]
  return cleaned


def _run_nslookup_txt(qname: str, qtype: str) -> list[str]:
  """Runs nslookup safely for MX/TXT records on a validated domain name."""
  if not re.match(r"^[a-z0-9._-]{1,253}$", qname):
    return []
  try:
    proc = subprocess.run(
        ["nslookup", f"-type={qtype}", qname],
        capture_output=True,
        text=True,
        timeout=5,
    )
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    return lines
  except Exception:
    return []


def get_tls_cert_info(host: str, port: int = 443) -> dict:
  """Fetches public TLS certificate metadata for an HTTPS host."""
  info = {"available": False}
  if not host:
    return info
  try:
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=5) as sock:
      with ctx.wrap_socket(sock, server_hostname=host) as ssock:
        cert = ssock.getpeercert()
        if not cert:
          return info
        not_after = cert.get("notAfter", "")
        not_before = cert.get("notBefore", "")
        days_left = None
        if not_after:
          exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
          days_left = (exp_dt - datetime.now(timezone.utc)).days
        subject = dict(x[0] for x in cert.get("subject", ()))
        issuer = dict(x[0] for x in cert.get("issuer", ()))
        sans = [v for k, v in cert.get("subjectAltName", ()) if k == "DNS"]
        info = {
            "available": True,
            "common_name": subject.get("commonName", "N/A"),
            "issuer": issuer.get("organizationName") or issuer.get("commonName", "N/A"),
            "valid_from": not_before,
            "valid_until": not_after,
            "days_remaining": days_left,
            "san_count": len(sans),
            "protocol": ssock.version() or "TLS",
        }
  except Exception as exc:
    info["error"] = str(exc)[:120]
  return info


def scan_url_security(url: str) -> dict:
  """Performs SSRF validation, phishing heuristics, DNS, TLS, and HTTP security header checks."""
  raw = (url or "").strip()
  if not raw.startswith(("http://", "https://")):
    raw = f"https://{raw}"

  ok, err = validate_public_url(raw)
  if not ok:
    return {
        "safe_to_fetch": False,
        "verdict": "BLOCKED",
        "reason": err,
        "url": raw,
    }

  parsed = urlparse(raw)
  host = _safe_domain(parsed.hostname or "")
  warnings = []

  if "xn--" in host:
    warnings.append("Punycode/IDN domain detected (possible homograph lookalike)")
  if "@" in raw:
    warnings.append("URL contains '@' userinfo trick")
  if host.count(".") >= 4:
    warnings.append("Excessive subdomain depth")
  try:
    ipaddress.ip_address(host)
    warnings.append("Direct IP address URL instead of domain name")
  except ValueError:
    pass

  resolved_ips = []
  try:
    for item in socket.getaddrinfo(host, None):
      ip_str = item[4][0]
      if ip_str not in resolved_ips:
        resolved_ips.append(ip_str)
  except OSError:
    pass

  tls_info = get_tls_cert_info(host) if parsed.scheme == "https" else {"available": False}
  if parsed.scheme == "http":
    warnings.append("Unencrypted HTTP (no TLS/HTTPS)")

  headers_found = {}
  missing_headers = []
  http_status = None
  fetch_error = None
  target_headers = [
      "Strict-Transport-Security",
      "Content-Security-Policy",
      "X-Frame-Options",
      "X-Content-Type-Options",
      "Referrer-Policy",
  ]
  try:
    req = urllib.request.Request(
        raw,
        method="HEAD",
        headers={"User-Agent": "ReelTube-CyberScanner/1.0"},
    )
    with urllib.request.urlopen(req, timeout=7) as resp:
      http_status = resp.status
      resp_headers = {k.lower(): v for k, v in resp.headers.items()}
      for h in target_headers:
        if h.lower() in resp_headers:
          headers_found[h] = resp_headers[h.lower()][:80]
        else:
          missing_headers.append(h)
  except urllib.error.HTTPError as he:
    http_status = he.code
  except Exception as exc:
    fetch_error = str(exc)[:100]

  verdict = "LOW RISK"
  if warnings and len(warnings) >= 2:
    verdict = "HIGH CAUTION"
  elif warnings or (parsed.scheme == "http"):
    verdict = "MODERATE CAUTION"

  return {
      "safe_to_fetch": True,
      "verdict": verdict,
      "url": raw,
      "host": host,
      "scheme": parsed.scheme.upper(),
      "resolved_ips": resolved_ips[:5],
      "http_status": http_status,
      "fetch_error": fetch_error,
      "tls": tls_info,
      "headers_found": headers_found,
      "missing_headers": missing_headers,
      "warnings": warnings,
  }


def analyze_password_strength(password: str) -> dict:
  """Evaluates password entropy, character classes, and common weaknesses without storing it."""
  pw = password or ""
  length = len(pw)
  has_lower = any(c.islower() for c in pw)
  has_upper = any(c.isupper() for c in pw)
  has_digit = any(c.isdigit() for c in pw)
  has_symbol = any(not c.isalnum() for c in pw)

  pool = 0
  if has_lower:
    pool += 26
  if has_upper:
    pool += 26
  if has_digit:
    pool += 10
  if has_symbol:
    pool += 33

  entropy_bits = round(length * math.log2(pool), 1) if (length > 0 and pool > 0) else 0.0
  issues = []

  if pw.lower() in COMMON_WEAK_PASSWORDS:
    issues.append("Matches a commonly breached password")
    entropy_bits = min(entropy_bits, 12.0)
  if length < 8:
    issues.append("Too short (minimum 12+ characters recommended)")
  elif length < 12:
    issues.append("Moderate length (12-16+ characters is much stronger)")
  if not has_upper:
    issues.append("Missing uppercase letters (A-Z)")
  if not has_lower:
    issues.append("Missing lowercase letters (a-z)")
  if not has_digit:
    issues.append("Missing numbers (0-9)")
  if not has_symbol:
    issues.append("Missing special symbols (!@#$...)")
  if re.search(r"(.)\1\1", pw):
    issues.append("Contains repeated characters (e.g. 'aaa', '111')")
  if re.search(r"(012|123|234|345|456|567|678|789|abc|qwe|asd)", pw.lower()):
    issues.append("Contains predictable keyboard/numeric sequence")

  if entropy_bits < 36 or pw.lower() in COMMON_WEAK_PASSWORDS:
    rating = "WEAK 🔴"
    crack_time = "Seconds to Minutes"
  elif entropy_bits < 60:
    rating = "MODERATE 🟡"
    crack_time = "Hours to Days"
  elif entropy_bits < 80:
    rating = "STRONG 🟢"
    crack_time = "Years to Centuries"
  else:
    rating = "VERY STRONG 🛡️"
    crack_time = "Millennia+ (Offline-resistant)"

  return {
      "length": length,
      "entropy_bits": entropy_bits,
      "rating": rating,
      "crack_time": crack_time,
      "classes": {
          "lower": has_lower,
          "upper": has_upper,
          "digit": has_digit,
          "symbol": has_symbol,
      },
      "issues": issues,
  }


def compute_hashes_bytes(data: bytes) -> dict:
  """Computes standard cryptographic digests for bytes."""
  return {
      "size_bytes": len(data),
      "md5": hashlib.md5(data).hexdigest(),
      "sha1": hashlib.sha1(data).hexdigest(),
      "sha256": hashlib.sha256(data).hexdigest(),
      "sha512": hashlib.sha512(data).hexdigest(),
  }


def compute_hashes_text(text: str) -> dict:
  return compute_hashes_bytes((text or "").encode("utf-8"))


def inspect_email_security(email: str) -> dict:
  """Checks email syntax, disposable providers, DNS, MX, SPF, and DMARC records."""
  em = (email or "").strip().lower()
  syntax_ok, err = validate_real_email(em)
  domain = em.split("@", 1)[1] if "@" in em else ""
  is_disposable = domain in DISPOSABLE_EMAIL_DOMAINS

  mx_lines = _run_nslookup_txt(domain, "mx") if domain else []
  has_mx = any("mail exchanger" in ln.lower() or "mx" in ln.lower() for ln in mx_lines)

  txt_lines = _run_nslookup_txt(domain, "txt") if domain else []
  has_spf = any("v=spf1" in ln.lower() for ln in txt_lines)

  dmarc_lines = _run_nslookup_txt(f"_dmarc.{domain}", "txt") if domain else []
  has_dmarc = any("v=dmarc1" in ln.lower() for ln in dmarc_lines)

  risk = "LOW RISK 🟢"
  if not syntax_ok or is_disposable:
    risk = "HIGH RISK / DISPOSABLE 🔴"
  elif not has_mx or (not has_spf and not has_dmarc):
    risk = "MEDIUM RISK (Missing SPF/DMARC) 🟡"

  return {
      "email": em,
      "domain": domain,
      "syntax_valid": syntax_ok,
      "syntax_error": err,
      "is_disposable": is_disposable,
      "has_mx": has_mx,
      "has_spf": has_spf,
      "has_dmarc": has_dmarc,
      "risk": risk,
  }


def passive_domain_recon(target: str) -> dict:
  """Performs passive public DNS and TLS certificate lookup on a domain or IP."""
  cleaned = (target or "").strip()
  if cleaned.startswith(("http://", "https://")):
    cleaned = urlparse(cleaned).hostname or ""
  cleaned = _safe_domain(cleaned.split("/")[0].split(":")[0])

  if not cleaned:
    return {"ok": False, "error": "Please provide a valid domain or public IP."}

  ok, err = validate_public_url(f"https://{cleaned}")
  if not ok:
    return {"ok": False, "error": err, "target": cleaned}

  ips = []
  try:
    for item in socket.getaddrinfo(cleaned, None):
      ip_str = item[4][0]
      if ip_str not in ips:
        ips.append(ip_str)
  except OSError as exc:
    return {"ok": False, "error": f"DNS resolution failed: {exc}", "target": cleaned}

  reverse_dns = "N/A"
  if ips:
    try:
      reverse_dns = socket.gethostbyaddr(ips[0])[0]
    except OSError:
      reverse_dns = "No PTR record"

  tls_info = get_tls_cert_info(cleaned)
  return {
      "ok": True,
      "target": cleaned,
      "ips": ips[:6],
      "reverse_dns": reverse_dns,
      "tls": tls_info,
  }
