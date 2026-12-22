"""Policy for the assistant's internally built MySQL reports."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
from time import perf_counter

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from retail_query import END, FIRST, MARKETS, METRICS, Request, build_sql

MAX_ROWS = 50
SERVER_MS = 30000
LOG = Path(__file__).with_name("query-audit.jsonl")
FIELDS = {
    "v_sales": {"CustomerID", "InvoiceNo", "Quantity", "amount"},
    "v_monthly": {"sales_month", "gross_sales", "cancellation_value", "net_sales", "orders"},
    "retail_lines": {"StockCode", "Country", "InvoiceDate", "InvoiceNo", "amount", "duplicate_flag", "transaction_type"},
}
OUTPUTS = {"product", "customers", "orders", "units", "average_order_value", "month", "country",
           "market", "gross_sales", "net_sales", "cancellation_value"}


class PolicyError(ValueError):
    """The requested report is outside the approved reporting scope."""


def compile_request(request):
    if not isinstance(request, Request):
        raise PolicyError("Choose an approved retail report.")
    if request.metric not in METRICS or request.group not in {"total", "month", "country", "product"}:
        raise PolicyError("Unsupported metric or grouping.")
    if type(request.start) is not date or type(request.end) is not date:
        raise PolicyError("Expected calendar dates.")
    if not FIRST <= request.start < request.end <= END:
        raise PolicyError("Dates outside the retail snapshot.")
    if request.country is not None and request.country not in MARKETS.values():
        raise PolicyError("Unknown market.")
    if request.group == "product" and request.limit is None:
        raise PolicyError("Choose a product ranking size.")
    if request.limit is not None and (request.group not in {"country", "product"} or
            type(request.limit) is not int or not 1 <= request.limit <= 25):
        raise PolicyError("Rankings must request 1 to 25 countries.")
    return build_sql(request)


def check_structure(sql):
    """Additional checks on trusted templates. Never accept external SQL here."""
    if len(sql) > 2000:
        raise PolicyError("Report exceeds the SQL length limit.")
    try:
        statements = sqlglot.parse(sql, read="mysql")
    except SqlglotError as error:
        raise PolicyError("Unable to parse the report.") from error
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise PolicyError("Expected a single SELECT.")
    tree = statements[0]
    nodes = list(tree.walk())
    tables = list(tree.find_all(exp.Table))
    if len(nodes) > 120 or len(tables) != 1 or len(list(tree.find_all(exp.Select))) != 1:
        raise PolicyError("Report exceeds the single-source complexity limit.")
    table = tables[0]
    if table.db or table.catalog or table.name not in FIELDS:
        raise PolicyError("Unapproved data source.")
    if any(tree.args.get(key) for key in ("joins", "into", "locks", "offset", "with_")):
        raise PolicyError("Unsupported report clause.")
    if not set(tree.named_selects) <= OUTPUTS or tree.find(exp.Star):
        raise PolicyError("Unexpected output column.")
    functions = (exp.Sum, exp.Count, exp.Round, exp.Case, exp.If, exp.Coalesce,
                 exp.Upper, exp.Left, exp.And, exp.TimeToStr, exp.TsOrDsToTimestamp)
    if any(type(node) not in functions for node in tree.find_all(exp.Func)):
        raise PolicyError("Unsupported report function.")
    for column in tree.find_all(exp.Column):
        if column.name not in FIELDS[table.name]:
            if column.name in tree.named_selects and column.find_ancestor(exp.Order, exp.Group):
                continue
            raise PolicyError("Unapproved input column.")
        if column.name in {"CustomerID", "InvoiceNo"}:
            distinct = column.find_ancestor(exp.Distinct)
            if distinct is None or not isinstance(distinct.parent, exp.Count):
                raise PolicyError("Identifiers require a distinct count.")
            if column.name == "CustomerID" and column.parent is not distinct:
                raise PolicyError("Use the approved customer count.")
    limit = tree.args.get("limit")
    if limit and (not limit.expression.is_int or not 1 <= int(limit.expression.this) <= MAX_ROWS):
        raise PolicyError("Invalid row limit.")
    return tree.named_selects, bool(limit)


def bound_report(sql):
    columns, limited = check_structure(sql)
    # Preserve the MySQL date format and original decimal expressions.
    statement = sql.replace("SELECT ", f"SELECT /*+ MAX_EXECUTION_TIME({SERVER_MS}) */ ", 1)
    if not limited:
        statement += f"\nLIMIT {MAX_ROWS}"
    return statement, columns


def audit(report, status, started, rows=0):
    event = {"utc": datetime.now(timezone.utc).isoformat(), "report": report,
             "status": status, "rows": rows,
             "elapsed_ms": round((perf_counter() - started) * 1000)}
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\n")
