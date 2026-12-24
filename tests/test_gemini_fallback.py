"""Regression tests: web-search grounding failures must never break chat.

Covers the production incident where a search-intent message ("todays weather
in kolkata") hit a grounding error (403 / no-candidate / connection) and the
retry chain bypassed the plain-answer fallback, surfacing a hard 502.
"""
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

import main

NOTE = "Google Search grounding was unavailable"


class FakeResp:
    def __init__(self, data):
        self._d = data

    def read(self):
        return json.dumps(self._d).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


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


class RequestModelEmptyRetryTests(unittest.TestCase):
    """Production: plain Gemini returned empty text (thinking model burning
    the 1200-token budget). _request_model must retry direct with a larger
    budget, and surface diagnostics if it still fails."""

    def setUp(self):
        self._key = main.GEMINI_API_KEY
        main.GEMINI_API_KEY = "test-key"

    def tearDown(self):
        main.GEMINI_API_KEY = self._key

    def test_empty_response_retries_direct_with_larger_budget(self):
        first = {"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]}
        second = {"candidates": [{"content": {"parts": [{"text": "hello there"}]}, "finishReason": "STOP"}]}
        payloads = []

        def fake_urlopen(request, timeout=None):
            payloads.append(json.loads(request.data.decode()))
            return FakeResp(first if len(payloads) == 1 else second)

        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            text, sources = main._request_model(
                "m", [{"role": "user", "parts": [{"text": "q"}]}], None, 0.7, 1200, False)
        self.assertEqual(text, "hello there")
        self.assertEqual(sources, [])
        self.assertEqual(len(payloads), 2)
        # thinking-off is now the default on EVERY call (quota burn reduction)
        for gen in (p["generationConfig"] for p in payloads):
            self.assertEqual(gen["thinkingConfig"], {"thinkingBudget": 0})
        self.assertGreaterEqual(payloads[1]["generationConfig"]["maxOutputTokens"], 4096)

    def test_thinking_config_rejected_strips_and_retries(self):
        # Safety net: a model that refuses thinkingConfig must not hard-break
        # chat — one retry without the field, with error detail preserved.
        import io
        import urllib.error as ue
        calls = {"n": 0}

        def fake_urlopen(request, timeout=None):
            calls["n"] += 1
            payload = json.loads(request.data.decode())
            if calls["n"] == 1:
                self.assertEqual(payload["generationConfig"]["thinkingConfig"], {"thinkingBudget": 0})
                raise ue.HTTPError("https://x", 400, "Bad Request", {},
                                   io.BytesIO(b'{"error":{"message":"thinkingConfig is not supported"}}'))
            self.assertNotIn("thinkingConfig", payload["generationConfig"])
            return FakeResp({"candidates": [{"content": {"parts": [{"text": "ok"}]},
                                             "finishReason": "STOP"}]})

        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            text, _ = main._request_model(
                "m", [{"role": "user", "parts": [{"text": "q"}]}], None, 0.7, 1200, False)
        self.assertEqual(text, "ok")
        self.assertEqual(calls["n"], 2)

    def test_non_thinking_400_keeps_error_detail(self):
        import io
        import urllib.error as ue

        def fake_urlopen(request, timeout=None):
            raise ue.HTTPError("https://x", 400, "Bad Request", {},
                               io.BytesIO(b'{"error":{"message":"invalid temperature"}}'))

        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            with self.assertRaises(RuntimeError) as ctx:
                main._request_model(
                    "m", [{"role": "user", "parts": [{"text": "q"}]}], None, 0.7, 1200, False)
        self.assertIn("invalid temperature", str(ctx.exception))

    def test_still_empty_raises_diagnostics(self):
        empty = {"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]}

        with patch.object(main.urllib.request, "urlopen",
                          side_effect=lambda *a, **k: FakeResp(empty)):
            with self.assertRaises(RuntimeError) as ctx:
                main._request_model(
                    "m", [{"role": "user", "parts": [{"text": "q"}]}], None, 0.7, 1200, False)
        msg = str(ctx.exception)
        self.assertIn("empty response", msg)
        self.assertIn("finishReason=MAX_TOKENS", msg)

    def test_search_and_plain_errors_both_survive_in_log(self):
        # The original incident's log masked the search error behind the plain
        # failure; both must appear so one Render log line diagnoses everything.
        def fake(model, contents, system, temp, tokens, web_search=False):
            if web_search:
                raise http_error(403, "Search grounding is not enabled")
            raise RuntimeError("Gemini returned an empty response.")

        with patch.object(main, "_request_model", side_effect=fake):
            with self.assertRaises(RuntimeError) as ctx:
                main.gemini([{"role": "user", "parts": [{"text": "weather"}]}],
                            web_search=True, with_sources=True)
        msg = str(ctx.exception)
        self.assertIn("Gemini HTTP 403", msg)
        self.assertIn("empty response", msg)
        self.assertIn("Models tried", msg)


class AIEerrorCodeTests(unittest.TestCase):
    """Chat failures must map to user-safe codes the UI can explain on screen."""

    def test_quota_errors(self):
        self.assertEqual(main._ai_error_code(RuntimeError(
            "Gemini HTTP 429: You exceeded your current quota, please check your plan and billing details.")),
            "gemini-quota")
        self.assertEqual(main._ai_error_code(RuntimeError(
            "Gemini HTTP 403: Resource has been exhausted (e.g. check quota).")),
            "gemini-quota")

    def test_key_errors(self):
        self.assertEqual(main._ai_error_code(RuntimeError(
            "Gemini HTTP 401: API key not valid. Please pass a valid API key.")),
            "gemini-key")
        self.assertEqual(main._ai_error_code(RuntimeError("Gemini HTTP 402: billing required")),
            "gemini-key")

    def test_network_errors(self):
        self.assertEqual(main._ai_error_code(RuntimeError("Gemini connection failed: timed out")),
            "network")

    def test_unknown_errors_are_generic(self):
        self.assertEqual(main._ai_error_code(RuntimeError("something inexplicable")),
            "ai-unavailable")


class MemoryQuotaGuardTests(unittest.TestCase):
    def test_tiny_messages_skip_memory_extraction(self):
        # Each store_memories call is a full Gemini request — short chatter
        # must not burn quota on it.
        with patch.object(main, "gemini") as fake_gemini, \
             patch.object(main, "conn", side_effect=AssertionError("must not touch DB")):
            main.store_memories("yoo", "guest-x")
            main.store_memories("hi", "guest-x")
        fake_gemini.assert_not_called()

    def test_substantial_messages_still_extract(self):
        from unittest.mock import MagicMock
        fake_c = MagicMock()
        fake_c.__enter__.return_value.execute.return_value.fetchall.return_value = []
        with patch.object(main, "conn", return_value=fake_c), \
             patch.object(main, "gemini", return_value="[]") as fake_gemini:
            main.store_memories("I really enjoy playing football on weekends", "guest-x")
        fake_gemini.assert_called_once()


class ThinkingRestoreTests(unittest.TestCase):
    """A model that yields no visible text with thinking disabled must get a
    thinking-allowed final attempt instead of failing the whole chat."""

    def test_empty_with_thinking_off_restores_thinking(self):
        empty = {"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]}
        ok = {"candidates": [{"content": {"parts": [{"text": "recovered"}]},
                              "finishReason": "STOP"}]}
        payloads = []

        class R:
            def __init__(self, d): self._d = d
            def read(self): return json.dumps(self._d).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def fake_urlopen(request, timeout=None):
            payloads.append(json.loads(request.data.decode()))
            return R(empty if len(payloads) <= 2 else ok)

        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            text, _ = main._request_model(
                "m", [{"role": "user", "parts": [{"text": "q"}]}], None, 0.7, 1200, False)
        self.assertEqual(text, "recovered")
        self.assertEqual(len(payloads), 3)
        self.assertIn("thinkingConfig", payloads[0]["generationConfig"])
        self.assertIn("thinkingConfig", payloads[1]["generationConfig"])
        self.assertNotIn("thinkingConfig", payloads[2]["generationConfig"])


class FriendlySuffixTests(unittest.TestCase):
    def test_known_codes_get_human_reasons(self):
        self.assertIn("resets automatically", main._friendly_reply_suffix("gemini-quota"))
        self.assertIn("credentials", main._friendly_reply_suffix("gemini-key"))
        self.assertIn("unreachable", main._friendly_reply_suffix("network"))

    def test_unknown_code_gets_no_suffix(self):
        self.assertEqual(main._friendly_reply_suffix("ai-unavailable"), "")
        self.assertEqual(main._friendly_reply_suffix(None), "")


if __name__ == "__main__":
    unittest.main()
