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
        self.router_model = main.OPENROUTER_MODEL
        self.vision_model = main.OPENROUTER_VISION_MODEL
        self.transcription_model = main.OPENROUTER_TRANSCRIPTION_MODEL
        self.gnani_key = main.GNANI_API_KEY
        self.gnani_model = main.GNANI_MODEL
        self.gnani_stt_model = main.GNANI_STT_MODEL
        main.GROQ_API_KEY = "groq-test-key"
        main.OPENROUTER_API_KEY = ""
        main.GNANI_API_KEY = ""
        main.OPENROUTER_MODEL = "openrouter/free"
        main.OPENROUTER_VISION_MODEL = "vision-test-model"
        main.OPENROUTER_TRANSCRIPTION_MODEL = "openai/whisper-large-v3"

    def tearDown(self):
        main.GROQ_API_KEY = self.groq_key
        main.OPENROUTER_API_KEY = self.router_key
        main.OPENROUTER_MODEL = self.router_model
        main.OPENROUTER_VISION_MODEL = self.vision_model
        main.OPENROUTER_TRANSCRIPTION_MODEL = self.transcription_model
        main.GNANI_API_KEY = self.gnani_key
        main.GNANI_MODEL = self.gnani_model
        main.GNANI_STT_MODEL = self.gnani_stt_model

    def test_messages_convert_legacy_history_roles(self):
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
        self.assertEqual(call.call_args.args[2], "openrouter/free")

    def test_transient_network_failure_uses_openrouter(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[RuntimeError("Groq connection timed out"), "backup answer"]) as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(answer, "backup answer")
        self.assertEqual(call.call_count, 2)

    def test_stream_rate_limit_code_uses_openrouter_before_any_output(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[RuntimeError("Groq stream error: rate_limit_exceeded"), "backup answer"]) as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(answer, "backup answer")
        self.assertEqual(call.call_count, 2)
        self.assertEqual(call.call_args.args[0], "https://openrouter.ai/api/v1")

    def test_stream_error_after_partial_output_does_not_replay_on_openrouter(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        def partial_then_error(*args, **kwargs):
            main._STREAM_OUTPUT_STARTED.set(True)
            raise RuntimeError("Groq HTTP 429: rate limit")
        with patch.object(main, "_provider_chat_completion", side_effect=partial_then_error) as call:
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        call.assert_called_once()

    def test_auth_failure_does_not_trigger_fallback(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=RuntimeError("Groq HTTP 401: invalid key")) as call:
            with self.assertRaises(RuntimeError):
                main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        call.assert_called_once()

    def test_missing_groq_key_uses_openrouter_if_configured(self):
        main.GROQ_API_KEY = ""
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion", return_value="backup answer") as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "hi"}]}])
        self.assertEqual(answer, "backup answer")
        self.assertEqual(call.call_args.args[0], "https://openrouter.ai/api/v1")

    def test_image_understanding_uses_vision_capable_openrouter_model_on_groq_limit(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        image = {"role": "user", "parts": [{"image_url": "data:image/png;base64,AAAA"}]}
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[RuntimeError("Groq HTTP 429: rate limit"), "image understood"]) as call:
            answer = main.aether_generate([image])
        self.assertEqual(answer, "image understood")
        self.assertEqual(call.call_args.args[2], "vision-test-model")

    def test_openrouter_empty_fallback_retries_once_with_larger_budget(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[
                              RuntimeError("Groq HTTP 429: rate limit"),
                              RuntimeError("OpenRouter returned an empty response"),
                              "backup answer",
                          ]) as call:
            answer = main.aether_generate(
                [{"role": "user", "parts": [{"text": "hi"}]}],
                max_output_tokens=120,
            )
        self.assertEqual(answer, "backup answer")
        self.assertEqual(call.call_count, 3)
        self.assertEqual(call.call_args.args[0], "https://openrouter.ai/api/v1")
        self.assertEqual(call.call_args.args[5], 400)

    def test_openrouter_http_200_error_envelope_is_not_accepted_as_answer(self):
        response = FakeResp({"error": {"code": 503, "message": "provider unavailable"}})
        with patch.object(main.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "provider unavailable"):
                main._provider_chat_completion(
                    "https://openrouter.ai/api/v1", "router-test-key",
                    "openrouter/free", [{"role": "user", "content": "hi"}],
                    0.7, 120, "OpenRouter",
                )

    def test_gnani_is_final_chat_fallback_after_groq_and_openrouter_quotas(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        main.GNANI_API_KEY = "gnani-test-key"
        with patch.object(main, "_provider_chat_completion",
                          side_effect=[
                              RuntimeError("Groq HTTP 429: quota exhausted"),
                              RuntimeError("OpenRouter HTTP 429: quota exhausted"),
                              "Gnani answer",
                          ]) as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "বাংলায় বলো"}]}])
        self.assertEqual(answer, "Gnani answer")
        self.assertEqual(call.call_count, 3)
        self.assertEqual(call.call_args.args[0], "https://api.vachana.ai/v1")
        self.assertEqual(call.call_args.args[2], "evon-v3.5")
        self.assertEqual(call.call_args.args[-1], "Gnani")

    def test_gnani_works_when_it_is_the_only_configured_text_provider(self):
        main.GROQ_API_KEY = ""
        main.OPENROUTER_API_KEY = ""
        main.GNANI_API_KEY = "gnani-test-key"
        with patch.object(main, "_provider_chat_completion", return_value="hello from Gnani") as call:
            answer = main.aether_generate([{"role": "user", "parts": [{"text": "hello"}]}])
        self.assertEqual(answer, "hello from Gnani")
        self.assertEqual(call.call_args.args[0], "https://api.vachana.ai/v1")

    def test_gnani_is_not_used_for_image_understanding(self):
        main.GROQ_API_KEY = ""
        main.OPENROUTER_API_KEY = ""
        main.GNANI_API_KEY = "gnani-test-key"
        with self.assertRaisesRegex(RuntimeError, "text only"):
            main._groq_or_openrouter_chat(
                "vision-model",
                [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]}],
                0.7, 100, has_images=True,
            )

    def test_gnani_prisma_is_final_voice_transcription_fallback(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        main.GNANI_API_KEY = "gnani-test-key"
        captured = []
        import io
        import urllib.error
        def fake_urlopen(request, timeout=None):
            captured.append(request)
            if len(captured) < 3:
                provider = "Groq" if len(captured) == 1 else "OpenRouter"
                raise urllib.error.HTTPError(
                    request.full_url, 429, "rate limit", {},
                    io.BytesIO(json.dumps({"error": {"message": "quota exhausted"}}).encode())
                )
            return FakeResp({"success": True, "transcript": "আমি ভালো আছি"})
        converted = MagicMock(stdout=b"converted-wav")
        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen), \
             patch.object(main.subprocess, "run", return_value=converted) as ffmpeg:
            transcript = main.groq_transcribe(b"fake-audio", "audio/webm;codecs=opus")
        self.assertEqual(transcript, "আমি ভালো আছি")
        self.assertEqual(captured[2].full_url, "https://api.vachana.ai/stt/v3")
        headers = dict(captured[2].header_items())
        self.assertEqual(headers.get("X-api-key-id"), "gnani-test-key")
        self.assertIn(b"audio_file", captured[2].data)
        self.assertIn(b"prisma-v3.0", captured[2].data)
        self.assertIn(b"indic-auto", captured[2].data)
        self.assertIn(b"audio/wav", captured[2].data)
        self.assertIn(b"converted-wav", captured[2].data)
        ffmpeg.assert_called_once()

    def test_missing_both_provider_keys_fails_clearly(self):
        main.GROQ_API_KEY = ""
        main.OPENROUTER_API_KEY = ""
        main.GNANI_API_KEY = ""
        with self.assertRaisesRegex(RuntimeError, "all missing"):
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

    def test_voice_transcription_fails_over_to_openrouter_whisper_on_groq_429(self):
        main.OPENROUTER_API_KEY = "router-test-key"
        captured = []
        import io
        import urllib.error
        def fake_urlopen(request, timeout=None):
            captured.append(request)
            if len(captured) == 1:
                raise urllib.error.HTTPError(request.full_url,429,"rate limit",{},io.BytesIO(b'{"error":{"message":"quota exhausted"}}'))
            return FakeResp({"text": "backup transcript"})
        with patch.object(main.urllib.request, "urlopen", side_effect=fake_urlopen):
            transcript = main.groq_transcribe(b"fake-audio", "audio/webm")
        self.assertEqual(transcript, "backup transcript")
        self.assertEqual(captured[1].full_url, "https://openrouter.ai/api/v1/audio/transcriptions")
        self.assertIn(b"openai/whisper-large-v3", captured[1].data)
        self.assertIn("Bearer router-test-key", dict(captured[1].header_items()).get("Authorization", ""))


