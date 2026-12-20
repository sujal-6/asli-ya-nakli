"""DEV ONLY. Runs the real pipeline with a keyword-based fake model so the page can be tested
offline. Not the product model: never use this for the demo or for evaluation numbers."""
import http.server, json, os, sys
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))
from app import pipeline, notes
STORE = notes.MemoryStore()


class FakeLLM:
    def analyse(self, text, links, model_id=None):
        low = text.lower(); tactics = []
        for kw in ("share your otp", "share otp", "send otp", "otp batao", "video call", "pay now"):
            if kw in low and "do not share" not in low:
                i = low.index(kw); tactics.append({"type": "asks_share_otp_pin_cvv" if "otp" in kw else "payment_demand_with_urgency", "quote": text[i:i + len(kw)]})
        return {"tactics": tactics, "is_notification_or_warning": "do not share" in low, "scam_family": "bank_kyc" if tactics else "unknown",
                "cannot_tell_reasons": [], "reason_en": "It asks you to act on a code." if tactics else "Nothing unusual stands out.",
                "reason_hi": "यह आपसे कोड पर कार्रवाई माँगता है।" if tactics else "कुछ ख़ास अजीब नहीं दिखा।"}, {}


    def analyse_image(self, image, media_type, model_id=None):
        o, u = self.analyse("share your otp now", [])
        o["message_text"] = "share your OTP now"; o["tactics"][0]["quote"] = "share your OTP"
        return o, u


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=os.path.join(ROOT, "frontend"), **k)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "SIMULATE_ERROR" in json.dumps(body):  # lets the page's error state be tested
            self.send_response(500); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b'{"error":"server_error"}'); return
        if self.path.endswith("/pair"):
            r = {"code": "123456"}
        elif self.path.endswith("/voice/start"):
            r = {"job": "ayn-" + "0" * 32}
        elif self.path.endswith("/voice/result"):
            r = {"status": "done", "result": {**pipeline.analyze("share your OTP now", body.get("language", "en"), FakeLLM()), "source": "voice", "transcript": "share your OTP now"}}
        elif "/notes/" in self.path:
            code, payload = notes.handle(self.path, body, STORE)
            data = json.dumps(payload).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(data); return
        elif self.path.endswith("/factcheck"):
            r = {"status": "found", "note": "Fact-checkers have written about a similar claim. Check it is the same claim as yours.", "query": "q",
                 "reviews": [{"claim": "c", "publisher": "Demo Checker", "rating": "False", "title": "Demo data", "url": "https://example.org"}]}
        elif self.path.endswith("/imagecheck"):
            from app import imagecheck
            r = imagecheck.run(b"x", "image/png", body.get("language", "en"), lambda *a, **k: ({"readable": True, "signs": [{"type": "hands_or_fingers", "note": "fingers look odd"}, {"type": "text_or_logos", "note": "text is garbled"}]}, {}))
        elif self.path.endswith("/complaint"):
            from app import complaint
            r = {"draft": complaint.draft(body["result"], body.get("language", "en"))}
        elif body.get("image_b64"):
            import base64
            r = pipeline.analyze_image(base64.b64decode(body["image_b64"]), "image/jpeg", body.get("language", "en"), FakeLLM())
        else:
            r = pipeline.analyze(body.get("text", ""), body.get("language", "en"), FakeLLM())
        data = json.dumps(r, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(data)


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
