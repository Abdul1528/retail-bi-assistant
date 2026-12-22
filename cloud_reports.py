"""Read-only SQLite reports over the public monthly aggregate snapshot."""
import csv
from contextlib import closing
from decimal import Decimal
from functools import lru_cache
import gzip
from pathlib import Path
import sqlite3
import tempfile

import pandas as pd

from report_policy import compile_request

SNAPSHOT = Path(__file__).with_name("retail.csv.gz")
CACHE = tempfile.TemporaryDirectory(prefix="retail-")


@lru_cache(maxsize=1)
def _database():
    # A separate file per concurrent cold start avoids partial tables.
    with tempfile.NamedTemporaryFile(dir=CACHE.name, delete=False) as temp:
        path = Path(temp.name)
    with closing(sqlite3.connect(path)) as db, gzip.open(SNAPSHOT, "rt", encoding="utf8") as src:
        rows = csv.reader(src)
        if next(rows) != ["month","market","product","gross","cancelled","orders"]:
            raise ValueError("Unexpected snapshot schema")
        db.execute("CREATE TABLE sales(month TEXT, market TEXT, product TEXT, gross INTEGER, cancelled INTEGER, orders INTEGER)")
        db.executemany("INSERT INTO sales VALUES(?,?,?,?,?,?)", rows)
        db.execute("CREATE INDEX sku ON sales(product)")
        db.commit()
    return path.as_uri() + "?mode=ro"


def read_snapshot(request):
    params = []
    if request == "monthly":
        sql = """SELECT month, SUM(gross) AS gross_sales,
        SUM(cancelled) AS cancellation_value, SUM(gross-cancelled) AS net_sales,
        SUM(orders) AS orders FROM sales WHERE product='' GROUP BY month ORDER BY month"""
    else:
        compile_request(request)  # share the approved plan constraints
        expr, eligible = {
            "net sales": ("gross-cancelled", "1"),
            "gross sales": ("gross", "orders>0"),
            "orders": ("orders", "orders>0"),
            "cancellation value": ("cancelled", "cancelled>0"),
        }[request.metric]
        column = request.metric.replace(" ", "_")
        group = {"country":"market", "product":"product", "month":"month", "total":""}[request.group]
        sku = "<>" if group == "product" else "="
        prefix = group + ", " if group else ""
        sql = (f"SELECT {prefix}COALESCE(SUM({expr}),0) AS {column} FROM sales "
               f"WHERE product {sku} '' AND {eligible} AND month>=? AND month<=?")
        from datetime import timedelta
        params.extend([str(request.start)[:7], str(request.end - timedelta(days=1))[:7]])
        if request.country:
            sql += " AND market <> ?" if request.exclude else " AND market = ?"
            params.append(request.country)
        if group:
            sql += f" GROUP BY {group} ORDER BY "
            sql += "month" if group == "month" else f"{column} DESC, {group}"
        sql += " LIMIT ?"
        params.append(request.limit or 50)
    with closing(sqlite3.connect(_database(), uri=True)) as db:
        frame = pd.read_sql_query(sql, db, params=params)
    if frame.empty:
        raise ValueError("No matching rows for that period and market.")
    for name in ("net_sales", "gross_sales", "cancellation_value"):
        if name in frame:
            frame[name] = frame[name].map(lambda x: Decimal(int(x)).scaleb(-4))
    frame.attrs["sql"] = ("-- SQLite snapshot. Monetary units are 0.0001 GBP.\n"
                          + sql + "\n-- Parameters in order: " + repr(params))
    return frame
