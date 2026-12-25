"""Groq provider, fallback, memory, and transcription regression tests."""
import json
import unittest
from unittest.mock import MagicMock, patch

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


class GroqProviderTests(unittest.TestCase):
    def setUp(self):
        self.groq_key = main.GROQ_API_KEY
        self.router_key = main.OPENROUTER_API_KEY
        main.GROQ_API_KEY = "groq-test-key"
        main.OPENROUTER_API_KEY = ""

    def tearDown(self):
        main.GROQ_API_KEY = self.groq_key
        main.OPENROUTER_API_KEY = self.router_key

    def test_messages_convert_gemini_history_shape_to_openai_roles(self):
        messages = main._openai_messages(
            [{"role": "user", "parts": [{"text": "hi"}]},
             {"role": "model", "parts": [{"text": "hello"}]}],
            "You are AETHER")
        self.assertEqual(messages, [
            {"role": "system", "content": "You are AETHER"},
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "hello"},
        ])

    def test_plain_chat_uses_groq(self):
        with patch.object(main, "_provider_chat_completion", return_value="hello") as call:
            answer = main.aether_generate(
                [{"role": "user", "parts": [{"text": "hi"}]}],
                system_instruction="SYS")
        self.assertEqual(answer, "hello")
        self.assertEqual(call.call_args.args[0], "https://api.groq.com/openai/v1")
        self.assertEqual(call.call_args.args[-1], "Groq")
        self.assertEqual(call.call_args.args[3][0], {"role": "system", "content": "SYS"})

    def test_transient_groq_limit_uses_openrouter_fallback(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[RuntimeError("Groq HTTP 429: rate limit"), "backup answer"]) as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(answer, "backup answer")
        self.assertEqual(call.call_count, 2)
        self.assertEqual(call.call_args.args[0], "https://openrouter.ai/api/v1")
        self.assertEqual(call.call_args.args[-1], "OpenRouter")

    def test_auth_failure_does_not_trigger_fallback(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=RuntimeError("Groq HTTP 401: invalid key")) as call:
            with self.assertRaises(RuntimeError):
                main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        call.assert_called_once()

    def test_missing_groq_key_fails_clearly(self):
        main.GROQ_API_KEY = ""
        with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
            main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])

    def test_memory_extraction_uses_groq_generator(self):
        fake_conn = MagicMock()
        fake_conn.__enter__.return_value.execute.return_value.fetchall.return_value = []
        with patch.object(main, "conn", return_value=fake_conn), \
             patch.object(main, "aether_generate", return_value="[]") as generate:
            main.store_memories("I really enjoy playing football on weekends", "guest-x")
        generate.assert_called_once()

    def test_tiny_messages_skip_memory_model_call(self):
        with patch.object(main, "aether_generate") as generate, \
             patch.object(main, "conn", side_effect=AssertionError("must not touch DB")):
            main.store_memories("yoo", "guest-x")
        generate.assert_not_called()

    def test_voice_transcription_uses_groq_whisper_endpoint(self):
        captured = {}
        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["body"] = request.data
            captured["headers"] = dict(request.header_items())
            return FakeResp({"text": "hello there"})
        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            text = main.groq_transcribe(b"fake-audio", "audio/webm")
        self.assertEqual(text, "hello there")
        self.assertEqual(captured["url"], "https://api.groq.com/openai/v1/audio/transcriptions")
        self.assertIn(b"whisper-large-v3-turbo", captured["body"])
        self.assertIn(b"recording.webm", captured["body"])
        self.assertIn("Bearer groq-test-key", captured["headers"].get("Authorization", ""))


class AIErrorCodeTests(unittest.TestCase):
    def test_quota_key_network_and_unknown_errors(self):
        self.assertEqual(main._ai_error_code(RuntimeError("Groq HTTP 429: rate limit")), "groq-quota")
        self.assertEqual(main._ai_error_code(RuntimeError("Groq HTTP 401: invalid API key")), "groq-key")
        self.assertEqual(main._ai_error_code(RuntimeError("Groq connection timed out")), "network")
        self.assertEqual(main._ai_error_code(RuntimeError("unexpected")), "ai-unavailable")
        self.assertIn("resets automatically", main._friendly_reply_suffix("groq-quota"))
        self.assertIn("credentials", main._friendly_reply_suffix("groq-key"))


if __name__ == "__main__":
    unittest.main()
