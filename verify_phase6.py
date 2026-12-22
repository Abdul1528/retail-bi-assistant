"""Offline policy checks. Rejected queries never reach a server."""
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import pandas as pd

import database
from report_policy import PolicyError, bound_report, compile_request
from retail_query import FIRST, END, METRICS, Request


class PolicyChecks(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "events.jsonl"
        self.enterContext(patch("report_policy.LOG", self.log))
        self.request = Request("net sales", "country", FIRST, END, None, False, 5, "net sales")

    def test_reports(self):
        for sql in database.REPORTS.values():
            statement, _ = bound_report(sql)
            self.assertIn("MAX_EXECUTION_TIME(30000)", statement)
            self.assertTrue(statement.endswith("LIMIT 50"))

    def test_filtered_reports(self):
        for metric in METRICS:
            for group in ("country", "month", "total"):
                request = replace(self.request, metric=metric, group=group,
                                  limit=5 if group == "country" else None)
                sql, _ = bound_report(compile_request(request))
                self.assertEqual(sql.count("LIMIT"), 1)
                self.assertTrue(sql.endswith("LIMIT 5" if group == "country" else "LIMIT 50"))

    def test_structure(self):
        for sql in ("SELECT CustomerID AS customers FROM v_sales",
                    "SELECT InvoiceNo AS orders FROM retail_lines",
                    "SELECT * FROM v_monthly", "SELECT orders FROM v_monthly LIMIT 51",
                    "SELECT orders FROM unapproved", "SELECT orders FROM v_monthly; SELECT 2",
                    "SELECT Description AS country FROM retail_lines",
                    "SELECT orders FROM v_monthly JOIN v_sales ON 1=1",
                    "UPDATE retail_lines SET Quantity = 0"):
            with self.subTest(sql=sql), self.assertRaises(PolicyError):
                bound_report(sql)

    @patch("database.subprocess.run")
    def test_reject_before_client(self, run):
        for invalid in ("SELECT CustomerID FROM v_sales", replace(self.request, limit=26),
                        replace(self.request, country="unknown"), replace(self.request, start=END)):
            with self.assertRaises(PolicyError):
                database._read_frame(invalid)
        run.assert_not_called()
        events = self.log.read_text().splitlines()
        self.assertEqual(len(events), 4)
        for line in events:
            self.assertEqual(json.loads(line)["status"], "rejected")
            self.assertNotIn("CustomerID", line)

    @patch("database._execute")
    def test_result_and_log(self, execute):
        execute.return_value = pd.DataFrame({"market": ["France"], "net_sales": [100]})
        database._read_frame(self.request)
        event = json.loads(self.log.read_text())
        self.assertEqual(set(event), {"utc", "report", "status", "rows", "elapsed_ms"})
        self.assertEqual((event["status"], event["rows"]), ("success", 1))
        for frame in (pd.DataFrame({"CustomerID": [123]}),
                      pd.DataFrame({"market": ["France"] * 51, "net_sales": [100] * 51})):
            execute.return_value = frame
            with self.assertRaises(PolicyError):
                database._read_frame(self.request)


if __name__ == "__main__":
    main(verbosity=2)
