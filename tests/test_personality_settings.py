import ast
import os
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "main.py"


def load_personality_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    names = {"_default_personality_settings", "_aether_personality_prompt"}
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {
        "os": os,
        "PERSONALITY_OPTIONS": {
            "tone": {"balanced", "casual", "focused"},
            "warmth": {"warm", "neutral", "friendly"},
            "humor": {"light", "off"},
            "response_length": {"balanced", "short", "detailed"},
        },
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


class PersonalitySettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_personality_helpers()

    def test_default_settings_are_safe_and_complete(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = self.helpers["_default_personality_settings"]()
        self.assertEqual(settings, {
            "tone": "balanced",
            "warmth": "warm",
            "humor": "light",
            "response_length": "balanced",
        })

    def test_invalid_environment_values_fall_back(self):
        values = {
            "AETHER_TONE": "unexpected",
            "AETHER_WARMTH": "unexpected",
            "AETHER_HUMOR": "unexpected",
            "AETHER_RESPONSE_LENGTH": "unexpected",
        }
        with patch.dict(os.environ, values, clear=True):
            settings = self.helpers["_default_personality_settings"]()
        self.assertEqual(settings, {
            "tone": "balanced",
            "warmth": "warm",
            "humor": "light",
            "response_length": "balanced",
        })

    def test_each_setting_changes_the_prompt(self):
        settings = {
            "tone": "focused",
            "warmth": "neutral",
            "humor": "off",
            "response_length": "short",
        }
        prompt = self.helpers["_aether_personality_prompt"](settings)
        for phrase in ("clear and focused", "polite and neutral",
                       "avoid jokes unless the user starts joking",
                       "concise answers by default"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, prompt)

    def test_prompt_keeps_core_aether_behavior(self):
        prompt = self.helpers["_aether_personality_prompt"]().lower()
        for phrase in ("don't pretend to be human", "only when relevant",
                       "don't force a question", "celebrate wins"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, prompt)


if __name__ == "__main__":
    unittest.main()
