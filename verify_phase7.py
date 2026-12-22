"""Exercise memory transitions without loading the model or contacting MySQL."""
import unittest
from unittest.mock import patch

from conversation import Conversation
from retail_query import END, FIRST


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.model = self.enterContext(patch("retail_query.classify", return_value="net sales"))
        self.report = self.enterContext(patch("conversation.answer_request", return_value="result"))
        self.session = Conversation()
        self.session.reply("Show top 5 countries by net revenue in 2011")

    def test_country_changes_reuse_prediction(self):
        self.session.reply("Exclude the UK")
        self.assertTrue(self.session.current.exclude)
        self.assertEqual(self.session.current.limit, 5)
        self.session.reply("Now show Germany's monthly performance")
        self.assertIsNone(self.session.current.limit)
        self.assertFalse(self.session.current.exclude)
        self.session.reply("What about France?")
        report = self.session.current
        self.assertEqual((report.group, report.country, report.start.year), ("month", "France", 2011))
        self.model.assert_called_once()

    def test_dates_and_metric(self):
        self.session.reply("From October to November 2011")
        self.session.reply("Use orders")
        report = self.session.current
        self.assertEqual((report.metric, report.start.month, report.end.month), ("orders", 10, 12))
        self.assertEqual(report.limit, 5)
        self.assertEqual(self.model.call_count, 2)

    def test_failures(self):
        saved = self.session.current
        with self.assertRaises(ValueError):
            self.session.reply("What about Atlantis?")
        self.report.side_effect = RuntimeError("query failed")
        with self.assertRaises(RuntimeError):
            self.session.reply("Exclude the UK")
        self.assertIs(self.session.current, saved)

    def test_reset_and_isolation(self):
        self.assertIsNone(Conversation().current)
        self.session.reply("/reset")
        self.assertEqual(self.session.reply("/context"), "No active report.")
        with self.assertRaises(ValueError):
            self.session.reply("What about France?")
        self.report.assert_called_once()

    def test_new_question(self):
        self.session.reply("Exclude the UK")
        self.session.reply("Show total orders")
        report = self.session.current
        self.assertEqual((report.start, report.end, report.country, report.limit), (FIRST, END, None, None))

    def test_clarification(self):
        self.session.reply("Show me the top five countries by revenue in 2011")
        self.report.assert_called_once()
        self.session.reply("gross")
        self.assertEqual(self.session.current.metric, "gross sales")
        self.assertEqual(self.session.current.limit, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
