"""Tests for AETHER's provider-independent brain foundation."""

import unittest

from aether_brain.core.engine import (
    BrainEngine,
    BrainRequest,
    LanguageModelBackend,
    Message,
    ModelNotReadyError,
)
from aether_brain.language.tokenizer import token_count, tokenize
from aether_brain.personality import PersonaProfile


class EchoTestBackend:
    name = "test-local-backend"

    def generate(self, messages):
        return "Local test response"


class IndependentBrainTests(unittest.TestCase):
    def test_tokenizer_preserves_bengali_words(self):
        self.assertEqual(tokenize("আমি বাংলায় কথা বলি।"), ["আমি", "বাংলায়", "কথা", "বলি", "।"])

    def test_tokenizer_handles_mixed_scripts_and_punctuation(self):
        self.assertEqual(tokenize("Hello, আমি AETHER!"), ["Hello", ",", "আমি", "AETHER", "!"])

    def test_token_count(self):
        self.assertEqual(token_count("AETHER is starting."), 4)

    def test_message_rejects_unknown_role(self):
        with self.assertRaises(ValueError):
            Message("human", "hello")

    def test_request_requires_user_as_last_message(self):
        with self.assertRaises(ValueError):
            BrainRequest([Message("assistant", "hello")])

    def test_engine_does_not_fake_answer_without_local_model(self):
        engine = BrainEngine()
        self.assertFalse(engine.is_ready)
        request = BrainRequest([Message("user", "Hello AETHER")])
        with self.assertRaises(ModelNotReadyError):
            engine.generate(request)

    def test_engine_uses_only_injected_local_backend(self):
        engine = BrainEngine(EchoTestBackend())
        response = engine.generate(BrainRequest([Message("user", "Hi")]))
        self.assertEqual(response.text, "Local test response")
        self.assertEqual(response.backend, "test-local-backend")
        self.assertEqual(response.input_token_count, 1)

    def test_personality_is_separate_from_model(self):
        persona = PersonaProfile()
        self.assertEqual(persona.name, "AETHER")
        self.assertIn("requested language", persona.language_policy)


if __name__ == "__main__":
    unittest.main()
