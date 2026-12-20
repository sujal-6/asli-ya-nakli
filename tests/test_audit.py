"""Edge cases and failure paths found in the code audit."""
import io, json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import config, handler, links, llm, pipeline


def ev(path, body=None, method="POST", raw=None):
    return {"requestContext": {"http": {"method": method, "path": path}}, "body": raw if raw is not None else json.dumps(body or {})}


def out(**k):
    d = {"tactics": [], "is_notification_or_warning": False, "scam_family": "unknown", "cannot_tell_reasons": [],
         "reason_en": "Nothing unusual.", "reason_hi": "कुछ अजीब नहीं।", "message_text": ""}
    d.update(k); return d


class Handler(unittest.TestCase):
    def test_bad_json_and_non_dict(self):
        self.assertEqual(handler.lambda_handler(ev("/check", raw="{oops"))["statusCode"], 400)
        self.assertEqual(handler.lambda_handler(ev("/check", raw="[1,2]"))["statusCode"], 400)

    def test_double_slash_and_trailing_slash_paths(self):
        self.assertEqual(handler.lambda_handler(ev("//health", method="GET"))["statusCode"], 200)
        self.assertEqual(handler.lambda_handler(ev("/health/", method="GET"))["statusCode"], 200)
        self.assertEqual(handler.lambda_handler(ev("//complaint", {"result": {"signals": [], "links": []}}))["statusCode"], 200)

    def test_unknown_route_and_method(self):
        self.assertEqual(handler.lambda_handler(ev("/nope", {}))["statusCode"], 404)
        self.assertEqual(handler.lambda_handler(ev("/check", method="GET"))["statusCode"], 404)

    def test_unexpected_error_is_json_500(self):
        with mock.patch.object(pipeline, "analyze", side_effect=RuntimeError("boom secret text")):
            r = handler.lambda_handler(ev("/check", {"text": "hello world"}))
        self.assertEqual(r["statusCode"], 500)
        self.assertEqual(json.loads(r["body"]), {"error": "server_error"})
        self.assertNotIn("secret", r["body"])

    def test_complaint_needs_result_dict(self):
        self.assertEqual(handler.lambda_handler(ev("/complaint", {"result": "x"}))["statusCode"], 400)

    def test_base64_body(self):
        import base64
        e = ev("/complaint", raw=base64.b64encode(json.dumps({"result": {"signals": [], "links": []}}).encode()).decode())
        e["isBase64Encoded"] = True
        self.assertEqual(handler.lambda_handler(e)["statusCode"], 200)


class Links(unittest.TestCase):
    def test_malformed_url_does_not_raise(self):
        r = links.check_url("http://[::1")
        self.assertEqual(r["status"], "unknown")

    def test_link_cap(self):
        urls = [f"https://example{i}.test/x" for i in range(12)]
        self.assertEqual(len(links.check_links(urls)), links.MAX_LINKS)


class Fallback(unittest.TestCase):
    """Groq fallback: Bedrock failure -> Groq answer, labelled, and no pointless second Bedrock call."""
    def test_pipeline_stops_after_groq_invalid(self):
        calls = []
        class Fake:
            def analyse(self, text, lk, model_id=None):
                calls.append(model_id); return None, {"provider": "groq"}
        r = pipeline.analyze("hello there my friend", "en", Fake())
        self.assertEqual(len(calls), 1); self.assertEqual(r["meta"]["provider"], "groq"); self.assertEqual(r["tier"], "grey")

    def test_groq_answer_is_labelled_with_groq_model(self):
        class Fake:
            def analyse(self, text, lk, model_id=None): return out(), {"provider": "groq", "prompt_tokens": 7, "completion_tokens": 3}
        r = pipeline.analyze("beta dinner at eight", "en", Fake())
        self.assertEqual(r["meta"]["model"], config.GROQ_MODEL_ID)
        self.assertEqual((r["meta"]["input_tokens"], r["meta"]["output_tokens"]), (7, 3))

    def test_bedrock_failure_uses_groq_when_key_set(self):
        payload = {"choices": [{"message": {"tool_calls": [{"function": {"name": llm.TOOL_NAME, "arguments": json.dumps(out())}}]}}], "usage": {}}
        class Resp(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False
        old = config.GROQ_API_KEY
        config.GROQ_API_KEY = "test-key"
        try:
            with mock.patch.object(llm, "_bedrock", side_effect=RuntimeError("down")), \
                 mock.patch("urllib.request.urlopen", return_value=Resp(json.dumps(payload).encode())):
                got, usage = llm.BedrockLLM().analyse("hello there", [])
        finally:
            config.GROQ_API_KEY = old
        self.assertEqual(usage["provider"], "groq"); self.assertTrue(llm.validate(got))

    def test_no_fallback_for_images(self):
        old = config.GROQ_API_KEY
        config.GROQ_API_KEY = "test-key"
        try:
            with mock.patch.object(llm, "_bedrock", side_effect=RuntimeError("down")):
                with self.assertRaises(RuntimeError):
                    llm.BedrockLLM().analyse_image(b"x", "image/png")
        finally:
            config.GROQ_API_KEY = old

    def test_validate_rejects_non_string_message_text(self):
        self.assertFalse(llm.validate(out(message_text=["x"])))


class Speech(unittest.TestCase):
    def test_no_speech_for_empty_input(self):
        called = []
        r = pipeline.analyze("  ", "en", object(), speak=lambda *a: called.append(1))
        self.assertEqual(r["tier"], "grey"); self.assertEqual(called, [])

if __name__ == "__main__": unittest.main()
