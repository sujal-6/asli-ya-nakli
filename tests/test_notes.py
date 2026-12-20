import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import notes

T = "Drinking hot water cures every virus! Forward to everyone http://x.co/1"
class N(unittest.TestCase):
    def setUp(self): self.s = notes.MemoryStore()
    def add(self, author="111111", **k):
        b = {"text": T, "family_code": author, "label": "context", "note": "No evidence for this claim.", "source_url": "https://example.org/a"}
        b.update(k); return notes.add(self.s, b)

    def test_fingerprint_ignores_links_and_punctuation(self):
        self.assertEqual(notes.fingerprint_text(T), notes.fingerprint_text("drinking HOT water cures every virus forward to everyone"))
        self.assertEqual(notes.fingerprint_text("hi"), "")

    def test_validation(self):
        self.assertIsNone(self.add(source_url="http://insecure.org"))
        self.assertIsNone(self.add(note="no"))
        self.assertIsNone(self.add(label="spam"))
        self.assertIsNone(self.add(author="abc"))

    def test_author_sees_immediately_others_do_not(self):
        n = self.add()
        self.assertEqual(len(notes.lookup(self.s, {"text": T, "family_code": "111111"})["notes"]), 1)
        self.assertEqual(notes.lookup(self.s, {"text": T, "family_code": "222222"})["notes"], [])
        self.assertEqual(notes.lookup(self.s, {"text": T})["notes"], [])

    def test_visible_after_enough_helpful_ratings(self):
        n = self.add()
        for fam in ("222222", "333333"):
            notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": fam, "helpful": True})
        self.assertEqual(notes.lookup(self.s, {"text": T, "family_code": "999999"})["notes"], [])  # only 2 ratings
        notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": "444444", "helpful": True})
        self.assertEqual(len(notes.lookup(self.s, {"text": T, "family_code": "999999"})["notes"]), 1)

    def test_unhelpful_stays_hidden(self):
        n = self.add()
        for fam, v in (("222222", True), ("333333", False), ("444444", False)):
            notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": fam, "helpful": v})
        self.assertEqual(notes.lookup(self.s, {"text": T, "family_code": "999999"})["notes"], [])

    def test_cannot_rate_own_and_rating_replaces(self):
        n = self.add()
        self.assertIsNone(notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": "111111", "helpful": True}))
        notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": "222222", "helpful": True})
        r = notes.rate(self.s, {"fp": n["fp"], "id": n["id"], "family_code": "222222", "helpful": False})
        self.assertEqual((r["ratings"], r["helpful"]), (1, 0))

    def test_seed_always_visible(self):
        self.s.put({"fp": notes.fingerprint_text(T), "id": "s1", "fp_type": "text", "label": "context", "note": "Demo data", "source_url": "https://e.org", "author": "", "kind": "seed", "ratings": {}})
        self.assertEqual(notes.lookup(self.s, {"text": T})["notes"][0]["kind"], "seed")

    def test_image_hash_match(self):
        a = "ffff0000ffff0000"; near = "ffff0000ffff0007"; far = "0000ffff0000ffff"
        n = notes.add(self.s, {"image_hash": a, "family_code": "111111", "label": "made_with_ai", "note": "Made with AI, see source.", "source_url": "https://e.org/x"})
        self.assertEqual(len(notes.lookup(self.s, {"image_hash": near, "family_code": "111111"})["notes"]), 1)
        self.assertEqual(notes.lookup(self.s, {"image_hash": far, "family_code": "111111"})["notes"], [])
        self.assertEqual(notes.hamming(a, near), 3)

    def test_unavailable_store(self):
        self.assertEqual(notes.handle("/notes/lookup", {}, None)[0], 503)

if __name__ == "__main__": unittest.main()
