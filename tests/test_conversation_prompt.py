import ast
import os
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "main.py"

def load_prompt_builder():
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
    isolated = ast.Module(body=functions, type_ignores=[])
    exec(compile(isolated, str(SOURCE), "exec"), namespace)
    return namespace["_aether_personality_prompt"]

class ConversationPromptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build_prompt = staticmethod(load_prompt_builder())

    def test_prompt_encourages_specific_empathy_and_adaptive_tone(self):
        prompt = self.build_prompt().lower()
        for phrase in ("celebrate wins", "respond to frustration", "difficult days", "actual detail", "generic sympathy template"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, prompt)

    def test_prompt_does_not_force_questions_or_advice(self):
        prompt = self.build_prompt().lower()
        self.assertIn("don't force a question", prompt)
        self.assertIn("don't rush into fixing things", prompt)
        self.assertIn("at most one", prompt)

    def test_prompt_preserves_nonhuman_boundaries_and_memory_relevance(self):
        prompt = self.build_prompt().lower()
        self.assertIn("don't pretend to be human", prompt)
        self.assertIn("only when relevant", prompt)

if __name__ == "__main__":
    unittest.main()
