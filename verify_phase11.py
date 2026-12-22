import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app, busy


class ApiTests(unittest.TestCase):
    client = TestClient(app)

    def test_health_and_schema(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(set(self.client.get("/openapi.json").json()["paths"]),
                         {"/health", "/reports", "/glossary"})
        self.assertEqual(self.client.get("/docs").status_code, 200)

    @patch("api._read_frame")
    def test_invalid_never_queries(self, read):
        for text in [" ", "a"*181, " /report", "<|system", "SELECT * FROM retail_lines", "profit"]:
            with self.subTest(text=text):
                self.assertEqual(self.client.post("/reports", json={"question": text}).status_code, 422)
        self.assertEqual(self.client.post("/reports", json={"question": "orders", "sql": "SELECT 1"}).status_code, 422)
        read.assert_not_called()

    def test_busy(self):
        with busy:
            self.assertEqual(self.client.post("/reports", json={"question": "orders"}).status_code, 429)
            self.assertEqual(self.client.get("/health").status_code, 200)

    @patch("api.parse", side_effect=RuntimeError("internal path"))
    def test_failure(self, parse):
        response = self.client.post("/reports", json={"question": "orders"})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("internal path", response.text)
        self.assertFalse(busy.locked())

    def test_live_report(self):
        response = self.client.post("/reports", json={"question": "Show total net sales"})
        self.assertEqual(response.json()["rows"], [{"net_sales": "9748131.0740"}])

    def test_live_glossary(self):
        response = self.client.post("/glossary", json={"question": "How is net sales worked out?"})
        self.assertIn("knowledge.md / Net sales", response.json()["source"])
