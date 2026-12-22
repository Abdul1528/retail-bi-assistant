"""Phase 4 checks for the original retail snapshot."""
from unittest import TestCase, main
from unittest.mock import patch

from retail_query import answer_question, build_sql, parse


class QueryChecks(TestCase):
    @patch("retail_query.classify", return_value="orders")
    def test_explicit_metric_and_dates(self, model):
        request = parse("Top five countries by net revenue between January and June 2011, excluding the UK")
        self.assertEqual(request.metric, "net sales")
        self.assertEqual(request.prediction, "orders")
        sql = build_sql(request)
        self.assertIn("InvoiceDate < '2011-07-01'", sql)
        self.assertIn("Country <> 'United Kingdom'", sql)
        self.assertTrue(sql.endswith("LIMIT 5"))

    @patch("retail_query.classify", return_value="orders")
    def test_cross_year(self, model):
        sql = build_sql(parse("Monthly orders from December 2010 through February 2011"))
        self.assertIn("COUNT(DISTINCT InvoiceNo)", sql)
        self.assertIn("2011-03-01", sql)

    @patch("retail_query.classify", return_value="gross sales")
    def test_partial_month(self, model):
        sql = build_sql(parse("Gross sales in December 2011"))
        self.assertIn("2011-12-10", sql)

    @patch("retail_query.classify", return_value="clarify")
    def test_refuse_unclear_or_unsupported(self, model):
        for question in ("Show sales", "Profit in France", "How are sales doing?",
                         "Top 26 markets by orders", "Net revenue in Spain and France",
                         "Gross sales in May 2012", "Orders from May to January 2011",
                         "Net sales in unknown", "Orders; SELECT 1", "Count the invoices"):
            with self.subTest(question=question), self.assertRaises(ValueError):
                parse(question)

    def test_live_ranking(self):
        result = answer_question("Show me the top five countries by net revenue between January and June 2011, excluding the United Kingdom.")
        rows = result.split("SQL")[0].strip().splitlines()[-5:]
        self.assertEqual([row.split() for row in rows], [
            ["Netherlands", "130,965.29"], ["EIRE", "95,645.95"],
            ["Germany", "90,132.18"], ["Australia", "79,827.15"], ["France", "78,160.04"]])

    def test_live_months(self):
        result = answer_question("Show monthly net sales in Germany from October to November 2011")
        self.assertIn("30,604.27", result)
        self.assertIn("25,987.01", result)

    def test_live_paraphrase(self):
        self.assertIn("19960", answer_question("How many orders did we receive?"))


if __name__ == "__main__":
    main(verbosity=2)

