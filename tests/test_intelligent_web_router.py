import unittest
from unittest.mock import patch

import main


class IntelligentWebRouterTests(unittest.TestCase):
    @patch("main._provider_chat_completion", return_value='{"decision":"SEARCH","query":"latest Real Madrid transfer updates"}')
    def test_router_searches_and_returns_a_targeted_query(self, provider):
        contents = [
            {"role": "user", "parts": [{"text": "Let's talk about Real Madrid."}]},
            {"role": "model", "parts": [{"text": "Sure, what would you like to know?"}]},
            {"role": "user", "parts": [{"text": "Any transfer updates?"}]},
        ]
        should_search, query = main._route_web_search(contents, "Any transfer updates?")
        self.assertTrue(should_search)
        self.assertEqual(query, "latest Real Madrid transfer updates")
        prompt = provider.call_args.args[3][1]["content"]
        self.assertIn("Let's talk about Real Madrid.", prompt)

    @patch("main._provider_chat_completion", return_value='{"decision":"THINK","query":""}')
    def test_router_keeps_casual_and_stable_questions_off_the_web(self, provider):
        should_search, query = main._route_web_search(
            [{"role": "user", "parts": [{"text": "What is photosynthesis?"}]}],
            "What is photosynthesis?",
        )
        self.assertFalse(should_search)
        self.assertEqual(query, "")
        provider.assert_called_once()

    @patch("main._should_search_web", return_value=True)
    @patch("main._provider_chat_completion", side_effect=RuntimeError("temporary Groq outage"))
    def test_router_uses_conservative_fallback_if_classifier_fails(self, provider, fallback):
        should_search, query = main._route_web_search([], "Who won today's match?")
        self.assertTrue(should_search)
        self.assertEqual(query, "Who won today's match?")
        fallback.assert_called_once_with("Who won today's match?")

    @patch("main._provider_chat_completion")
    def test_empty_message_does_not_call_classifier(self, provider):
        self.assertEqual(main._route_web_search([], "   "), (False, ""))
        provider.assert_not_called()

    def test_stream_status_is_forwarded_to_active_stream(self):
        events = []
        token = main._STREAM_SINK.set(events.append)
        try:
            main._emit_stream_status("searching")
        finally:
            main._STREAM_SINK.reset(token)
        self.assertEqual(events, [{"status": "searching"}])


if __name__ == "__main__":
    unittest.main()
