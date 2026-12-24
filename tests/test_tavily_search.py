"""Tavily external-search integration tests.

Architecture under test: when a TAVILY_API_KEY is configured, web-search
messages query Tavily (own free quota), the results are injected into the
prompt, Gemini answers plainly, and the returned sources are Tavily's own
list. Any Tavily failure must fall back to Google grounding, and no key
must preserve the grounding path exactly.
"""
import json
import unittest
import urllib.error
from unittest.mock import patch

import main


class FakeResp:
    def __init__(self, data):
        self._d = data

    def read(self):
        return json.dumps(self._d).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


TAVILY_OK = {"results": [
    {"title": "Kolkata weather today", "url": "https://wx.example/kol", "content": "31C, humid"},
    {"title": "Weekly forecast", "url": "https://wx.example/week", "content": "rain Sunday"},
    {"title": "bad scheme", "url": "ftp://nope", "content": "x"},
    {"title": "duplicate", "url": "https://wx.example/kol", "content": "dup"},
]}

CONTENTS = [{"role": "user", "parts": [{"text": "whats the weather in kolkata today"}]}]


class TavilySearchUnitTests(unittest.TestCase):
    def setUp(self):
        self._key = main.TAVILY_API_KEY
        main.TAVILY_API_KEY = "tvly-test-key"

    def tearDown(self):
        main.TAVILY_API_KEY = self._key

    def test_missing_key_raises(self):
        main.TAVILY_API_KEY = ""
        with self.assertRaises(RuntimeError) as ctx:
            main.tavily_search("q")
        self.assertIn("TAVILY_API_KEY", str(ctx.exception))

    def test_parses_validates_and_caps_results(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["payload"] = json.loads(request.data.decode())
            captured["headers"] = dict(request.header_items())
            captured["timeout"] = timeout
            return FakeResp(TAVILY_OK)

        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            hits = main.tavily_search("weather kolkata")
        # ftp:// dropped, duplicate dropped; http(s) kept with content
        self.assertEqual([h["url"] for h in hits],
                         ["https://wx.example/kol", "https://wx.example/week"])
        self.assertEqual(hits[0]["title"], "Kolkata weather today")
        self.assertEqual(hits[0]["content"], "31C, humid")
        # request shape: key sent both in body and Bearer header
        self.assertEqual(captured["payload"]["api_key"], "tvly-test-key")
        self.assertEqual(captured["payload"]["query"], "weather kolkata")
        self.assertEqual(captured["payload"]["max_results"], 6)
        self.assertEqual(captured["headers"].get("Authorization"), "Bearer tvly-test-key")
        self.assertEqual(captured["timeout"], 15)

    def test_blank_query_raises_without_http(self):
        with patch.object(main.urllib.request, "urlopen",
                          side_effect=AssertionError("must not call Tavily with a blank query")):
            with self.assertRaises(RuntimeError):
                main.tavily_search("   ")

    def test_no_results_raises(self):
        with patch.object(main.urllib.request, "urlopen",
                          side_effect=lambda *a, **k: FakeResp({"results": []})):
            with self.assertRaises(RuntimeError) as ctx:
                main.tavily_search("q")
        self.assertIn("no usable results", str(ctx.exception))


class GeminiTavilyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self._gkey = main.GEMINI_API_KEY
        self._tkey = main.TAVILY_API_KEY
        main.GEMINI_API_KEY = "test-key"
        main.TAVILY_API_KEY = "tvly-test-key"

    def tearDown(self):
        main.GEMINI_API_KEY = self._gkey
        main.TAVILY_API_KEY = self._tkey

    def test_tavily_path_answers_plain_and_returns_tavily_sources(self):
        captured = {}

        def fake_request(model, contents, system, temp, tokens, web_search=False):
            captured["web_search"] = web_search
            captured["system"] = system
            return "It is 31C and humid in Kolkata.", []

        with patch.object(main, "_request_model", side_effect=fake_request), \
             patch.object(main.urllib.request, "urlopen",
                          side_effect=lambda *a, **k: FakeResp(TAVILY_OK)):
            text, sources = main.gemini(CONTENTS, system_instruction="SYS",
                                        web_search=True, with_sources=True)
        # Gemini answered plainly — grounding tool never engaged
        self.assertIs(captured["web_search"], False)
        # results were injected into the prompt
        self.assertIn("SYS", captured["system"])
        self.assertIn("https://wx.example/kol", captured["system"])
        self.assertIn("31C, humid", captured["system"])
        # sources are Tavily's list, content stripped, badge-worthy
        self.assertEqual(sources, [
            {"title": "Kolkata weather today", "url": "https://wx.example/kol"},
            {"title": "Weekly forecast", "url": "https://wx.example/week"},
        ])
        self.assertEqual(text, "It is 31C and humid in Kolkata.")
        self.assertNotIn("grounding was unavailable", text)

    def test_tavily_failure_falls_back_to_grounding(self):
        seen = {}

        def fake_request(model, contents, system, temp, tokens, web_search=False):
            seen["web_search"] = web_search
            if web_search:
                return "grounded answer", [{"title": "G", "url": "https://g.example/"}]
            raise AssertionError("plain call must not run when Tavily failed and grounding is next")

        with patch.object(main.urllib.request, "urlopen",
                          side_effect=urllib.error.URLError("tavily down")), \
             patch.object(main, "_request_model", side_effect=fake_request):
            text, sources = main.gemini(CONTENTS, web_search=True, with_sources=True)
        self.assertTrue(seen["web_search"])
        self.assertEqual(text, "grounded answer")
        self.assertEqual(sources[0]["title"], "G")

    def test_no_tavily_key_keeps_grounding_path(self):
        main.TAVILY_API_KEY = ""
        seen = {}

        def fake_request(model, contents, system, temp, tokens, web_search=False):
            seen["web_search"] = web_search
            return "grounded", [{"title": "G", "url": "https://g.example/"}]

        # urlopen must NOT be called (no Tavily HTTP request attempted)
        with patch.object(main.urllib.request, "urlopen",
                          side_effect=AssertionError("Tavily must not be contacted without a key")), \
             patch.object(main, "_request_model", side_effect=fake_request):
            text, sources = main.gemini(CONTENTS, web_search=True, with_sources=True)
        self.assertTrue(seen["web_search"])
        self.assertEqual(text, "grounded")

    def test_plain_messages_never_touch_tavily(self):
        def fake_request(model, contents, system, temp, tokens, web_search=False):
            return "plain answer", []

        with patch.object(main.urllib.request, "urlopen",
                          side_effect=AssertionError("no HTTP for plain chat")), \
             patch.object(main, "_request_model", side_effect=fake_request):
            text = main.gemini(CONTENTS, web_search=False)
        self.assertEqual(text, "plain answer")


class TavilyKeyCheckTests(unittest.TestCase):
    """Startup probe: logs must prove the key works, not just exists."""

    def setUp(self):
        self._key = main.TAVILY_API_KEY
        main.TAVILY_API_KEY = "tvly-test-key"

    def tearDown(self):
        main.TAVILY_API_KEY = self._key

    def test_check_passes_when_search_works(self):
        with patch.object(main, "tavily_search",
                          return_value=[{"title": "t", "url": "https://x.example/"}]):
            self.assertTrue(main._tavily_key_check())

    def test_check_returns_false_and_never_raises(self):
        with patch.object(main, "tavily_search",
                          side_effect=RuntimeError("HTTP Error 401: Unauthorized")):
            self.assertFalse(main._tavily_key_check())


if __name__ == "__main__":
    unittest.main()
