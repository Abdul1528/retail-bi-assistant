"""Compare aggregate reports with the saved MySQL baseline without network calls."""
import csv
from decimal import Decimal
from pathlib import Path
import unittest
from unittest.mock import patch

from cloud_reports import read_snapshot
from conversation import Conversation


class SnapshotTests(unittest.TestCase):
    def test_months(self):
        frame = read_snapshot("monthly")
        self.assertEqual(len(frame), 13)
        self.assertEqual(sum(frame.orders), 19960)
        self.assertEqual(sum(frame.net_sales), Decimal("9748131.0740"))
        self.assertTrue((frame.net_sales == frame.gross_sales - frame.cancellation_value).all())

    @patch("retail_query.classify", side_effect=lambda phrase: "orders" if "orders" in phrase else "clarify")
    def test_reports(self, classify):
        # Supply the order paraphrase label for the final case. Test the storage change in isolation.
        sessions = {}
        with Path("evaluation/reports.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 16)
        count = 0
        for row in rows:
            session = sessions.setdefault(row["session"], Conversation())
            request = session.prepare(row["question"])
            frame = read_snapshot(request)
            actual = list(frame.itertuples(index=False, name=None))
            if request.group == 'total':
                actual = [('total', actual[0][0])]
            self.assertEqual(str(actual), row["actual"], row["question"])
            count += len(actual)
            session.current = request
        self.assertEqual(count, 54)



