import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import pipeline, handler
import json


class Fake:
    def __init__(self, outs): self.outs = list(outs); self.calls = 0
    def analyse(self, text, links, model_id=None):
        self.calls += 1
        o = self.outs.pop(0)
        if isinstance(o, Exception): raise o
        return o, {"inputTokens": 10, "outputTokens": 5}


def out(**k):
    d = {"tactics": [], "is_notification_or_warning": False, "scam_family": "unknown",
         "cannot_tell_reasons": [], "reason_en": "It asks for your code.", "reason_hi": "यह आपसे कोड माँगता है।"}
    d.update(k); return d


class Pipe(unittest.TestCase):
    def test_empty_grey(self):
        self.assertEqual(pipeline.analyze("  ", "en", Fake([]))["tier"], "grey")

    def test_red_with_hindi(self):
        t = "Share your OTP immediately"
        r = pipeline.analyze(t, "hi", Fake([out(tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "Share your OTP"}], scam_family="bank_kyc")]))
        self.assertEqual(r["tier"], "red"); self.assertIn("कोड", r["action"] + r["reason"])

    def test_escalates_then_degrades(self):
        f = Fake([None, None])
        r = pipeline.analyze("hello there", "en", f)
        self.assertEqual(f.calls, 2); self.assertEqual(r["tier"], "grey"); self.assertTrue(r["model_unavailable"])

    def test_model_down_still_flags_apk(self):
        r = pipeline.analyze("open http://x.com/a.apk", "en", Fake([RuntimeError(), RuntimeError()]))
        self.assertEqual(r["tier"], "red")

    def test_banned_reason_replaced(self):
        r = pipeline.analyze("hello there", "en", Fake([out(reason_en="This is a fake message")]))
        self.assertNotIn("fake", r["reason"].lower())

    def test_blue_never_says_safe(self):
        r = pipeline.analyze("Beta, dinner at 8", "en", Fake([out(reason_en="Looks like a family note.")]))
        self.assertEqual(r["tier"], "blue"); self.assertNotIn("safe", (r["reason"] + r["action"]).lower().replace("not a guarantee", ""))

    def test_handler(self):
        self.assertEqual(handler.lambda_handler({"requestContext": {"http": {"method": "GET", "path": "/health"}}})["statusCode"], 200)
        self.assertEqual(handler.lambda_handler({"requestContext": {"http": {"method": "POST", "path": "/check"}}, "body": "x"})["statusCode"], 400)

if __name__ == "__main__":
    unittest.main()
