"""Assign the verdict tier in code. The model never decides red on its own.

Red   : at least one hard signal, and its quoted words are verified in the message.
Amber : soft signals, or a hard signal whose quote could not be verified.
Grey  : the model (or the input) is not clear enough.
Blue  : no signals found. Never worded as "safe".
"""
import re
import unicodedata

HARD_TACTICS = {
    "asks_share_otp_pin_cvv",
    "upi_collect_or_approval_request",
    "payment_demand_with_urgency",
    "install_app_or_remote_access",
    "authority_claim_demanding_money_or_video_call",
    "guaranteed_returns_with_payment",
    "link_asks_login_or_payment",
}
SOFT_TACTICS = {
    "urgency",
    "secrecy",
    "unsolicited_contact",
    "prize_or_gain",
    "move_to_other_app",
    "threat_or_fear",
    "impersonates_family_or_known_person",
}
ALL_TACTICS = HARD_TACTICS | SOFT_TACTICS

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)
_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").translate(_ZERO_WIDTH).translate(_QUOTES)
    return re.sub(r"\s+", " ", s).strip().casefold()


def quote_in_text(quote: str, text: str) -> bool:
    q = norm(quote)
    return len(q) >= 3 and q in norm(text)


def _code_signals(links: list):
    hard, soft = [], []
    for link in links or []:
        label = link.get("expanded_to") or link.get("url")
        if link.get("apk"):
            hard.append({"type": "install_app_or_remote_access", "quote": label, "source": "code"})
        if link.get("safe_browsing") == "flagged":
            hard.append({"type": "safe_browsing_flagged", "quote": label, "source": "code"})
        status = link.get("status")
        if status == "lookalike":
            soft.append({"type": "lookalike_link", "quote": label, "source": "code"})
        elif status == "shortener":
            soft.append({"type": "shortened_link", "quote": label, "source": "code"})
        elif status == "unknown":
            soft.append({"type": "link_not_on_allowlist", "quote": label, "source": "code"})
        if link.get("punycode"):
            soft.append({"type": "punycode_link", "quote": label, "source": "code"})
    return hard, soft


def assign(text: str, model_out, links: list) -> dict:
    hard, soft, dropped = [], [], []
    code_hard, code_soft = _code_signals(links)
    hard += code_hard
    soft += code_soft
    from .entities import find_apk_names
    apk_names = find_apk_names(text)
    bad_link = any(l.get("status") in ("lookalike", "unknown", "shortener") for l in (links or []))

    notification = False
    cannot_tell = False
    model_hard_verified = []
    if model_out is not None:
        notification = bool(model_out.get("is_notification_or_warning"))
        cannot_tell = bool(model_out.get("cannot_tell_reasons"))
        for t in model_out.get("tactics", []):
            ttype, quote = t.get("type"), t.get("quote", "")
            if ttype not in ALL_TACTICS:
                dropped.append({"type": ttype, "quote": quote, "reason": "unknown_type"})
                continue
            if not quote_in_text(quote, text):
                dropped.append({"type": ttype, "quote": quote, "reason": "quote_not_in_message"})
                continue
            entry = {"type": ttype, "quote": quote, "source": "model"}
            if ttype == "link_asks_login_or_payment" and not bad_link:
                soft.append(entry)  # a link to an allow-listed site, or no link: not enough for red
            elif ttype in HARD_TACTICS:
                model_hard_verified.append(entry)
            else:
                soft.append(entry)

    if apk_names:
        entry = {"type": "install_app_or_remote_access", "quote": apk_names[0], "source": "code"}
        # A message that only warns about .apk files is not a scam; otherwise a named .apk file is a hard signal.
        (soft if notification else hard).append(entry)

    if notification and model_hard_verified:
        # The model calls it a notification or warning but also cites a hard request: conflicting, stay in the middle.
        soft += model_hard_verified
    else:
        hard += model_hard_verified

    dropped_hard = [d for d in dropped if d["type"] in HARD_TACTICS]

    if hard:
        tier = "red"
    elif soft or dropped_hard:
        tier = "amber"
    elif model_out is None or cannot_tell:
        tier = "grey"
    else:
        tier = "blue"

    return {
        "tier": tier,
        "hard": hard,
        "soft": soft,
        "dropped": dropped,
        "notification": notification,
        "model_unavailable": model_out is None,
    }
