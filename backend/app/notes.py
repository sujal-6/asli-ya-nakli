"""Community notes on forwards and pictures, like X's, but small.

Rules (all in code, none in the model):
- A note needs a label, 5-280 characters, and an https source link.
- The author's own family sees it at once. Everyone else sees it only when it has at least
  MIN_RATINGS ratings from at least MIN_FAMILIES different families and at least MIN_HELPFUL of them
  say helpful. Notes marked kind="seed" are demo data and are always shown with that badge.
- A family cannot rate its own note. One rating per family per note (a new one replaces the old).
- Matching: text by a hash of the normalised words; pictures by a 64-bit difference hash made in the
  browser (hex), matched when at most MAX_HAMMING bits differ.
LIMITS: a "family" is a pairing code anyone can create, so someone could make many codes. This is
fine for a demo and not for real use; a real version needs verified accounts."""
import hashlib
import re
import time
import unicodedata
import uuid

from . import config

LABELS = ["made_with_ai", "generated_picture", "ai_not_correct", "context"]
MIN_RATINGS, MIN_FAMILIES, MIN_HELPFUL, MAX_HAMMING = 3, 2, 0.70, 6

_URL = re.compile(r"https?://\S+", re.I)
_KEEP = re.compile(r"[^\w\u0900-\u097F ]+", re.U)


def fingerprint_text(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").casefold()
    t = _URL.sub(" ", t)
    t = _KEEP.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()[:500]
    return "t:" + hashlib.sha256(t.encode()).hexdigest()[:32] if len(t) >= 8 else ""


def valid_image_hash(h) -> bool:
    return isinstance(h, str) and re.fullmatch(r"[0-9a-f]{16}", h) is not None


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def stats(note: dict) -> dict:
    r = note.get("ratings", {})
    n = len(r)
    helpful = sum(1 for v in r.values() if v)
    return {"ratings": n, "helpful": helpful, "families": n}


def visible(note: dict, viewer: str) -> bool:
    if note.get("kind") == "seed":
        return True
    if viewer and note.get("author") == viewer:
        return True
    s = stats(note)
    return s["ratings"] >= MIN_RATINGS and s["families"] >= MIN_FAMILIES and s["helpful"] / s["ratings"] >= MIN_HELPFUL


def public(note: dict, viewer: str) -> dict:
    s = stats(note)
    return {"id": note["id"], "fp": note["fp"], "label": note["label"], "note": note["note"],
            "source_url": note["source_url"], "kind": note.get("kind", "community"),
            "mine": bool(viewer) and note.get("author") == viewer,
            "pending": not (note.get("kind") == "seed" or s["ratings"] >= MIN_RATINGS and s["helpful"] / s["ratings"] >= MIN_HELPFUL and s["families"] >= MIN_FAMILIES),
            "ratings": s["ratings"], "helpful": s["helpful"],
            "my_rating": note.get("ratings", {}).get(viewer) if viewer else None}


class MemoryStore:
    """Used by tests and dev/mock_server.py."""
    def __init__(self): self.items = {}
    def put(self, note): self.items[(note["fp"], note["id"])] = note
    def get(self, fp, nid): return self.items.get((fp, nid))
    def by_fp(self, fp): return [n for (f, _), n in self.items.items() if f == fp]
    def images(self): return [n for n in self.items.values() if n.get("fp_type") == "image"]


class DynamoStore:
    def __init__(self):
        import boto3
        self.t = boto3.resource("dynamodb", region_name=config.BEDROCK_REGION).Table(config.NOTES_TABLE)

    def put(self, note):
        self.t.put_item(Item=note)

    def get(self, fp, nid):
        return self.t.get_item(Key={"fp": fp, "id": nid}).get("Item")

    def by_fp(self, fp):
        from boto3.dynamodb.conditions import Key
        return self.t.query(KeyConditionExpression=Key("fp").eq(fp), Limit=50).get("Items", [])

    def images(self):
        from boto3.dynamodb.conditions import Attr
        out, kw = [], {"FilterExpression": Attr("fp_type").eq("image")}
        while len(out) < 500:  # demo scale: a scan is fine for a few hundred notes
            r = self.t.scan(**kw)
            out += r.get("Items", [])
            if "LastEvaluatedKey" not in r:
                break
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        return out


def _target(body: dict):
    """Return (fp, fp_type) from {text} or {image_hash}, or (None, None)."""
    if valid_image_hash(body.get("image_hash")):
        return body["image_hash"], "image"
    fp = fingerprint_text(str(body.get("text", "")))
    return (fp, "text") if fp else (None, None)


def _matches(store, fp, fp_type):
    if fp_type == "text":
        return store.by_fp(fp)
    return [n for n in store.images() if hamming(n["fp"], fp) <= MAX_HAMMING]


def lookup(store, body):
    fp, ft = _target(body)
    viewer = str(body.get("family_code", ""))
    if not fp:
        return {"notes": []}
    notes = [public(n, viewer) for n in _matches(store, fp, ft) if visible(n, viewer)]
    # the viewer's own pending notes come first, then the best-rated
    notes.sort(key=lambda n: (not n["mine"], -n["helpful"]))
    return {"notes": notes[:5], "fp": fp, "fp_type": ft}


def add(store, body):
    fp, ft = _target(body)
    author = str(body.get("family_code", ""))
    text = str(body.get("note", "")).strip()
    url = str(body.get("source_url", "")).strip()
    if not (fp and re.fullmatch(r"\d{6}", author) and body.get("label") in LABELS and 5 <= len(text) <= 280
            and url.startswith("https://") and len(url) <= 300 and " " not in url):
        return None
    note = {"fp": fp, "id": uuid.uuid4().hex[:12], "fp_type": ft, "label": body["label"], "note": text,
            "source_url": url, "author": author, "kind": "community", "ratings": {}, "created": int(time.time())}
    store.put(note)
    return public(note, author)


def rate(store, body):
    viewer = str(body.get("family_code", ""))
    note = store.get(str(body.get("fp", "")), str(body.get("id", "")))
    if not note or not re.fullmatch(r"\d{6}", viewer) or note.get("author") == viewer or not isinstance(body.get("helpful"), bool):
        return None
    note.setdefault("ratings", {})[viewer] = body["helpful"]
    store.put(note)
    return public(note, viewer)


def handle(path: str, body: dict, store):
    """Return (status, payload)."""
    if store is None:
        return 503, {"error": "notes_unavailable"}
    if path.endswith("/notes/lookup"):
        return 200, lookup(store, body)
    if path.endswith("/notes/add"):
        r = add(store, body)
        return (200, {"note": r}) if r else (400, {"error": "invalid_note"})
    if path.endswith("/notes/rate"):
        r = rate(store, body)
        return (200, {"note": r}) if r else (400, {"error": "invalid_rating"})
    return 404, {"error": "not_found"}


_store = None


def get_store():
    global _store
    if not config.NOTES_TABLE:
        return None
    if _store is None:
        _store = DynamoStore()
    return _store
