"""Words the product must never say, and the check that enforces it."""
import re

# English: the product never calls a message safe, genuine or fake, and never vouches for a sender.
_BANNED_EN = re.compile(
    r"\b(safe|safely|genuine|authentic|legit|legitimate|trustworthy|trusted|real|fake|forged|official)\b",
    re.IGNORECASE,
)
_BANNED_HI = ("सुरक्षित", "असली", "नकली", "फ़र्ज़ी", "फर्जी", "वैध", "भरोसेमंद", "प्रामाणिक", "सही है")
_LONG_NUMBER = re.compile(r"\d{5,}")  # the model must not write phone numbers


def reason_ok(text) -> bool:
    if not isinstance(text, str):
        return False
    t = text.strip()
    if not t or len(t.split()) > 40:
        return False
    if _BANNED_EN.search(t) or _LONG_NUMBER.search(re.sub(r"[\s,]", "", t)):
        return False
    return not any(w in t for w in _BANNED_HI)


def has_devanagari(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text or ""))
