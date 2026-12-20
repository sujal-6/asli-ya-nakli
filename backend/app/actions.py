"""Hand-written wording. The model never writes official numbers or actions.

DRAFT: every row must be checked against an official advisory before the demo.
Hindi lines are written in Devanagari and should be listened to once through Polly.
"""

TIER_LABELS = {
    "red": {"en": "Likely scam", "hi": "संभवतः ठगी"},
    "amber": {"en": "Looks risky, verify first", "hi": "जोखिम लगता है, पहले जाँच लें"},
    "grey": {"en": "Cannot tell", "hi": "तय नहीं कर पाया"},
    "blue": {"en": "No red flags found", "hi": "कोई चेतावनी नहीं मिली"},
}

# Used when the model's own reason sentence is missing or breaks a wording rule.
FALLBACK_REASONS = {
    "red": {"en": "This message shows signs of a scam.", "hi": "इस संदेश में ठगी के संकेत दिखते हैं।"},
    "amber": {"en": "This message has some warning signs.", "hi": "इस संदेश में कुछ चेतावनी के संकेत हैं।"},
    "grey": {"en": "I could not read this clearly.", "hi": "मैं इसे साफ़ नहीं पढ़ पाया।"},
    "blue": {"en": "I found no warning signs in this message.", "hi": "मुझे इस संदेश में कोई चेतावनी के संकेत नहीं मिले।"},
}

TIER_ACTIONS = {
    "red": {
        "en": "Do not reply, do not pay and do not share any code. Hang up or stop replying. Ask a family member, or call your bank on the number on your card.",
        "hi": "जवाब न दें, पैसे न दें और कोई कोड न बताएँ। फ़ोन काट दें या बात बंद करें। परिवार के किसी सदस्य से पूछें, या कार्ड पर लिखे नंबर पर बैंक को फ़ोन करें।",
    },
    "amber": {
        "en": "Do not act yet. Check with the bank or company using the number on your card or the official app, not the one in the message.",
        "hi": "अभी कुछ न करें। संदेश वाले नंबर की जगह कार्ड पर लिखे नंबर या आधिकारिक ऐप से बैंक या कंपनी से पुष्टि करें।",
    },
    "grey": {
        "en": "I cannot tell. Show this to a family member, or check with the official app or number.",
        "hi": "यह मैं तय नहीं कर पाया। इसे परिवार के किसी सदस्य को दिखाइए, या आधिकारिक ऐप या नंबर से पूछिए।",
    },
    "blue": {
        "en": "I found no warning signs. This is not a guarantee. If it asks for money or a code, check in the official app first.",
        "hi": "मुझे कोई चेतावनी के संकेत नहीं मिले। यह कोई गारंटी नहीं है। अगर इसमें पैसे या कोई कोड माँगा गया हो, तो पहले आधिकारिक ऐप में जाँच लीजिए।",
    },
}

