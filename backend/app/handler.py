"""Lambda Function URL handler.

Routes (all POST unless noted):
  GET  /health
  /check        {text | image_b64+media_type, language, pair_code}
  /voice/start  {audio_b64, media_type}        /voice/result {job, language, pair_code}
  /factcheck    {text, language}               /imagecheck   {image_b64, media_type, language}
  /complaint    {result, language}             /pair         {email}
  /notes/lookup | /notes/add | /notes/rate

Every response is JSON with a status code. An unexpected error returns a JSON 500 (never a bare
Lambda error) so the page can show a clear message. Message text is never logged.
"""
import base64
import binascii
import json
import re

from . import complaint, config, factcheck, family, imagecheck, llm, notes, pipeline, speech, voice

_llm = None


class BadRequest(Exception):
    pass


def _resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def _body(event) -> dict:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        try:
            raw = base64.b64decode(raw).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise BadRequest from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise BadRequest from exc
    if not isinstance(data, dict):
        raise BadRequest
    return data


def _b64(value) -> bytes:
    if not isinstance(value, str):
        raise BadRequest
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest from exc


def _model():
    global _llm
    if _llm is None:
        _llm = llm.BedrockLLM()
    return _llm


def _lang(body) -> str:
    return "hi" if body.get("language") == "hi" else "en"


def _log_check(result, chars, source):
    m = result["meta"]
    print(json.dumps({"tier": result["tier"], "source": source, "chars": chars,
                      "signals": [s["type"] for s in result["signals"]], "model": m["model"],
                      "provider": m.get("provider"), "escalated": m["escalated"], "latency_ms": m["latency_ms"],
                      "in": m["input_tokens"], "out": m["output_tokens"]}))


def _check(body):
    text = body.get("text", "")
    if not isinstance(text, str):
        raise BadRequest
    image = _b64(body["image_b64"]) if body.get("image_b64") else None
    key = config.SAFE_BROWSING_KEY
    if image:
        result = pipeline.analyze_image(image, str(body.get("media_type", "image/jpeg")), _lang(body), _model(), key, speech.synthesize)
    else:
        result = pipeline.analyze(text, _lang(body), _model(), key, speech.synthesize)
    result["family_alerted"] = family.alert(str(body.get("pair_code", "")), result)
    _log_check(result, len(text), "screenshot" if image else "text")
    return 200, result


def _voice_start(body):
    job = voice.start(_b64(body.get("audio_b64", "")), str(body.get("media_type", "")))
    return (200, {"job": job}) if job else (400, {"error": "bad_audio"})


def _voice_result(body):
    r = voice.result(str(body.get("job", "")))
    if r["status"] != "done":
        return 200, {"status": r["status"]}
    res = pipeline.analyze(r["transcript"], _lang(body), _model(), config.SAFE_BROWSING_KEY, speech.synthesize)
    res["source"], res["transcript"] = "voice", r["transcript"]
    res["family_alerted"] = family.alert(str(body.get("pair_code", "")), res)
    _log_check(res, len(r["transcript"]), "voice")
    return 200, {"status": "done", "result": res}


def _factcheck(body):
    return 200, factcheck.run(str(body.get("text", "")), _lang(body))


def _imagecheck(body):
    image = _b64(body.get("image_b64", ""))
    return 200, imagecheck.run(image, str(body.get("media_type", "image/jpeg")), _lang(body))


def _complaint(body):
    if not isinstance(body.get("result"), dict):
        raise BadRequest
    return 200, {"draft": complaint.draft(body["result"], _lang(body))}


def _pair(body):
    code = family.create_pair(str(body.get("email", "")))
    return (200, {"code": code}) if code else (400, {"error": "could_not_pair"})


ROUTES = {
    "/check": _check, "/voice/start": _voice_start, "/voice/result": _voice_result,
    "/factcheck": _factcheck, "/imagecheck": _imagecheck, "/complaint": _complaint, "/pair": _pair,
}


def lambda_handler(event, context=None):
    http = (event.get("requestContext") or {}).get("http") or {}
    method = http.get("method", "")
    path = re.sub(r"/+", "/", http.get("path", "")).rstrip("/")  # tolerate '//check' and trailing slashes
    try:
        if method == "GET" and path.endswith("/health"):
            return _resp(200, {"ok": True})
        if method != "POST":
            return _resp(404, {"error": "not_found"})
        body = _body(event)
        if "/notes/" in path:
            code, payload = notes.handle(path, body, notes.get_store())
            return _resp(code, payload)
        for suffix, fn in ROUTES.items():
            if path.endswith(suffix):
                return _resp(*fn(body))
        return _resp(404, {"error": "not_found"})
    except BadRequest:
        return _resp(400, {"error": "bad_request"})
    except Exception as exc:  # last line of defence: log the type only, never the message
        print(json.dumps({"event": "unhandled_error", "path": path, "error": type(exc).__name__}))
        return _resp(500, {"error": "server_error"})
