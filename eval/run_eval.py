"""python eval/run_eval.py testset.jsonl --api https://.../  |  --local (needs AWS credentials + boto3)"""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
sys.path.insert(0, os.path.dirname(__file__))
from metrics import summarize


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("testset"); ap.add_argument("--api"); ap.add_argument("--local", action="store_true")
    a = ap.parse_args()
    if a.local:
        from app import pipeline, llm
        model = llm.BedrockLLM()
        check = lambda t, lang: pipeline.analyze(t, lang, model)
    else:
        def check(t, lang):
            req = urllib.request.Request(a.api.rstrip("/") + "/check", json.dumps({"text": t, "language": lang}).encode(),
                                         {"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=90))
    rows = []
    for line in open(a.testset, encoding="utf-8"):
        if not line.strip(): continue
        it = json.loads(line)
        r = check(it["text"], it.get("language", "en"))
        rows.append({"id": it["id"], "label": it["label"], "hard_genuine": it.get("hard_genuine", False), "tier": r["tier"]})
        if (it["label"] == "genuine" and r["tier"] == "red") or (it["label"] == "scam" and r["tier"] == "blue"):
            print("MISS", it["id"], it["label"], r["tier"])
    print(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    main()
