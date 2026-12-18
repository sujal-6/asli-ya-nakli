"""Lambda Function URL handler. GET /health, POST /check {text, language}."""
import json

from . import config, llm, pipeline, speech

_llm = None


def _resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body, ensure_ascii=False)}


def lambda_handler(event, context=None):
    global _llm
    http = (event.get("requestContext") or {}).get("http") or {}
    method, path = http.get("method", ""), http.get("path", "")
    if method == "GET" and path.endswith("/health"):
        return _resp(200, {"ok": True})
    if method == "POST" and path.endswith("/check"):
        try:
            body = json.loads(event.get("body") or "{}")
            text = body.get("text", "")
            if not isinstance(text, str):
                raise ValueError
        except ValueError:
            return _resp(400, {"error": "bad_request"})
        _llm = _llm or llm.BedrockLLM()
        result = pipeline.analyze(text, body.get("language", "en"), _llm, config.SAFE_BROWSING_KEY, speech.synthesize)
        m = result["meta"]
        # Log metadata only. The message text is never logged.
        print(json.dumps({"tier": result["tier"], "chars": len(text), "signals": [s["type"] for s in result["signals"]],
                          "model": m["model"], "escalated": m["escalated"], "latency_ms": m["latency_ms"],
                          "in": m["input_tokens"], "out": m["output_tokens"]}))
        return _resp(200, result)
    return _resp(404, {"error": "not_found"})
