"""Tests for AETHER's provider-independent multilingual brain foundation."""
import unittest
import unicodedata

from aether_brain.core.engine import (
    BrainEngine, BrainRequest, Message, ModelNotReadyError,
)
from aether_brain.language.tokenizer import token_count, tokenize
from aether_brain.language.languages import (
    SUPPORTED_LANGUAGES, get_language_profile,
)
from aether_brain.personality import PersonaProfile


class EchoTestBackend:
    name = "test-local-backend"

    def generate(self, messages):
        return "Local test response"


class EmptyTestBackend:
    name = "empty-test-backend"

    def generate(self, messages):
        return "  "


class InvalidNameBackend:
    name = "  "

    def generate(self, messages):
        return "response"


class IndependentBrainTests(unittest.TestCase):
    def test_tokenizer_preserves_bengali_words_and_marks(self):
        self.assertEqual(tokenize("আমি বাংলায় কথা বলি।"),
                         ["আমি", "বাংলায়", "কথা", "বলি", "।"])

    def test_tokenizer_handles_mixed_scripts_and_punctuation(self):
        self.assertEqual(tokenize("Hello, আমি AETHER!"),
                         ["Hello", ",", "আমি", "AETHER", "!"])

    def test_tokenizer_normalizes_canonically_equivalent_text(self):
        self.assertEqual(tokenize("cafe\u0301"), ["café"])

    def test_tokenizer_preserves_devanagari_combining_marks(self):
        self.assertEqual(tokenize("हिन्दी भाषा"), ["हिन्दी", "भाषा"])

    def test_tokenizer_preserves_samples_for_all_25_target_languages(self):
        samples = {
            "en": "Hello AETHER",
            "bn": "আমি ভালো আছি",
            "hi": "मैं ठीक हूँ",
            "ur": "میں ٹھیک ہوں",
            "ta": "நான் நலம்",
            "te": "నేను బాగున్నాను",
            "mr": "मी ठीक आहे",
            "gu": "હું ઠીક છું",
            "pa": "ਮੈਂ ਠੀਕ ਹਾਂ",
            "kn": "ನಾನು ಚೆನ್ನಾಗಿದ್ದೇನೆ",
            "ml": "എനിക്ക് സുഖമാണ്",
            "or": "ମୁଁ ଭଲ ଅଛି",
            "as": "মই ভালে আছোঁ",
            "ne": "म ठिक छु",
            "si": "මම හොඳින්",
            "es": "Hola mundo",
            "fr": "Bonjour monde",
            "de": "Hallo Welt",
            "pt": "Olá mundo",
            "ar": "مرحبا بالعالم",
            "ja": "こんにちは世界",
            "ko": "안녕하세요 세계",
            "zh": "你好世界",
            "ru": "Привет мир",
            "id": "Halo dunia",
        }
        self.assertEqual(set(samples), set(SUPPORTED_LANGUAGES))
        for code, sample in samples.items():
            with self.subTest(language=code):
                expected = "".join(
                    char for char in unicodedata.normalize("NFC", sample)
                    if not char.isspace()
                )
                self.assertEqual("".join(tokenize(sample)), expected)

    def test_tokenizer_preserves_romanized_and_code_mixed_text(self):
        for sample in ("Ami bhalo achi", "Main theek hoon", "Ami am fine"):
            with self.subTest(sample=sample):
                self.assertEqual("".join(tokenize(sample)), sample.replace(" ", ""))

    def test_tokenizer_handles_empty_and_whitespace(self):
        self.assertEqual(tokenize("  \n\t "), [])
        self.assertEqual(token_count("AETHER is starting."), 4)

    def test_tokenizer_rejects_non_string(self):
        with self.assertRaises(TypeError):
            tokenize(None)

    def test_supported_language_catalog_has_at_least_25_languages(self):
        self.assertGreaterEqual(len(SUPPORTED_LANGUAGES), 25)
        self.assertEqual(get_language_profile("bn").name, "Bengali")
        self.assertEqual(get_language_profile("zh-Hans").script, "Hans/Hant")
        self.assertIsNone(get_language_profile("xx"))

    def test_catalog_contains_all_initial_target_codes(self):
        expected = {
            "en", "bn", "hi", "ur", "ta", "te", "mr", "gu", "pa", "kn",
            "ml", "or", "as", "ne", "si", "es", "fr", "de", "pt", "ar",
            "ja", "ko", "zh", "ru", "id",
        }
        self.assertTrue(expected.issubset(SUPPORTED_LANGUAGES.keys()))

    def test_message_rejects_unknown_or_non_string_role(self):
        for role in ("human", None, [], 42):
            with self.subTest(role=role):
                with self.assertRaises(ValueError):
                    Message(role, "hello")

    def test_message_rejects_non_string_content(self):
        with self.assertRaises(ValueError):
            Message("user", 42)

    def test_request_requires_user_as_last_message(self):
        with self.assertRaises(ValueError):
            BrainRequest([Message("assistant", "hello")])

    def test_request_rejects_non_message_items(self):
        with self.assertRaises(TypeError):
            BrainRequest(["hello"])

    def test_request_copies_and_freezes_messages_and_metadata(self):
        metadata = {"source": "unit-test"}
        messages = [Message("user", "Hi")]
        request = BrainRequest(messages, metadata=metadata)
        messages.clear()
        metadata["source"] = "changed"
        self.assertEqual(len(request.messages), 1)
        self.assertEqual(request.metadata["source"], "unit-test")
        with self.assertRaises(TypeError):
            request.metadata["new"] = "value"

    def test_engine_does_not_fake_answer_without_local_model(self):
        engine = BrainEngine()
        self.assertFalse(engine.is_ready)
        with self.assertRaises(ModelNotReadyError):
            engine.generate(BrainRequest([Message("user", "Hello AETHER")]))

    def test_engine_uses_only_injected_local_backend(self):
        engine = BrainEngine(EchoTestBackend())
        response = engine.generate(BrainRequest([Message("user", "Hi")]))
        self.assertEqual(response.text, "Local test response")
        self.assertEqual(response.backend, "test-local-backend")
        self.assertEqual(response.input_token_count, 1)

    def test_engine_rejects_empty_backend_response(self):
        with self.assertRaises(RuntimeError):
            BrainEngine(EmptyTestBackend()).generate(
                BrainRequest([Message("user", "Hi")])
            )

    def test_engine_rejects_invalid_backend_name(self):
        with self.assertRaises(RuntimeError):
            BrainEngine(InvalidNameBackend()).generate(
                BrainRequest([Message("user", "Hi")])
            )

    def test_engine_rejects_invalid_request_object(self):
        with self.assertRaises(TypeError):
            BrainEngine(EchoTestBackend()).generate("not a request")

    def test_personality_is_separate_from_model(self):
        persona = PersonaProfile()
        self.assertEqual(persona.name, "AETHER")
        self.assertIn("requested language", persona.language_policy)


if __name__ == "__main__":
    unittest.main()
