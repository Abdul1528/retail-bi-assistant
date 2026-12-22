"""Independent reference calculator for the original retail CSV."""
import csv
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

# session, question, metric, dimension, first and last month, country, limit
CASES = [
    ("A", "Top 3 countries by net sales from March to August 2011", "net sales", "country", "2011-03", "2011-08", "", 3),
    ("A", "Exclude the UK", "net sales", "country", "2011-03", "2011-08", "!United Kingdom", 3),
    ("A", "Show Australia's monthly performance", "net sales", "month", "2011-03", "2011-08", "Australia", None),
    ("A", "What about Spain?", "net sales", "month", "2011-03", "2011-08", "Spain", None),
    ("A", "Use orders", "orders", "month", "2011-03", "2011-08", "Spain", None),
    ("A", "From July to September 2011", "orders", "month", "2011-07", "2011-09", "Spain", None),
    ("B", "Show monthly gross sales in France from December 2010 to April 2011", "gross sales", "month", "2010-12", "2011-04", "France", None),
    ("B", "What about Germany?", "gross sales", "month", "2010-12", "2011-04", "Germany", None),
    ("B", "Use cancellation value", "cancellation value", "month", "2010-12", "2011-04", "Germany", None),
    ("B", "Show total", "cancellation value", "total", "2010-12", "2011-04", "Germany", None),
    ("C", "Show total gross sales in May 2011", "gross sales", "total", "2011-05", "2011-05", "", None),
    ("D", "Show top 4 countries by orders in October 2011", "orders", "country", "2011-10", "2011-10", "", 4),
    ("E", "Top 3 products by net sales in France in 2011", "net sales", "product", "2011-01", "2011-12", "France", 3),
    ("F", "Show monthly net revenue in December 2011", "net sales", "month", "2011-12", "2011-12", "", None),
    ("G", "What was total cancellation value?", "cancellation value", "total", "2010-12", "2011-12", "", None),
    ("H", "How many orders did we receive?", "orders", "total", "2010-12", "2011-12", "", None),
]


@dataclass
class Bucket:
    gross: Decimal = Decimal(0)
    cancelled: Decimal = Decimal(0)
    orders: set[str] = field(default_factory=set)
    cancellation_rows: int = 0


def references(source):
    buckets = defaultdict(Bucket)
    count = 0
    products = defaultdict(Decimal)
    services = {"POST", "DOT", "M", "C2", "BANK CHARGES", "AMAZONFEE", "S", "B"}
    with Path(source).open(encoding="utf-8-sig", newline="") as stream:
        for count, row in enumerate(csv.DictReader(stream), 1):
            kind = row["transaction_type"]
            if row["duplicate_flag"] != "False" or kind not in {"sale", "cancellation"}:
                continue
            month, country = row["InvoiceDate"][:7], row["Country"]
            amount = Decimal(row["amount"])
            group = buckets[month, country]
            if kind == "sale":
                group.gross += amount
                group.orders.add(row["InvoiceNo"])
            else:
                group.cancelled -= amount
                group.cancellation_rows += 1
            code = row["StockCode"]
            if code.upper() not in services and not code.upper().startswith("GIFT_"):
                products[month, country, code] += amount
    if count != 541909 or sum(g.gross - g.cancelled for g in buckets.values()) != Decimal("9748131.074"):
        raise ValueError("Check the source snapshot or reference calculation.")

    def expected(case):
        _, _, metric, dimension, start, stop, market, limit = case
        def matches(month, country):
            if market.startswith("!"):
                return start <= month <= stop and country != market[1:]
            return start <= month <= stop and (not market or market == country)

        totals = defaultdict(Decimal)
        invoices = defaultdict(set)
        if dimension == "product":
            if metric != "net sales":
                raise ValueError("Product reference covers net sales only.")
            for (month, country, code), amount in products.items():
                if matches(month, country):
                    totals[code] += amount
        else:
            for (month, country), bucket in buckets.items():
                gross, cancelled = bucket.gross, bucket.cancelled
                orders, rows = bucket.orders, bucket.cancellation_rows
                if not matches(month, country):
                    continue
                key = {"month": month, "country": country, "total": "total"}[dimension]
                if metric == "orders" and orders:
                    invoices[key].update(orders)
                elif metric == "net sales":
                    totals[key] += gross - cancelled
                elif metric == "gross sales" and orders:
                    totals[key] += gross
                elif metric == "cancellation value" and rows:
                    totals[key] += cancelled
        if metric == "orders":
            totals = {key: len(ids) for key, ids in invoices.items()}
        if limit:
            return sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:limit]
        return sorted(totals.items())

    return [expected(case) for case in CASES]
