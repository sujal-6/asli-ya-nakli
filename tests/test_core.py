import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import entities, links, tiering, wording


class Entities(unittest.TestCase):
    def test_extract(self):
        e = entities.extract("Pay 5000 to abc@okaxis now, visit http://sbi-kyc.xyz/login or call 9876543210")
        self.assertTrue(e["urls"]); self.assertTrue(e["upi_ids"]); self.assertTrue(e["phones"])

    def test_email_not_url(self):
        self.assertEqual(entities.extract("mail me at a@gmail.com")["urls"], [])


class Links(unittest.TestCase):
    def test_registrable(self):
        self.assertEqual(links.registrable("www.incometax.gov.in"), "incometax.gov.in")
        self.assertEqual(links.registrable("a.b.example.com"), "example.com")

    def test_allowlisted_suffix(self):
        self.assertEqual(links.check_url("https://foo.gov.in/x")["status"], "allowlisted")

    def test_lookalike(self):
        r = links.check_url("http://sbi-kyc-update.xyz/login")
        self.assertEqual(r["status"], "lookalike")

    def test_apk(self):
        self.assertTrue(links.check_url("http://example.com/challan.apk")["apk"])

    def test_unknown_not_unsafe(self):
        self.assertEqual(links.check_url("https://randomshop.in")["status"], "unknown")

    def test_ssrf_blocked(self):
        self.assertFalse(links._public_host("127.0.0.1"))
        self.assertFalse(links._public_host("169.254.169.254"))


class Tiering(unittest.TestCase):
    T = "Share your OTP now or account blocked"

    def m(self, **k):
        d = {"tactics": [], "is_notification_or_warning": False, "cannot_tell_reasons": []}
        d.update(k); return d

    def test_red(self):
        out = tiering.assign(self.T, self.m(tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "Share your OTP"}]), [])
        self.assertEqual(out["tier"], "red")

    def test_invented_quote_dropped_to_amber(self):
        out = tiering.assign(self.T, self.m(tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "send me the code"}]), [])
        self.assertEqual(out["tier"], "amber")

    def test_notification_demotes(self):
        t = "Do not share OTP with anyone"
        out = tiering.assign(t, self.m(is_notification_or_warning=True, tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "share OTP"}]), [])
        self.assertEqual(out["tier"], "amber")

    def test_blue_and_grey(self):
        self.assertEqual(tiering.assign("hello beta", self.m(), [])["tier"], "blue")
        self.assertEqual(tiering.assign("hello", self.m(cannot_tell_reasons=["blurry"]), [])["tier"], "grey")
        self.assertEqual(tiering.assign("hello", None, [])["tier"], "grey")

    def test_apk_red(self):
        l = [links.check_url("http://x.com/a.apk")]
        self.assertEqual(tiering.assign("download", self.m(), l)["tier"], "red")

    def test_hard_link_on_allowlisted_not_red(self):
        l = [links.check_url("https://www.sbi.co.in/login")]
        out = tiering.assign("login here https://www.sbi.co.in/login", self.m(tactics=[{"type": "link_asks_login_or_payment", "quote": "login here"}]), l)
        self.assertNotEqual(out["tier"], "red")


class Wording(unittest.TestCase):
    def test_banned(self):
        self.assertFalse(wording.reason_ok("This is a fake message"))
        self.assertFalse(wording.reason_ok("यह संदेश असली है"))
        self.assertFalse(wording.reason_ok("Call 9876543210"))
        self.assertTrue(wording.reason_ok("It asks for your OTP and rushes you."))

if __name__ == "__main__":
    unittest.main()
