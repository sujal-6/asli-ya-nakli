"""normalise -> entities -> link checks -> model -> verify -> tier -> wording -> (speech)."""
import time

from . import actions, config, entities, links as linkmod, tiering, wording, llm as llmmod


def _clean(text: str) -> str:
    return (text or "").replace("\x00", "").strip()[: config.MAX_INPUT_CHARS]


def analyze_image(image: bytes, media_type: str, language: str, llm, safe_browsing_key: str = "", speak=None) -> dict:
    """Screenshot path: the model reads the text, then the same code checks run on what it read.
    Quotes are verified against the model's own reading, which is weaker than verifying against
    the user's text, so the result carries source="screenshot"."""
    t0 = time.time()
    lang = "hi" if language == "hi" else "en"
    meta = {"model": None, "escalated": False, "input_tokens": 0, "output_tokens": 0}
    if not image or len(image) > config.MAX_IMAGE_BYTES:
        return _build("grey", lang, [], [], "unknown", None, [], meta, t0, speak)
    model_out, text = None, ""
    for model_id, esc in ((config.MODEL_ID, False), (config.ESCALATION_MODEL_ID, True)):
        try:
            out, usage = llm.analyse_image(image, media_type, model_id)
        except Exception:
            out, usage = None, {}
        meta["input_tokens"] += usage.get("inputTokens", 0)
        meta["output_tokens"] += usage.get("outputTokens", 0)
        meta["model"], meta["escalated"] = model_id, esc
        if llmmod.validate(out):
            model_out, text = out, _clean(out.get("message_text", ""))
            break
    if model_out is None or len(text) < config.MIN_INPUT_CHARS:
        if model_out is not None:
            model_out = {**model_out, "tactics": [], "cannot_tell_reasons": model_out.get("cannot_tell_reasons") or ["unreadable"]}
        link_results = []
    else:
        link_results = linkmod.check_links(entities.extract(text)["urls"], safe_browsing_key)
    verdict = tiering.assign(text, model_out, link_results)
    r = _finish(verdict, model_out, lang, link_results, meta, t0, speak)
    r["source"] = "screenshot"
    return r


def analyze(text: str, language: str, llm, safe_browsing_key: str = "", speak=None) -> dict:
    """Return the result dict. Raw message text is never stored or logged here."""
    t0 = time.time()
    lang = "hi" if language == "hi" else "en"
    text = _clean(text)
    meta = {"model": None, "escalated": False, "input_tokens": 0, "output_tokens": 0}

    if len(text) < config.MIN_INPUT_CHARS:
        return _build("grey", lang, [], [], "unknown", None, [], meta, t0, speak)

    ents = entities.extract(text)
    link_results = linkmod.check_links(ents["urls"], safe_browsing_key)

    model_out = None
    for model_id, esc in ((config.MODEL_ID, False), (config.ESCALATION_MODEL_ID, True)):
        try:
            out, usage = llm.analyse(text, link_results, model_id)
        except Exception:
            out, usage = None, {}
        meta["input_tokens"] += usage.get("inputTokens", 0)
        meta["output_tokens"] += usage.get("outputTokens", 0)
        meta["model"] = model_id
        meta["escalated"] = esc
        if llmmod.validate(out):
            model_out = out
            break

    verdict = tiering.assign(text, model_out, link_results)
    return _finish(verdict, model_out, lang, link_results, meta, t0, speak)


def _finish(verdict, model_out, lang, link_results, meta, t0, speak):
    family = (model_out or {}).get("scam_family", "unknown")
    reason = None
    if model_out:
        key = "reason_hi" if lang == "hi" else "reason_en"
        if wording.reason_ok(model_out.get(key)) and (lang != "hi" or wording.has_devanagari(model_out.get(key))):
            reason = model_out[key].strip()
    return _build(verdict["tier"], lang, verdict["hard"], verdict["soft"], family, reason, link_results,
                  meta, t0, speak, dropped=verdict["dropped"], model_unavailable=verdict["model_unavailable"])


def _build(tier, lang, hard, soft, family, reason, link_results, meta, t0, speak, dropped=None, model_unavailable=False):
    if tier == "blue" and (hard or soft):
        tier = "amber"
    if not reason:
        reason = actions.FALLBACK_REASONS[tier][lang]
    action = actions.action_for(tier, family, lang)
    result = {
        "tier": tier,
        "label": actions.TIER_LABELS[tier][lang],
        "reason": reason,
        "action": action,
        "language": lang,
        "signals": [{"type": s["type"], "quote": s["quote"], "source": s["source"], "hard": s in hard}
                    for s in hard + soft],
        "links": [{"url": l["url"], "status": l["status"], "expanded_to": l["expanded_to"],
                   "safe_browsing": l["safe_browsing"]} for l in link_results],
        "model_unavailable": model_unavailable,
        "dropped_count": len(dropped or []),
        "meta": {**meta, "latency_ms": int((time.time() - t0) * 1000)},
        "audio_b64": None,
    }
    if speak:
        result["audio_b64"] = speak(reason + " " + action, lang)
    return result
