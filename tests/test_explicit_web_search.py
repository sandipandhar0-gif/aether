import unittest
from unittest.mock import patch

import main


class UnifiedWebSearchRoutingTests(unittest.TestCase):
    def test_legacy_off_setting_means_smart_auto_and_calls_router(self):
        with patch.object(main, "_route_web_search", return_value=(True, "latest Real Madrid transfer news")) as router:
            enabled, query = main._web_search_decision([], "Any transfer updates?", False)
        self.assertTrue(enabled)
        self.assertEqual(query, "latest Real Madrid transfer news")
        router.assert_called_once()

    def test_auto_mode_keeps_router_decision(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")) as router:
            enabled, query = main._web_search_decision([], "Tell me about photosynthesis", None)
        self.assertFalse(enabled)
        self.assertEqual(query, "")
        router.assert_called_once()

    def test_legacy_off_skips_router_for_simple_greeting_fast_path(self):
        with patch.object(main, "_route_web_search",
                          side_effect=AssertionError("simple greeting must use fast path")):
            enabled, query = main._web_search_decision([], "Hello AETHER", False)
        self.assertFalse(enabled)
        self.assertEqual(query, "")

    def test_release_date_is_searched_even_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")) as router:
            enabled, query = main._web_search_decision([], "When GTA 6 released?", False)
        self.assertTrue(enabled)
        self.assertEqual(query, "When GTA 6 released")
        router.assert_called_once()

    def test_current_availability_is_searched_even_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Is the new game available yet?", None)
        self.assertTrue(enabled)
        self.assertIn("new game", query)

    def test_manual_on_still_searches_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Explain photosynthesis", True)
        self.assertTrue(enabled)
        self.assertEqual(query, "Explain photosynthesis")

    def test_explicit_request_falls_back_to_cleaned_prompt_if_router_says_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Please search the internet for current AI news", False)
        self.assertTrue(enabled)
        self.assertEqual(query, "current AI news")

    def test_router_query_is_shared_for_auto_and_always_on(self):
        expected = "current AI model releases"
        for setting in (False, None, True):
            with self.subTest(setting=setting):
                with patch.object(main, "_route_web_search", return_value=(True, expected)):
                    enabled, query = main._web_search_decision([], "What are the newest AI model releases?", setting)
                self.assertTrue(enabled)
                self.assertEqual(query, expected)


if __name__ == "__main__":
    unittest.main()
