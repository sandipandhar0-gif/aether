import ast
import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "main.py"

def load_search_detector():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_should_search_web")
    isolated = ast.Module(body=[function], type_ignores=[])
    namespace = {"re": re}
    exec(compile(isolated, str(SOURCE), "exec"), namespace)
    return namespace["_should_search_web"]

class WebSearchDetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detect = staticmethod(load_search_detector())

    def test_explicit_search_requests(self):
        for message in ("search the web for NASA", "look up online new laptop reviews", "Google current Champions League standings", "check online weather"):
            with self.subTest(message=message):
                self.assertTrue(self.detect(message))

    def test_fresh_information_triggers_search(self):
        for message in ("latest football news", "what is the score today", "current price of gold", "who won yesterday", "weather this week", "trending games currently", "what happened today", "what's happening today"):
            with self.subTest(message=message):
                self.assertTrue(self.detect(message))

    def test_regular_conversation_does_not_trigger_search(self):
        for message in ("I am tired today", "tell me a joke", "what is photosynthesis", "I like football", "help me plan my study", "today was a long day"):
            with self.subTest(message=message):
                self.assertFalse(self.detect(message))

if __name__ == "__main__":
    unittest.main()
