"""Metrics for the labelled test set. Label 'scam' or 'genuine'. Red-tier false positives come first."""
import math


def summarize(rows):
    """rows: list of {label, tier, hard_genuine(optional bool)}."""
    gen = [r for r in rows if r["label"] == "genuine"]
    sc = [r for r in rows if r["label"] == "scam"]
    hard = [r for r in gen if r.get("hard_genuine")]
    def n(rs, tiers): return sum(1 for r in rs if r["tier"] in tiers)
    out = {
        "n_scam": len(sc), "n_genuine": len(gen), "n_hard_genuine": len(hard),
        "genuine_called_red": n(gen, {"red"}),
        "genuine_called_red_or_amber": n(gen, {"red", "amber"}),
        "hard_genuine_called_red": n(hard, {"red"}),
        "scam_called_red": n(sc, {"red"}),
        "scam_called_red_or_amber": n(sc, {"red", "amber"}),
        "scam_called_blue": n(sc, {"blue"}),
        "grey_total": n(rows, {"grey"}),
    }
    out["red_false_positive_rate"] = out["genuine_called_red"] / len(gen) if gen else None
    # Rule of three: with 0 errors in n trials the 95% upper bound is about 3/n.
    out["red_fp_upper_bound_if_zero"] = 3 / len(gen) if gen and out["genuine_called_red"] == 0 else None
    out["scam_red_rate"] = out["scam_called_red"] / len(sc) if sc else None
    out["scam_red_or_amber_rate"] = out["scam_called_red_or_amber"] / len(sc) if sc else None
    return out
