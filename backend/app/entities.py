"""Pull links, phone numbers, UPI IDs, amounts and warning words out of a message.

This is plain code, no model. The results are evidence handed to the model and
used by the link checks. A keyword hit alone never decides a verdict.
"""
import re
from urllib.parse import urlsplit

_TLDS = (
    r"co\.in|gov\.in|nic\.in|com|info|online|link|club|live|shop|store|site|top|xyz|net|org|"
    r"app|vip|icu|apk|ly|gl|me|cc|ws|tk|ml|ga|cf|gq|in|co"
)

URL_RE = re.compile(
    r"(?<![@\w.\-])("
    r"(?:https?://|www\.)[^\s<>\"'()\[\]{}]+"
    r"|(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+(?:" + _TLDS + r")(?![a-z0-9\-])(?:/[^\s<>\"'()\[\]{}]*)?"
    r")",
    re.IGNORECASE,
)

PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)")
TOLLFREE_RE = re.compile(r"(?<!\d)1800[\s\-]?\d{3}[\s\-]?\d{3,4}(?!\d)")

# name@handle with no dot after the @ (an email has a dot), so it reads as a UPI ID.
UPI_RE = re.compile(r"(?<![\w.\-])[a-z0-9][a-z0-9._\-]{1,}@[a-z]{2,15}(?!\w|\.\w)", re.IGNORECASE)

AMOUNT_RE = re.compile(
    r"(?:₹|\brs\.?|\binr)\s?\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s?(?:rupees|रुपये|रुपए|रु\b|/-)",
    re.IGNORECASE,
)

# Warning words, shown to the model as evidence only. English, Hindi, Hinglish.
_ASCII_KEYWORDS = [
    "otp", "pin", "cvv", "kyc", "arrest", "digital arrest", "cbi", "police", "customs", "trai",
    "narcotics", "parcel", "courier", "blocked", "suspended", "suspend", "urgent", "urgently",
    "immediately", "turant", "abhi", "apk", "install", "anydesk", "teamviewer", "quicksupport",
    "refund", "lottery", "prize", "winner", "guaranteed", "deposit", "task", "earn", "profit",
    "investment", "upi", "qr", "video call", "do not tell", "don't tell", "kisi ko mat batana",
    "gift card", "verify", "update", "expire", "expires", "challan", "disconnect", "disconnected",
]
_HINDI_KEYWORDS = [
    "गिरफ्तार", "ओटीपी", "केवाईसी", "तुरंत", "अभी", "ब्लॉक", "पार्सल", "कूरियर", "पुलिस",
    "सीबीआई", "कस्टम", "वीडियो कॉल", "किसी को न बताएँ", "किसी को मत बताना", "लॉटरी", "इनाम",
    "पिन", "रिफंड", "निवेश", "चालान", "बिजली", "कनेक्शन",
]
_ASCII_RES = [(k, re.compile(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", re.IGNORECASE)) for k in _ASCII_KEYWORDS]


def _clean_url(raw: str) -> str:
    return raw.rstrip(".,;:!?)\"'")


def normalise_url(raw: str) -> str:
    raw = _clean_url(raw)
    if not re.match(r"(?i)^https?://", raw):
        raw = "http://" + raw
    return raw


def host_of(url: str) -> str:
    try:
        host = urlsplit(url).hostname or ""
    except ValueError:
        return ""
    return host.lower().rstrip(".")


def find_urls(text: str) -> list:
    seen, out = set(), []
    for m in URL_RE.finditer(text):
        url = normalise_url(m.group(1))
        if url not in seen and host_of(url):
            seen.add(url)
            out.append(url)
    return out


def find_phones(text: str) -> list:
    found = []
    for rx in (PHONE_RE, TOLLFREE_RE):
        for m in rx.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if digits not in found:
                found.append(digits)
    return found


def find_upi_ids(text: str) -> list:
    return sorted({m.group(0).lower() for m in UPI_RE.finditer(text)})


def find_amounts(text: str) -> list:
    return [m.group(0).strip() for m in AMOUNT_RE.finditer(text)]


def find_keywords(text: str) -> list:
    hits = [k for k, rx in _ASCII_RES if rx.search(text)]
    hits += [k for k in _HINDI_KEYWORDS if k in text]
    return sorted(set(hits))


def extract(text: str) -> dict:
    return {
        "urls": find_urls(text),
        "phones": find_phones(text),
        "upi_ids": find_upi_ids(text),
        "amounts": find_amounts(text),
        "keywords": find_keywords(text),
    }


APK_NAME_RE = re.compile(r"[\w\-\(\)]+\.apk\b", re.IGNORECASE)


def find_apk_names(text: str) -> list:
    """File names like 'Wedding Card.apk' written in the message (not the bare word '.apk')."""
    return sorted({m.group(0) for m in APK_NAME_RE.finditer(text or "")})