# Scam-family specific actions, used for red and amber when the family is known.
FAMILY_ACTIONS = {
    "digital_arrest": {
        "en": "Hang up. No police, CBI or customs officer arrests anyone or takes money over a video call. Call 112, or go to your local police station yourself.",
        "hi": "फ़ोन काट दीजिए। कोई पुलिस, सीबीआई या कस्टम अधिकारी वीडियो कॉल पर गिरफ़्तारी नहीं करता और न पैसे माँगता है। 112 पर फ़ोन कीजिए, या ख़ुद अपने नज़दीकी थाने जाइए।",
    },
    "bank_kyc": {
        "en": "Do not click the link or share any code. Open your bank's app yourself, or call the number on the back of your card.",
        "hi": "लिंक पर क्लिक न करें और कोई कोड न बताएँ। अपने बैंक का ऐप ख़ुद खोलें, या कार्ड के पीछे लिखे नंबर पर फ़ोन करें।",
    },
    "utility_disconnect": {
        "en": "Do not call the number in the message. Check your bill on the provider's official website or app.",
        "hi": "संदेश में दिए नंबर पर फ़ोन न करें। अपना बिल कंपनी की आधिकारिक वेबसाइट या ऐप पर देखें।",
    },
    "courier_customs": {
        "en": "Do not pay. Check your parcel on the courier's official tracking page yourself.",
        "hi": "पैसे न दें। अपना पार्सल कूरियर कंपनी के आधिकारिक ट्रैकिंग पेज पर ख़ुद देखें।",
    },
    "investment_trading": {
        "en": "Do not send money. Check the app and the adviser on the SEBI investor website first.",
        "hi": "पैसे न भेजें। पहले सेबी की निवेशक वेबसाइट पर ऐप और सलाहकार की जाँच करें।",
    },
    "part_time_job": {
        "en": "Do not pay any deposit or fee. No proper employer asks you to pay in order to earn.",
        "hi": "कोई जमा राशि या फ़ीस न दें। कोई भी सही नियोक्ता कमाने के लिए पैसे नहीं माँगता।",
    },
    "upi_collect_refund": {
        "en": "Never approve a request to receive money. Receiving money never needs your PIN.",
        "hi": "पैसे पाने के नाम पर आया कोई अनुरोध मंज़ूर न करें। पैसे पाने के लिए कभी पिन नहीं डालना पड़ता।",
    },
    "family_emergency": {
        "en": "Hang up. Call your family member on the number you already have, and ask for your family code word.",
        "hi": "फ़ोन काट दीजिए। अपने परिवार के सदस्य को उनके पुराने, सेव किए नंबर पर फ़ोन कीजिए और अपना पारिवारिक कोड शब्द पूछिए।",
    },
    "apk_challan": {
        "en": "Do not install anything from a message. Check challans or bills only on the official website, typed in by yourself.",
        "hi": "संदेश से कोई ऐप इंस्टॉल न करें। चालान या बिल सिर्फ़ आधिकारिक वेबसाइट पर, पता ख़ुद टाइप करके देखें।",
    },
    "fake_customer_care": {
        "en": "Do not call this number. Get the company's official number from its own website. Never share your screen or any code.",
        "hi": "इस नंबर पर फ़ोन न करें। कंपनी का आधिकारिक नंबर उसकी अपनी वेबसाइट से लीजिए। अपनी स्क्रीन या कोई कोड किसी को न बताएँ।",
    },
    "prize_lottery": {
        "en": "Do not pay or share details to claim a prize. A true prize never asks for money first.",
        "hi": "इनाम पाने के लिए पैसे न दें और अपनी जानकारी साझा न करें। सच्चा इनाम पाने के लिए पहले पैसे नहीं माँगे जाते।",
    },
    "invitation_apk": {
        "en": "Do not open or install this file. A real invitation never needs an app to view it. Call the person on their old number and ask. If you already installed it, switch off mobile data and call 1930.",
        "hi": "इस फ़ाइल को न खोलें और न इंस्टॉल करें। असली निमंत्रण देखने के लिए कोई ऐप नहीं लगता। उस व्यक्ति को उसके पुराने नंबर पर फ़ोन करके पूछिए। अगर इंस्टॉल कर लिया हो, तो मोबाइल डेटा बंद करें और 1930 पर फ़ोन करें।",
    },
    "festive_pass_or_charity": {
        "en": "Do not pay or click. Confirm any party, event pass, gift or charity appeal with the organiser on a number you already have. Never pay a fee to receive a prize or a pass.",
        "hi": "पैसे न दें और लिंक पर क्लिक न करें। पार्टी, पास, उपहार या दान की अपील की पुष्टि आयोजक से अपने पहले से सेव किए नंबर पर कीजिए। इनाम या पास पाने के लिए कभी पैसे न दें।",
    },
    "appointment_booking_number": {
        "en": "Do not call a number you found by searching, and do not install anything to book or change an appointment. Use the hospital, airline or bank's own website or app.",
        "hi": "खोज में मिले नंबर पर फ़ोन न करें और अपॉइंटमेंट बुक या बदलने के लिए कुछ इंस्टॉल न करें। अस्पताल, एयरलाइन या बैंक की अपनी वेबसाइट या ऐप का इस्तेमाल करें।",
    },
}

SCAM_FAMILIES = list(FAMILY_ACTIONS) + ["other_scam", "not_a_scam_pattern", "unknown"]

# Official channels, curated by hand. Check each before the demo.
HELPLINES = {
    "emergency": "112",
    "cyber_fraud_helpline": "1930",
    "cybercrime_portal": "cybercrime.gov.in",
    "chakshu": "sancharsaathi.gov.in",
}


def action_for(tier: str, scam_family: str, language: str) -> str:
    lang = "hi" if language == "hi" else "en"
    if tier in ("red", "amber") and scam_family in FAMILY_ACTIONS:
        return FAMILY_ACTIONS[scam_family][lang]
    return TIER_ACTIONS[tier][lang]
