import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "eval"))
from metrics import summarize

class M(unittest.TestCase):
    def test_zero_fp_bound(self):
        rows = [{"label": "genuine", "tier": "blue"}] * 60 + [{"label": "scam", "tier": "red"}] * 4
        s = summarize(rows)
        self.assertEqual(s["red_false_positive_rate"], 0); self.assertAlmostEqual(s["red_fp_upper_bound_if_zero"], 0.05)
    def test_fp_counted(self):
        s = summarize([{"label": "genuine", "tier": "red", "hard_genuine": True}, {"label": "genuine", "tier": "blue"}])
        self.assertEqual(s["hard_genuine_called_red"], 1); self.assertEqual(s["red_false_positive_rate"], 0.5)
