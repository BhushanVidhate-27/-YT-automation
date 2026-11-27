"""Offline tests for the independent Gemini Developer API backup."""
import io
import json
import os
import unittest
import urllib.error
from types import SimpleNamespace
from unittest.mock import patch
import gemini_fallback as gf

class GeminiBackupTests(unittest.TestCase):
    def test_direct_google_json_request_and_response(self):
        captured = []
        def fake_open(req, timeout=0):
            captured.append((req, timeout))
            data = {"candidates": [{"finishReason": "STOP", "content": {
                "parts": [{"text": '{"beats":[{"en":"funny","hi":"मज़ाक"}]}'}]}}]}
            return io.BytesIO(json.dumps(data).encode())
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-only-never-publish",
                                      "GEMINI_MODEL": "gemini-3.5-flash-lite"}):
            result = gf.generate_json("Be funny", "Return a story", transport=fake_open)
        self.assertEqual(result["beats"][0]["en"], "funny")
        request, timeout = captured[0]
        self.assertTrue(request.full_url.endswith("/models/gemini-3.5-flash-lite:generateContent"))
        self.assertEqual(request.get_header("X-goog-api-key"), "test-only-never-publish")
        sent = json.loads(request.data)
        self.assertEqual(sent["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(sent["contents"][0]["parts"][0]["text"], "Return a story")
        self.assertEqual(timeout, 110)

    def test_unconfigured_backup_requires_separate_gemini_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                gf.generate_json("system", "prompt")

    def test_api_rejection_explains_quota_without_exposing_secret(self):
        def fail(req, timeout=0):
            raise urllib.error.HTTPError(
                req.full_url, 429, "rate limit", {},
                io.BytesIO(b'{"error":{"status":"RESOURCE_EXHAUSTED"}}'))
        with patch.dict(os.environ, {"GEMINI_API_KEY": "never-leak"}):
            with self.assertRaisesRegex(RuntimeError, r"HTTP 429.*RESOURCE_EXHAUSTED") as err:
                gf.generate_json("system", "prompt", transport=fail)
        self.assertNotIn("never-leak", str(err.exception))

    def test_wusrouter_quota_switches_to_google_instead_of_retry_spam(self):
        import requests
        import cartoon_fiction as cf
        http_err = requests.HTTPError("quota", response=SimpleNamespace(status_code=429))
        with patch.dict(os.environ, {"MODEL_API_KEY": "fake-wusrouter",
                                      "MODEL_BASE_URL": "https://wusrouter.com/v1",
                                      "GEMINI_API_KEY": "fake-gemini"}), \
             patch("requests.post", side_effect=http_err) as post, \
             patch("gemini_fallback.generate_json", return_value={"ok": True}) as google:
            result = cf.ask("Return a JSON cartoon")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(post.call_count, 1)
        google.assert_called_once()

    def test_v2_director_model_provenance_on_fallback(self):
        import requests
        import shorts_doodle_v2 as v2
        http_err = requests.HTTPError("quota", response=SimpleNamespace(status_code=429))
        with patch.dict(os.environ, {"MODEL_API_KEY": "fake-wusrouter",
                                      "MODEL_BASE_URL": "https://wusrouter.com/v1",
                                      "GEMINI_API_KEY": "fake-gemini",
                                      "GEMINI_MODEL": "gemini-3.5-flash-lite"}), \
             patch("requests.post", side_effect=http_err) as post, \
             patch("gemini_fallback.generate_json", return_value={"ok": True}):
            result = v2.ask("Return a scene")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(v2.ask.last_model, "gemini-3.5-flash-lite")
        self.assertEqual(post.call_count, 1)

if __name__ == "__main__":
    unittest.main()