class AIErrorCodeTests(unittest.TestCase):
    def test_quota_key_network_and_unknown_errors(self):
        self.assertEqual(main._ai_error_code(RuntimeError("Groq HTTP 429: rate limit")), "groq-quota")
        self.assertEqual(main._ai_error_code(RuntimeError("Groq HTTP 401: invalid API key")), "groq-key")
        self.assertEqual(main._ai_error_code(RuntimeError("Groq connection timed out")), "network")
        self.assertEqual(main._ai_error_code(RuntimeError("unexpected")), "ai-unavailable")
        self.assertIn("resets automatically", main._friendly_reply_suffix("groq-quota"))
        self.assertIn("credentials", main._friendly_reply_suffix("groq-key"))



class ConversationStyleTests(unittest.TestCase):
    def test_personality_prompt_defines_professional_language_and_banglish(self):
        prompt = main._aether_personality_prompt()
        self.assertIn("multilingual conversation across the languages", prompt)
        self.assertIn("same clarity, accuracy, nuance, and conversational quality", prompt)
        self.assertIn("correct grammar, idiomatic phrasing, natural word choice", prompt)
        self.assertIn("Bengali vocabulary and Bengali grammar using Latin letters", prompt)
        self.assertIn("not Hindi/Hinglish", prompt)
        self.assertIn("explicit language or script request overrides automatic detection", prompt)
        self.assertIn("ask a brief clarification instead of guessing", prompt)

    def test_casual_statement_skips_extra_search_router_call(self):
        with patch.object(main, "_route_web_search",
                          side_effect=AssertionError("casual chat must not call router")):
            enabled, query = main._web_search_decision(
                [], "I had a really nice day today", None
            )
        self.assertFalse(enabled)
        self.assertEqual(query, "")

    def test_substantive_question_still_uses_search_router(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")) as route:
            enabled, query = main._web_search_decision(
                [], "Can you explain how a graphics card works?", None
            )
        route.assert_called_once()
        self.assertFalse(enabled)
        self.assertEqual(query, "")


if __name__ == "__main__":
    unittest.main()
