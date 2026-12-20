"""Plain-text complaint draft for the person to copy into cybercrime.gov.in or read out to 1930.
Built only from the check result. It contains no personal data; the person fills the blanks."""
from . import actions

_T = {
    "en": {
        "head": "DRAFT complaint (edit before use)",
        "intro": "I received a message that looks like an attempt to cheat me.",
        "when": "Date and time received: ______",
        "channel": "Received on (SMS / WhatsApp / call / other): ______",
        "sender": "Sender number or name: ______",
        "signs": "Warning signs found by the checking tool:",
        "links": "Links in the message:",
        "money": "Did I send money or share a code or details? (yes / no, amount, date, UPI/account used): ______",
        "steps": "Where to report: call 1930 (cyber fraud helpline) at once if money was sent, and file at cybercrime.gov.in. Report the number at sancharsaathi.gov.in (Chakshu).",
        "note": "Keep the original message and screenshots. This draft was made by a helper tool and is not legal advice.",
    },
    "hi": {
        "head": "शिकायत का मसौदा (इस्तेमाल से पहले ठीक कर लें)",
        "intro": "मुझे एक संदेश मिला जो मुझे ठगने की कोशिश जैसा लगता है।",
        "when": "संदेश मिलने की तारीख़ और समय: ______",
        "channel": "किस पर मिला (एसएमएस / व्हाट्सऐप / फ़ोन कॉल / अन्य): ______",
        "sender": "भेजने वाले का नंबर या नाम: ______",
        "signs": "जाँच में मिले चेतावनी के संकेत:",
        "links": "संदेश में दिए लिंक:",
        "money": "क्या मैंने पैसे भेजे या कोई कोड या जानकारी बताई? (हाँ / नहीं, रकम, तारीख़, यूपीआई/खाता): ______",
        "steps": "कहाँ शिकायत करें: अगर पैसे गए हों तो तुरंत 1930 (साइबर ठगी हेल्पलाइन) पर फ़ोन करें और cybercrime.gov.in पर शिकायत दर्ज करें। नंबर की रिपोर्ट sancharsaathi.gov.in (चक्षु) पर करें।",
        "note": "असली संदेश और स्क्रीनशॉट सँभालकर रखें। यह मसौदा एक सहायक टूल ने बनाया है, यह क़ानूनी सलाह नहीं है।",
    },
}


def draft(result: dict, language: str) -> str:
    t = _T["hi" if language == "hi" else "en"]
    lines = [t["head"], "", t["intro"], "", t["when"], t["channel"], t["sender"], ""]
    sigs = result.get("signals", [])
    if sigs:
        lines.append(t["signs"])
        for s in sigs[:8]:
            lines.append(f'- {s["type"].replace("_", " ")}: "{s["quote"]}"')
        lines.append("")
    urls = [l["url"] for l in result.get("links", [])]
    if urls:
        lines.append(t["links"])
        lines += [f"- {u}" for u in urls]
        lines.append("")
    lines += [t["money"], "", t["steps"], "", t["note"]]
    return "\n".join(lines)
