import unittest
from unittest.mock import patch

import main


class ExplicitWebSearchTests(unittest.TestCase):
    def test_search_on_web_overrides_disabled_toggle_and_router_think(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Search on web: latest Real Madrid news", False)
        self.assertTrue(enabled)
        self.assertIn("latest Real Madrid news", query)
        self.assertNotIn("Search on web", query)

    def test_search_the_internet_is_explicit(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Please search the internet for current AI news", False)
        self.assertTrue(enabled)
        self.assertIn("current AI news", query)

    def test_normal_message_respects_disabled_toggle(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Hello AETHER", False)
        self.assertFalse(enabled)
        self.assertEqual(query, "")

    def test_automatic_mode_keeps_router_decision(self):
        with patch.object(main, "_route_web_search", return_value=(False, "")):
            enabled, query = main._web_search_decision([], "Tell me about photosynthesis", None)
        self.assertFalse(enabled)
        self.assertEqual(query, "")

    def test_manual_search_toggle_still_forces_search(self):
        enabled, query = main._web_search_decision([], "Explain photosynthesis", True)
        self.assertTrue(enabled)
        self.assertEqual(query, "Explain photosynthesis")


if __name__ == "__main__":
    unittest.main()
