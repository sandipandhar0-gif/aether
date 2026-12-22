"""Regression tests: web-search grounding failures must never break chat.

Covers the production incident where a search-intent message ("todays weather
in kolkata") hit a grounding error (403 / no-candidate / connection) and the
retry chain bypassed the plain-answer fallback, surfacing a hard 502.
"""
import io
import unittest
import urllib.error
from unittest.mock import patch

import main

NOTE = "Google Search grounding was unavailable"


def http_error(code, message="boom"):
    body = ('{"error":{"message":"%s"}}' % message).encode()
    return urllib.error.HTTPError("https://example.invalid", code, "err", {}, io.BytesIO(body))


class GeminiFallbackTests(unittest.TestCase):
    def setUp(self):
        self._key = main.GEMINI_API_KEY
        main.GEMINI_API_KEY = "test-key"

    def tearDown(self):
        main.GEMINI_API_KEY = self._key

    def test_http_403_search_falls_back_to_plain(self):
        # Search grounding forbidden for the key must yield a plain answer.
        def fake(model, contents, system, temp, tokens, web_search=False):
            if web_search:
                raise http_error(403, "Search grounding is not enabled for this API key")
            return "plain answer", []
        with patch.object(main, "_request_model", side_effect=fake):
            text, sources = main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                                        web_search=True, with_sources=True)
        self.assertIn(NOTE, text)
        self.assertEqual(sources, [])

    def test_empty_candidate_search_falls_back_to_plain(self):
        # RuntimeError from _request_model (no candidate) used to bypass retry.
        def fake(model, contents, system, temp, tokens, web_search=False):
            if web_search:
                raise RuntimeError("Gemini returned no response candidate.")
            return "plain answer", []
        with patch.object(main, "_request_model", side_effect=fake):
            text, sources = main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                                        web_search=True, with_sources=True)
        self.assertIn(NOTE, text)
        self.assertEqual(sources, [])

    def test_connection_error_search_falls_back_to_plain(self):
        def fake(model, contents, system, temp, tokens, web_search=False):
            if web_search:
                raise urllib.error.URLError("grounding timed out")
            return "plain answer", []
        with patch.object(main, "_request_model", side_effect=fake):
            text, sources = main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                                        web_search=True, with_sources=True)
        self.assertIn(NOTE, text)
        self.assertEqual(sources, [])

    def test_plain_mode_runtime_error_tries_next_model(self):
        calls = {"n": 0}

        def fake(model, contents, system, temp, tokens, web_search=False):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("Gemini returned an empty response.")
            return "from model 2", []
        with patch.object(main, "_request_model", side_effect=fake):
            text = main.gemini([{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(text, "from model 2")
        self.assertGreaterEqual(calls["n"], 2)

    def test_total_failure_still_raises(self):
        def fake(model, contents, system, temp, tokens, web_search=False):
            raise http_error(401, "invalid api key")
        with patch.object(main, "_request_model", side_effect=fake):
            with self.assertRaises(RuntimeError) as ctx:
                main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                            web_search=True, with_sources=True)
        self.assertIn("Models tried", str(ctx.exception))

    def test_search_success_keeps_sources(self):
        def fake(model, contents, system, temp, tokens, web_search=False):
            if web_search:
                return "grounded answer", [{"title": "T", "url": "https://e.x/1"}]
            raise AssertionError("plain call must not happen on success")
        with patch.object(main, "_request_model", side_effect=fake):
            text, sources = main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                                        web_search=True, with_sources=True)
        self.assertEqual(text, "grounded answer")
        self.assertEqual(len(sources), 1)
        self.assertNotIn(NOTE, text)


if __name__ == "__main__":
    unittest.main()
