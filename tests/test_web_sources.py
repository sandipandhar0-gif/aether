import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "main.py"

try:
    from pydantic import BaseModel, Field, ValidationError
except ImportError:  # allow running without installed deps; tests skip instead
    BaseModel = Field = ValidationError = None


def load_model(name):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    models = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name]
    namespace = {"BaseModel": BaseModel, "Field": Field}
    exec(compile(ast.Module(body=models, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace[name]


@unittest.skipIf(BaseModel is None, "pydantic not installed")
class WebSearchFlagTests(unittest.TestCase):
    """The chat payload carries a tri-state web_search toggle."""

    @classmethod
    def setUpClass(cls):
        cls.Msg = staticmethod(load_model("Msg"))
        cls.RegenerateMsg = staticmethod(load_model("RegenerateMsg"))

    def test_defaults_to_auto(self):
        self.assertIsNone(self.Msg(content="hello", chat_id="chat-1").web_search)

    def test_accepts_forced_values(self):
        self.assertIs(self.Msg(content="hi", chat_id="c", web_search=True).web_search, True)
        self.assertIs(self.Msg(content="hi", chat_id="c", web_search=False).web_search, False)

    def test_rejects_garbage(self):
        with self.assertRaises(ValidationError):
            self.Msg(content="hi", chat_id="c", web_search="definitely")

    def test_still_caps_content(self):
        with self.assertRaises(ValidationError):
            self.Msg(content="x" * 9000, chat_id="c", web_search=True)

    def test_regenerate_defaults_to_auto(self):
        self.assertIsNone(self.RegenerateMsg(chat_id="chat-1").web_search)

    def test_regenerate_accepts_forced_values(self):
        self.assertIs(self.RegenerateMsg(chat_id="c", web_search=True).web_search, True)
        self.assertIs(self.RegenerateMsg(chat_id="c", web_search=False).web_search, False)

    def test_regenerate_rejects_garbage(self):
        with self.assertRaises(ValidationError):
            self.RegenerateMsg(chat_id="c", web_search="sometimes")


if __name__ == "__main__":
    unittest.main()
