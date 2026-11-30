import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "main.py"


def load_title_normalizer():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_normalize_chat_title"]
    namespace = {}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["_normalize_chat_title"]


class ChatTitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.normalize = staticmethod(load_title_normalizer())

    def test_collapses_whitespace(self):
        self.assertEqual(self.normalize("  Project   notes  "), "Project notes")

    def test_rejects_empty_title(self):
        with self.assertRaisesRegex(ValueError, "cannot be empty"):
            self.normalize("   ")

    def test_limits_title_length(self):
        self.assertEqual(len(self.normalize("x" * 120)), 80)


if __name__ == "__main__":
    unittest.main()
