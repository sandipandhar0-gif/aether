import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "main.py"
FUNCTIONS = {"_rate_limit", "_check_auth_attempt", "_client_key"}

try:
    from fastapi import HTTPException
    from pydantic import BaseModel, Field, ValidationError
except ImportError:  # allow running without installed deps; tests skip instead
    HTTPException = None
    BaseModel = Field = ValidationError = None


class FakeClock:
    def __init__(self, start=1_000_000.0):
        self.now = start

    def time(self):
        return self.now


class FakeRequest:
    def __init__(self, host):
        self.client = type("Client", (), {"host": host})()


def load_limiter(clock):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS]
    namespace = {
        "time": clock,
        "HTTPException": HTTPException,
        "_RATE_HITS": {},
        "_RATE_LIMIT_MESSAGE": "rate limited",
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


@unittest.skipIf(HTTPException is None, "fastapi not installed")
class RateLimitTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.ns = load_limiter(self.clock)

    def test_blocks_at_limit(self):
        limit = self.ns["_rate_limit"]
        for _ in range(3):
            limit("k", 3, 60)
        with self.assertRaises(HTTPException) as ctx:
            limit("k", 3, 60)
        self.assertEqual(ctx.exception.status_code, 429)

    def test_window_expiry_allows_requests_again(self):
        limit = self.ns["_rate_limit"]
        for _ in range(2):
            limit("k", 2, 60)
        with self.assertRaises(HTTPException):
            limit("k", 2, 60)
        self.clock.now += 61
        limit("k", 2, 60)  # no exception once the window has passed

    def test_auth_per_account_cap_is_scoped(self):
        check = self.ns["_check_auth_attempt"]
        for _ in range(8):
            check(FakeRequest("1.1.1.1"), "login", "alice")
        with self.assertRaises(HTTPException) as ctx:
            check(FakeRequest("1.1.1.1"), "login", "alice")
        self.assertEqual(ctx.exception.status_code, 429)
        # Another IP is not locked out by attempts against the same username.
        check(FakeRequest("2.2.2.2"), "login", "alice")

    def test_auth_per_ip_cap(self):
        check = self.ns["_check_auth_attempt"]
        for i in range(30):
            check(FakeRequest("9.9.9.9"), "login", f"user{i}")
        with self.assertRaises(HTTPException) as ctx:
            check(FakeRequest("9.9.9.9"), "login", "someoneelse")
        self.assertEqual(ctx.exception.status_code, 429)
        check(FakeRequest("8.8.8.8"), "login", "user0")

    def test_hit_table_stays_bounded(self):
        limit = self.ns["_rate_limit"]
        for i in range(5100):
            try:
                limit(f"bulk:{i}", 5, 60)
            except HTTPException:
                pass
        self.assertLessEqual(len(self.ns["_RATE_HITS"]), 5001)

    def test_client_key_handles_missing_client(self):
        self.assertEqual(self.ns["_client_key"](None), "unknown")
        self.assertEqual(self.ns["_client_key"](FakeRequest("1.2.3.4")), "1.2.3.4")


@unittest.skipIf(BaseModel is None, "pydantic not installed")
class InputCapTests(unittest.TestCase):
    """Oversized payloads must be rejected by validation before any DB work."""

    @classmethod
    def setUpClass(cls):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
        wanted = {"Msg", "AuthInput", "RegenerateMsg", "ChatUpdate"}
        models = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name in wanted]
        namespace = {"BaseModel": BaseModel, "Field": Field}
        exec(compile(ast.Module(body=models, type_ignores=[]), str(SOURCE), "exec"), namespace)
        cls.Msg = namespace["Msg"]
        cls.AuthInput = namespace["AuthInput"]
        cls.ChatUpdate = namespace["ChatUpdate"]

    def test_msg_content_capped(self):
        with self.assertRaises(ValidationError):
            self.Msg(content="x" * 9000)

    def test_msg_accepts_normal_content(self):
        msg = self.Msg(content="hello", chat_id="chat-1")
        self.assertEqual(msg.content, "hello")

    def test_auth_fields_capped(self):
        with self.assertRaises(ValidationError):
            self.AuthInput(username="u" * 100, password="password12345")
        with self.assertRaises(ValidationError):
            self.AuthInput(username="alice", password="x" * 200)

    def test_chat_title_capped(self):
        with self.assertRaises(ValidationError):
            self.ChatUpdate(title="t" * 300)


if __name__ == "__main__":
    unittest.main()
