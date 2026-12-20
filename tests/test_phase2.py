import os, sys, unittest, base64, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import pipeline, complaint, handler, family, config

def out(**k):
    d = {"tactics": [], "is_notification_or_warning": False, "scam_family": "unknown", "cannot_tell_reasons": [],
         "reason_en": "It asks for your code.", "reason_hi": "यह आपसे कोड माँगता है।", "message_text": ""}
    d.update(k); return d

class Img:
    def __init__(self, o): self.o = o
    def analyse_image(self, image, mt, model_id=None): return self.o, {}

class Phase2(unittest.TestCase):
    def test_screenshot_red(self):
        o = out(message_text="Share your OTP now", tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "Share your OTP"}])
        r = pipeline.analyze_image(b"x", "image/png", "en", Img(o))
        self.assertEqual(r["tier"], "red"); self.assertEqual(r["source"], "screenshot")

    def test_screenshot_unreadable_grey(self):
        r = pipeline.analyze_image(b"x", "image/png", "en", Img(out(cannot_tell_reasons=["blurry"])))
        self.assertEqual(r["tier"], "grey")

    def test_screenshot_invented_quote_not_red(self):
        o = out(message_text="hello dear", tactics=[{"type": "asks_share_otp_pin_cvv", "quote": "send otp"}])
        self.assertNotEqual(pipeline.analyze_image(b"x", "image/png", "en", Img(o))["tier"], "red")

    def test_oversize_image_grey(self):
        r = pipeline.analyze_image(b"x" * (config.MAX_IMAGE_BYTES + 1), "image/png", "en", Img(out()))
        self.assertEqual(r["tier"], "grey")

    def test_complaint(self):
        d = complaint.draft({"signals": [{"type": "asks_share_otp_pin_cvv", "quote": "Share your OTP"}], "links": []}, "en")
        self.assertIn("1930", d); self.assertIn("Share your OTP", d)
        self.assertIn("1930", complaint.draft({"signals": [], "links": []}, "hi"))

    def test_handler_bad_image(self):
        ev = {"requestContext": {"http": {"method": "POST", "path": "/check"}}, "body": json.dumps({"image_b64": "!!notb64"})}
        self.assertEqual(handler.lambda_handler(ev)["statusCode"], 400)

    def test_complaint_endpoint(self):
        ev = {"requestContext": {"http": {"method": "POST", "path": "/complaint"}}, "body": json.dumps({"result": {"signals": [], "links": []}})}
        self.assertEqual(handler.lambda_handler(ev)["statusCode"], 200)

    def test_alert_off_without_config(self):
        self.assertFalse(family.alert("123456", {"tier": "red"}))
        self.assertFalse(family.alert("123456", {"tier": "blue"}))

if __name__ == "__main__":
    unittest.main()
