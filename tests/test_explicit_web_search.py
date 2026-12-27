import unittest
from unittest.mock import patch

import main


class UnifiedWebSearchRoutingTests(unittest.TestCase):
    def test_explicit_request_overrides_off_and_uses_router_query(self):
        with patch.object(main, "_route_web_search", return_value=(True, "latest Real Madrid transfer news")) as router:
            enabled, query = main._web_search_decision([], "Search on web: tell me the latest Real Madrid news", False)
        self.assertTrue(enabled)
        self.assertEqual(query, "latest Real Madrid transfer news")
        router.assert_called_once()

    def test_manual_on_uses_same_focused_router_query(self):
        with patch.object(main, "_route_web_search", return_value=(True, "current AI model releases")) as router:
            enabled, query = main._web_search_decision([], "What are the newest AI model releases?", True)
        self.assertTrue(enabled)
        self.assertEqual(query, "current AI model releases")
        router.assert_called_once()

    def test_manual_on_still_searches_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Explain photosynthesis", True)
        self.assertTrue(enabled)
        self.assertEqual(query, "Explain photosynthesis")

    def test_explicit_request_falls_back_to_cleaned_prompt_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Please search the internet for current AI news", False)
        self.assertTrue(enabled)
        self.assertEqual(query, "Please  for current AI news")

    def test_normal_message_respects_disabled_toggle_without_router_call(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")) as router:
            enabled, query = main._web_search_decision([], "Hello AETHER", False)
        self.assertFalse(enabled)
        self.assertEqual(query, "")
        router.assert_not_called()

    def test_automatic_mode_keeps_router_decision(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Tell me about photosynthesis", None)
        self.assertFalse(enabled)
        self.assertEqual(query, "")


if __name__ == "__main__":
    unittest.main()
