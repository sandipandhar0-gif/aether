"""Tavily search integration tests with Groq-generated answers."""
import json
import unittest
import urllib.error
from unittest.mock import patch

import main


class FakeResp:
    def __init__(self, data):
        self._data = data
    def read(self):
        return json.dumps(self._data).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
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
        self.key = main.TAVILY_API_KEY
        main.TAVILY_API_KEY = "tvly-test-key"
    def tearDown(self):
        main.TAVILY_API_KEY = self.key

    def test_missing_key_raises(self):
        main.TAVILY_API_KEY = ""
        with self.assertRaisesRegex(RuntimeError, "TAVILY_API_KEY"):
            main.tavily_search("q")

    def test_parses_validates_and_caps_results(self):
        captured = {}
        def fake_urlopen(request, timeout=None):
            captured["payload"] = json.loads(request.data.decode())
            captured["headers"] = dict(request.header_items())
            captured["timeout"] = timeout
            return FakeResp(TAVILY_OK)
        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            hits = main.tavily_search("weather kolkata")
        self.assertEqual([h["url"] for h in hits],
                         ["https://wx.example/kol", "https://wx.example/week"])
        self.assertEqual(hits[0]["content"], "31C, humid")
        self.assertEqual(captured["payload"]["api_key"], "tvly-test-key")
        self.assertEqual(captured["payload"]["max_results"], 6)
        self.assertEqual(captured["headers"].get("Authorization"), "Bearer tvly-test-key")
        self.assertEqual(captured["timeout"], 15)

    def test_blank_query_and_empty_results_raise(self):
        with patch.object(main.urllib.request, "urlopen",
                          side_effect=AssertionError("blank query must not call API")):
            with self.assertRaises(RuntimeError):
                main.tavily_search("   ")
        with patch.object(main.urllib.request, "urlopen",
                          return_value=FakeResp({"results": []})):
            with self.assertRaisesRegex(RuntimeError, "no usable results"):
                main.tavily_search("q")


class GroqTavilyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.groq_key = main.GROQ_API_KEY
        self.tavily_key = main.TAVILY_API_KEY
        self.router_key = main.OPENROUTER_API_KEY
        main.GROQ_API_KEY = "groq-test-key"
        main.TAVILY_API_KEY = "tvly-test-key"
        main.OPENROUTER_API_KEY = ""
    def tearDown(self):
        main.GROQ_API_KEY = self.groq_key
        main.TAVILY_API_KEY = self.tavily_key
        main.OPENROUTER_API_KEY = self.router_key

    def test_tavily_results_are_injected_into_groq_prompt_and_returned(self):
        captured = {}
        def fake_urlopen(request, timeout=None):
            return FakeResp(TAVILY_OK)
        def fake_provider(base, key, model, messages, temp, tokens, provider):
            captured["base"] = base
            captured["messages"] = messages
            captured["provider"] = provider
            return "It is 31C and humid in Kolkata."
        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen), \
             patch.object(main, "_provider_chat_completion", side_effect=fake_provider):
            text, sources = main.aether_generate(CONTENTS, system_instruction="SYS",
                                                 web_search=True, with_sources=True)
        self.assertEqual(captured["base"], "https://api.groq.com/openai/v1")
        self.assertEqual(captured["provider"], "Groq")
        prompt = captured["messages"][0]["content"]
        self.assertIn("SYS", prompt)
        self.assertIn("https://wx.example/kol", prompt)
        self.assertIn("31C, humid", prompt)
        self.assertEqual(len(sources), 2)
        self.assertEqual(text, "It is 31C and humid in Kolkata.")

    def test_tavily_failure_answers_without_claiming_search(self):
        with patch.object(main, "tavily_search", side_effect=urllib.error.URLError("tavily down")), \
             patch.object(main, "_provider_chat_completion", return_value="general answer"):
            text, sources = main.aether_generate(CONTENTS, web_search=True, with_sources=True)
        self.assertEqual(sources, [])
        self.assertIn("Live web search was unavailable", text)

    def test_plain_chat_never_touches_tavily(self):
        with patch.object(main, "tavily_search",
                          side_effect=AssertionError("plain chat must not search")), \
             patch.object(main, "_provider_chat_completion", return_value="plain answer"):
            self.assertEqual(main.aether_generate(CONTENTS, web_search=False), "plain answer")


if __name__ == "__main__":
    unittest.main()
