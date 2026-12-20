"""Add clearly-labelled DEMO notes to the notes table. Run once after deploy:
   NOTES_TABLE=<table name> AWS_REGION=ap-south-1 python3 scripts/seed_notes.py
The texts are invented examples, not real fact-checks. The page shows them with a 'Demo data' badge."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import notes

SEEDS = [
    ("Drinking hot water every hour cures all viruses. Forward to everyone you love!", "context",
     "Demo data: invented example of a note. Real notes link to a named fact-check.", "https://example.org/demo-note"),
    ("Government giving free 5GB data to everyone, click the link and forward to 10 friends", "ai_not_correct",
     "Demo data: invented example of a note about a chain forward.", "https://example.org/demo-note-2"),
]
store = notes.get_store()
for text, label, note, url in SEEDS:
    fp = notes.fingerprint_text(text)
    store.put({"fp": fp, "id": "seed" + fp[2:8], "fp_type": "text", "label": label, "note": note, "source_url": url,
               "author": "", "kind": "seed", "ratings": {}, "created": int(time.time())})
    print("seeded", fp)
