from decimal import Decimal
from unittest import TestCase, main
from unittest.mock import patch

import pandas as pd

from insights import analyse, chart
from retail_query import Request, FIRST, END, parse
from report_policy import bound_report, compile_request


class InsightTests(TestCase):
    def monthly(self, months, numbers):
        request = Request("net sales", "month", FIRST, END, None, False, None, "net sales")
        frame = pd.DataFrame({"month": months, "net_sales": list(map(Decimal, numbers))})
        return analyse(request, frame)

    def test_germany(self):
        notes, data = self.monthly(["2011-10", "2011-11", "2011-12"],
                                   ["30604.27", "25987.01", "7804.70"])
        self.assertEqual(data.MoM.tolist(), ["-", "-15.09%", "-"])
        self.assertIn("2011-11", notes[1])

    def test_gaps_and_zero(self):
        _, data = self.monthly(["2011-01", "2011-03", "2011-04", "2011-05"], [2, 0, -3, 4])
        self.assertEqual(data.MoM.tolist(), ["-"] * 4)

    def test_flag(self):
        notes, data = self.monthly(["2011-01", "2011-02"], [100, 125])
        self.assertIn("+25.00%", data.MoM.tolist())
        self.assertIn("25%", " ".join(notes))

    @patch("retail_query.classify", return_value="orders")
    def test_products(self, model):
        request = parse("Top 5 products by orders in Germany")
        sql, columns = bound_report(compile_request(request))
        self.assertEqual(columns, ["product", "orders"])
        self.assertIn("GROUP BY StockCode", sql)
        self.assertIn("GIFT_", sql)
        self.assertTrue(sql.endswith("LIMIT 5"))

    def test_single_value(self):
        request = Request("orders", "total", FIRST, END, None, False, None, "orders")
        frame = pd.DataFrame({"orders": [19960]})
        self.assertIn("19,960", analyse(request, frame)[0][0])
        self.assertIn('"type":"indicator"', chart(request, frame))


if __name__ == "__main__":
    main()
