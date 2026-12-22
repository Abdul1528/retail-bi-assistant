"""Run against the original retail snapshot with the local read-only login."""
import subprocess
import unittest
from decimal import Decimal
from unittest.mock import patch

from assistant import mysql_answer
from database import DatabaseError, fetch_report


class RetailChecks(unittest.TestCase):
    def test_totals(self):
        totals = fetch_report("totals").iloc[0]
        self.assertEqual(totals.gross_sales, Decimal("10642110.8040"))
        self.assertEqual(totals.cancellation_value, Decimal("893979.7300"))
        self.assertEqual(totals.net_sales, Decimal("9748131.0740"))

    def test_sales(self):
        sales = fetch_report("sales").iloc[0]
        self.assertEqual(sales.orders, 19960)
        self.assertEqual(sales.customers, 4338)
        self.assertEqual(sales.units, 5572420)
        self.assertEqual(sales.average_order_value, Decimal("533.17"))

    def test_monthly(self):
        months = fetch_report("monthly")
        self.assertEqual(len(months), 13)
        self.assertEqual(months.month.iloc[-1], "2011-12")
        self.assertEqual(months.net_sales.sum(), Decimal("9748131.0740"))

    def test_germany(self):
        germany = fetch_report("germany")
        self.assertEqual(germany.orders.tolist(), [58, 68])
        self.assertEqual(germany.net_sales.tolist(), [Decimal("30604.27"), Decimal("25987.01")])

    def test_ranking(self):
        answer = mysql_answer("Show top 1 countries by net sales")
        self.assertIn("United Kingdom", answer)
        self.assertIn("8,189,252.30", answer)
        self.assertNotIn("Netherlands", answer)

    @patch("database.subprocess.run")
    def test_errors(self, run):
        with self.assertRaises(ValueError):
            mysql_answer("predict next year's sales")
        run.assert_not_called()
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired("mysql", 45),
                        subprocess.CalledProcessError(1, "mysql", stderr=b"Access denied")):
            run.side_effect = failure
            with self.assertRaises(DatabaseError):
                fetch_report("sales")


if __name__ == "__main__":
    unittest.main(verbosity=2)
