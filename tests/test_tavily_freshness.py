import unittest

import main


class TavilyFreshnessTests(unittest.TestCase):
    def test_latest_news_uses_recent_news_window(self):
        options = main._tavily_search_profile("latest Real Madrid transfer news")
        self.assertEqual(options["topic"], "news")
        self.assertEqual(options["search_depth"], "advanced")
        self.assertEqual(options["time_range"], "month")
        self.assertTrue(options["include_published_date"])
        self.assertFalse(options["filter_by_published_date"])

    def test_today_query_uses_day_window(self):
        options = main._tavily_search_profile("What happened in football today?")
        self.assertEqual(options["time_range"], "day")

    def test_live_data_refreshes_without_publish_date_filter(self):
        options = main._tavily_search_profile("current weather in Kolkata")
        self.assertEqual(options["max_age_hours"], 0)
        self.assertNotIn("time_range", options)
        self.assertFalse(options["filter_by_published_date"])

    def test_evergreen_question_is_not_date_filtered(self):
        options = main._tavily_search_profile("Explain how photosynthesis works")
        self.assertEqual(options["topic"], "general")
        self.assertEqual(options["search_depth"], "basic")
        self.assertNotIn("time_range", options)
        self.assertNotIn("max_age_hours", options)

    def test_release_date_queries_use_advanced_search_without_recent_date_filter(self):
        options = main._tavily_search_profile("When was GTA 6 released? official release date")
        self.assertEqual(options["search_depth"], "advanced")
        self.assertNotIn("time_range", options)
        self.assertFalse(options["filter_by_published_date"])

    def test_context_exposes_published_dates(self):
        context = main._tavily_context([{
            "title": "A recent report",
            "url": "https://example.com/report",
            "content": "Report summary",
            "published_date": "2026-12-27",
        }])
        self.assertIn("published/updated: 2026-12-27", context)
        self.assertIn("Do not describe an item as recent", context)


if __name__ == "__main__":
    unittest.main()
