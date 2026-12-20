"""'AI picture' check. A hint about possible signs, never a detector and never a verdict of real or fake.
Wording rules: never "real", "genuine", "fake" or "AI-generated" as a fact. At least two different
signs are needed before we say "possible signs". Even then we hand off to the Deepfakes Analysis Unit."""
from . import config, llm as llmmod

SYSTEM = ("You look at one image a person received and list visible signs that it might be AI-made or edited "
          "(for example: distorted hands or text, mismatched shadows, odd skin or background texture, repeated patterns, "
          "a face that does not match the body, blurry edits around a person). Only list signs you can actually see. "
          "Do not guess who anyone is. You cannot prove anything: never say the image is real or fake. "
          "If the image is too small, blurry or compressed to judge, set readable=false.")
SIGN_TYPES = ["hands_or_fingers", "text_or_logos", "lighting_or_shadows", "skin_or_hair_texture",
              "background_or_repeats", "face_body_mismatch", "edit_edges", "other"]
SCHEMA = {"type": "object", "properties": {
    "readable": {"type": "boolean"},
    "signs": {"type": "array", "items": {"type": "object", "properties": {
        "type": {"type": "string", "enum": SIGN_TYPES}, "note": {"type": "string"}}, "required": ["type", "note"]}},
}, "required": ["readable", "signs"]}

TEXT = {
    "en": {"possible": ("Possible signs of AI or editing", "I noticed some things that can show up in AI-made or edited pictures. This is only a hint, not proof either way."),
           "none": ("No obvious signs seen", "I did not notice obvious signs. This does not mean the picture is real; good fakes can look fine."),
           "cannot": ("Cannot tell", "This picture is too small or blurry for me to judge. WhatsApp also lowers picture quality."),
           "handoff": f"To check a video or picture properly, send it to the Deepfakes Analysis Unit on WhatsApp: {config.DAU_TIPLINE}. Do not forward it to others meanwhile."},
    "hi": {"possible": ("AI या एडिट के संभावित संकेत", "मुझे कुछ ऐसी बातें दिखीं जो AI से बनी या एडिट की गई तस्वीरों में आ सकती हैं। यह सिर्फ़ एक संकेत है, सबूत नहीं।"),
           "none": ("कोई साफ़ संकेत नहीं दिखा", "मुझे कोई साफ़ संकेत नहीं दिखा। इसका मतलब यह नहीं कि तस्वीर सच्ची है; अच्छी नक़ली तस्वीरें भी ठीक दिख सकती हैं।"),
           "cannot": ("तय नहीं कर पाया", "यह तस्वीर इतनी छोटी या धुँधली है कि मैं तय नहीं कर पाया। व्हाट्सऐप तस्वीर की गुणवत्ता भी घटा देता है।"),
           "handoff": f"तस्वीर या वीडियो की ठीक से जाँच के लिए उसे डीपफ़ेक एनालिसिस यूनिट के व्हाट्सऐप नंबर {config.DAU_TIPLINE} पर भेजिए। तब तक किसी और को आगे न भेजें।"},
}


def classify(out) -> str:
    if not isinstance(out, dict) or not isinstance(out.get("signs"), list) or not isinstance(out.get("readable"), bool):
        return "cannot"
    if not out["readable"]:
        return "cannot"
    kinds = {s.get("type") for s in out["signs"] if isinstance(s, dict) and s.get("type") in SIGN_TYPES and str(s.get("note", "")).strip()}
    return "possible" if len(kinds) >= 2 else "none"


def run(image: bytes, media_type: str, language: str, structured=None) -> dict:
    lang = "hi" if language == "hi" else "en"
    t = TEXT[lang]
    out = None
    if image and len(image) <= config.MAX_IMAGE_BYTES:
        fmt = {"image/png": "png", "image/webp": "webp", "image/gif": "gif"}.get(media_type, "jpeg")
        structured = structured or llmmod.structured
        try:
            out, _ = structured([{"image": {"format": fmt, "source": {"bytes": image}}}, {"text": "List visible signs."}],
                                SYSTEM, "report_image_signs", SCHEMA)
        except Exception:
            out = None
    kind = classify(out)
    label, reason = t[kind]
    signs = [{"type": s["type"], "note": s["note"][:200]} for s in (out or {}).get("signs", [])
             if isinstance(s, dict) and s.get("type") in SIGN_TYPES][:5] if kind == "possible" else []
    return {"kind": kind, "tier": {"possible": "amber", "none": "grey", "cannot": "grey"}[kind],
            "label": label, "reason": reason, "handoff": t["handoff"], "signs": signs}
