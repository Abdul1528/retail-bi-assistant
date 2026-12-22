"""Read aggregate retail reports using the local MySQL login path."""
import csv
import os
from decimal import Decimal
from io import BytesIO
import subprocess
from time import perf_counter

from report_policy import MAX_ROWS, PolicyError, audit, bound_report, compile_request

import pandas as pd


class DatabaseError(RuntimeError):
    """A report could not be retrieved or decoded."""


TOTALS = """
SELECT SUM(gross_sales) AS gross_sales,
       SUM(cancellation_value) AS cancellation_value,
       SUM(net_sales) AS net_sales
FROM v_monthly
""".strip()

SALES = """
SELECT COUNT(DISTINCT InvoiceNo) AS orders,
       COUNT(DISTINCT CustomerID) AS customers,
       SUM(Quantity) AS units,
       ROUND(SUM(amount) / COUNT(DISTINCT InvoiceNo), 2) AS average_order_value
FROM v_sales
""".strip()

MONTHLY = """
SELECT sales_month AS month, gross_sales, cancellation_value, net_sales, orders
FROM v_monthly
ORDER BY sales_month
""".strip()

BY_MARKET = """
SELECT Country AS country,
       SUM(CASE WHEN transaction_type = 'sale' THEN amount ELSE 0 END) AS gross_sales,
       -SUM(CASE WHEN transaction_type = 'cancellation' THEN amount ELSE 0 END) AS cancellation_value,
       SUM(amount) AS net_sales,
       COUNT(DISTINCT CASE WHEN transaction_type = 'sale' THEN InvoiceNo END) AS orders
FROM retail_lines
WHERE duplicate_flag = 0 AND transaction_type IN ('sale', 'cancellation')
GROUP BY Country
""".strip()

GERMANY = """
SELECT DATE_FORMAT(InvoiceDate, '%Y-%m') AS month,
       SUM(CASE WHEN transaction_type = 'sale' THEN amount ELSE 0 END) AS gross_sales,
       -SUM(CASE WHEN transaction_type = 'cancellation' THEN amount ELSE 0 END) AS cancellation_value,
       SUM(amount) AS net_sales,
       COUNT(DISTINCT CASE WHEN transaction_type = 'sale' THEN InvoiceNo END) AS orders
FROM retail_lines
WHERE duplicate_flag = 0 AND transaction_type IN ('sale', 'cancellation')
  AND Country = 'Germany' AND InvoiceDate >= '2011-10-01' AND InvoiceDate < '2011-12-01'
GROUP BY month ORDER BY month
""".strip()

REPORTS = {"totals": TOTALS, "sales": SALES, "monthly": MONTHLY,
           "markets": BY_MARKET, "germany": GERMANY}
MONEY = {"gross_sales", "net_sales", "cancellation_value", "average_order_value"}


def fetch_report(name):
    """Only named reports can reach the database. Amounts are decimal pounds."""
    return _read_frame(name)


def _read_frame(report):
    """Accept only fixed report keys or a structured Phase 4 request."""
    started = perf_counter()
    label = "unknown"
    try:
        if isinstance(report, str):
            if report not in REPORTS:
                raise PolicyError("Unknown retail report.")
            label = report
            sql = REPORTS[report]
        else:
            label = "filtered"
            sql = compile_request(report)
        statement, columns = bound_report(sql)
        frame = _execute(statement)
        if len(frame) > MAX_ROWS or list(frame.columns) != columns:
            raise PolicyError("Unexpected report shape.")
        frame.attrs["sql"] = statement
    except PolicyError:
        audit(label, "rejected", started)
        raise
    except Exception:
        audit(label, "error", started)
        raise
    audit(label, "success", started, len(frame))
    return frame


def _execute(sql):
    config = os.environ.get("RETAIL_MYSQL_FILE")
    login = f"--defaults-file={config}" if config else "--login-path=retail_ai"
    command = [
        "mysql", login, "--database=retail_sales_analytics",
        "--batch", "--default-character-set=utf8mb4", "--connect-timeout=5",
        "--execute", sql,
    ]
    try:
        result = subprocess.run(command, capture_output=True, check=True, timeout=45)
    except FileNotFoundError as error:
        raise DatabaseError("Install the MySQL client or add mysql.exe to PATH.") from error
    except subprocess.TimeoutExpired as error:
        raise DatabaseError("The retail query exceeded 45 seconds.") from error
    except subprocess.CalledProcessError as error:
        raise DatabaseError("MySQL report failed. Check the local server and read-only login.") from error

    if not result.stdout.strip():
        raise DatabaseError("MySQL returned no data.")
    frame = pd.read_csv(BytesIO(result.stdout), sep="\t", dtype=str, keep_default_na=False,
                        quoting=csv.QUOTE_NONE)
    if frame.empty:
        raise DatabaseError("The report has no rows.")
    for column in frame.columns:
        if column in MONEY:
            if frame[column].eq("NULL").any():
                raise DatabaseError(f"Missing financial value in {column}.")
            frame[column] = frame[column].map(Decimal)
        elif column in {"orders", "customers", "units"}:
            frame[column] = frame[column].astype("int64")
    return frame

