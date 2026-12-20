import os, sys, unittest, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import factcheck, imagecheck, config

class F(unittest.TestCase):
    def test_parse(self):
        p = {"claims": [{"text": "X cures Y", "claimReview": [{"url": "https://a.org/1", "publisher": {"name": "A"}, "textualRating": "False"}, {"url": "javascript:x"}]}]}
        r = factcheck.parse(p); self.assertEqual(len(r), 1); self.assertEqual(r[0]["rating"], "False")
    def test_no_key_unavailable(self):
        config.FACTCHECK_KEY = ""
        r = factcheck.run("Drinking hot water cures all viruses, forward to all", "en", lambda *a, **k: ({"query": "hot water cures viruses"}, {}))
        self.assertEqual(r["status"], "unavailable")
    def test_short_and_noclaim(self):
        self.assertEqual(factcheck.run("hi", "en")["status"], "noclaim")
        self.assertEqual(factcheck.run("long enough message here", "en", lambda *a, **k: ({"query": ""}, {}))["status"], "noclaim")
    def test_none_found(self):
        config.FACTCHECK_KEY = "k"; orig = factcheck.search; factcheck.search = lambda q, l: []
        try: self.assertEqual(factcheck.run("long enough message here", "en", lambda *a, **k: ({"query": "q"}, {}))["status"], "none")
        finally: factcheck.search = orig; config.FACTCHECK_KEY = ""

class I(unittest.TestCase):
    def go(self, out):
        return imagecheck.run(b"x", "image/png", "en", lambda *a, **k: (out, {}))
    def test_two_signs_possible(self):
        r = self.go({"readable": True, "signs": [{"type": "hands_or_fingers", "note": "six fingers"}, {"type": "text_or_logos", "note": "garbled text"}]})
        self.assertEqual(r["kind"], "possible"); self.assertEqual(r["tier"], "amber")
    def test_one_sign_not_enough(self):
        self.assertEqual(self.go({"readable": True, "signs": [{"type": "hands_or_fingers", "note": "x"}]})["kind"], "none")
    def test_never_real_or_blue(self):
        for o in ({"readable": True, "signs": []}, None, {"readable": False, "signs": []}):
            r = self.go(o); self.assertNotEqual(r["tier"], "blue")
            self.assertNotRegex(r["reason"].lower().replace("does not mean the picture is real", ""), r"\b(is real|genuine|authentic)\b")
    def test_error_is_cannot(self):
        def boom(*a, **k): raise RuntimeError()
        self.assertEqual(imagecheck.run(b"x", "image/png", "en", boom)["kind"], "cannot")

if __name__ == "__main__": unittest.main()
