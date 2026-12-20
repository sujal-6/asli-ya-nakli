"""Lambda Function URL handler. GET /health, POST /check {text, language}."""
import json

import base64

from . import complaint, config, factcheck, family, imagecheck, llm, notes, pipeline, speech

_llm = None


def _resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body, ensure_ascii=False)}


def lambda_handler(event, context=None):
    global _llm
    http = (event.get("requestContext") or {}).get("http") or {}
    method, path = http.get("method", ""), http.get("path", "")
    if method == "GET" and path.endswith("/health"):
        return _resp(200, {"ok": True})
    if method == "POST" and path.endswith("/pair"):
        try:
            code = family.create_pair(str(json.loads(event.get("body") or "{}").get("email", "")))
        except Exception:
            code = None
        return _resp(200, {"code": code}) if code else _resp(400, {"error": "could_not_pair"})
    if method == "POST" and "/notes/" in path:
        try:
            body = json.loads(event.get("body") or "{}")
            if not isinstance(body, dict):
                raise ValueError
            code, payload = notes.handle(path, body, notes.get_store())
            return _resp(code, payload)
        except ValueError:
            return _resp(400, {"error": "bad_request"})
        except Exception:
            return _resp(500, {"error": "notes_error"})
    if method == "POST" and path.endswith("/factcheck"):
        try:
            body = json.loads(event.get("body") or "{}")
            return _resp(200, factcheck.run(str(body.get("text", "")), body.get("language", "en")))
        except ValueError:
            return _resp(400, {"error": "bad_request"})
    if method == "POST" and path.endswith("/imagecheck"):
        try:
            body = json.loads(event.get("body") or "{}")
            image = base64.b64decode(body.get("image_b64", ""), validate=True)
            return _resp(200, imagecheck.run(image, str(body.get("media_type", "image/jpeg")), body.get("language", "en")))
        except (ValueError, TypeError):
            return _resp(400, {"error": "bad_request"})
    if method == "POST" and path.endswith("/complaint"):
        try:
            body = json.loads(event.get("body") or "{}")
            return _resp(200, {"draft": complaint.draft(body["result"], body.get("language", "en"))})
        except (ValueError, KeyError, TypeError):
            return _resp(400, {"error": "bad_request"})
    if method == "POST" and path.endswith("/check"):
        try:
            body = json.loads(event.get("body") or "{}")
            text = body.get("text", "")
            image_b64 = body.get("image_b64")
            if not isinstance(text, str) or (image_b64 is not None and not isinstance(image_b64, str)):
                raise ValueError
            image = base64.b64decode(image_b64, validate=True) if image_b64 else None
        except ValueError:
            return _resp(400, {"error": "bad_request"})
        _llm = _llm or llm.BedrockLLM()
        lang = body.get("language", "en")
        if image:
            result = pipeline.analyze_image(image, str(body.get("media_type", "image/jpeg")), lang, _llm,
                                            config.SAFE_BROWSING_KEY, speech.synthesize)
        else:
            result = pipeline.analyze(text, lang, _llm, config.SAFE_BROWSING_KEY, speech.synthesize)
        result["family_alerted"] = family.alert(str(body.get("pair_code", "")), result)
        m = result["meta"]
        # Log metadata only. The message text is never logged.
        print(json.dumps({"tier": result["tier"], "chars": len(text), "signals": [s["type"] for s in result["signals"]],
                          "model": m["model"], "escalated": m["escalated"], "latency_ms": m["latency_ms"],
                          "in": m["input_tokens"], "out": m["output_tokens"]}))
        return _resp(200, result)
    return _resp(404, {"error": "not_found"})
