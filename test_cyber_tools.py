import unittest

from cyber_tools import (
    analyze_password_strength,
    compute_hashes_bytes,
    compute_hashes_text,
    inspect_email_security,
    passive_domain_recon,
    scan_url_security,
)


class CyberToolsTests(unittest.TestCase):
  def test_ssrf_blocks_localhost_and_metadata(self):
    res1 = scan_url_security("http://127.0.0.1:8000/admin")
    self.assertFalse(res1["safe_to_fetch"])
    self.assertEqual(res1["verdict"], "BLOCKED")

    res2 = scan_url_security("http://169.254.169.254/latest/meta-data/")
    self.assertFalse(res2["safe_to_fetch"])
    self.assertEqual(res2["verdict"], "BLOCKED")

  def test_password_strength_levels(self):
    weak = analyze_password_strength("123456")
    self.assertIn("WEAK", weak["rating"])

    strong = analyze_password_strength("S#ivam!Cyber2026$Sec")
    self.assertTrue(strong["entropy_bits"] >= 80)
    self.assertIn("VERY STRONG", strong["rating"])

  def test_hash_generators(self):
    h_txt = compute_hashes_text("reeltube")
    self.assertEqual(len(h_txt["md5"]), 32)
    self.assertEqual(len(h_txt["sha1"]), 40)
    self.assertEqual(len(h_txt["sha256"]), 64)
    self.assertEqual(len(h_txt["sha512"]), 128)

    h_bytes = compute_hashes_bytes(b"hello")
    self.assertEqual(
        h_bytes["sha256"],
        "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
    )

  def test_email_disposable_detection(self):
    bad = inspect_email_security("attacker@mailinator.com")
    self.assertTrue(bad["is_disposable"])
    self.assertFalse(bad["syntax_valid"])
    self.assertIn("HIGH RISK", bad["risk"])

  def test_passive_recon_blocks_private_ip(self):
    blocked = passive_domain_recon("192.168.1.1")
    self.assertFalse(blocked["ok"])


if __name__ == "__main__":
  unittest.main()
