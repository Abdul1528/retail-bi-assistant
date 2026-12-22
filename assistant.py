"""Answer supported retail questions using MySQL or aggregate CSVs."""

import argparse
import csv
import re
import sqlite3
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


EXAMPLES = (
    "What was total net sales?",
    "Show monthly gross sales",
    "Show top 5 countries by net sales",
    "What was total cancellation value?",
    "Show monthly orders",
)
MEASURES = {
    "net sales": "net_sales",
    "gross sales": "gross_sales",
    "cancellation value": "cancellation_value",
    "orders": "orders",
}
DEFINITIONS = {
    "net sales": "Gross sales less cancellations recorded during the period.",
    "gross sales": "Value of eligible sale lines before cancellations.",
    "cancellation value": "Positive value of eligible cancellation lines.",
    "orders": "Distinct eligible sale invoices within each reported group.",
}
MEASURE_PATTERN = "|".join(MEASURES)
EXCLUDED = "The source pipeline excludes flagged repeats from these measures."


def parse_question(question):
    """Identify the requested breakdown, metric and optional ranking limit."""
    normalized = " ".join(question.lower().split()).removesuffix("?")
    if match := re.fullmatch(
        rf"(?:what (?:was|were) |show )?(?:the )?total ({MEASURE_PATTERN})",
        normalized,
    ):
        return "total", match[1], None
    if match := re.fullmatch(rf"(?:show )?monthly ({MEASURE_PATTERN})", normalized):
        return "monthly", match[1], None
    if match := re.fullmatch(
        rf"(?:show )?top ([1-9][0-9]?) (?:countries|markets) by ({MEASURE_PATTERN})",
        normalized,
    ):
        limit, metric = int(match[1]), match[2]
        if limit <= 25:
            return "markets", metric, limit
    raise ValueError("Unsupported question. Try one of:\n  " + "\n  ".join(EXAMPLES))


def plan(question):
    group, metric, limit = parse_question(question)
    if group == "total":
        if metric == "orders":
            raise ValueError("Use monthly orders. Summing distinct counts could double-count invoices.")
        return metric, f"SELECT SUM({MEASURES[metric]}) AS total FROM monthly", ()
    if group == "monthly":
        return metric, (
            f"SELECT month, {MEASURES[metric]} AS value, partial_month "
            "FROM monthly ORDER BY month"
        ), ()
    return metric, (
        f"SELECT country, {MEASURES[metric]} AS value FROM markets "
        "ORDER BY value DESC, country LIMIT ?"
    ), (limit,)


def cents(value):
    return int((Decimal(value) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def import_summaries(connection, source):
    """Load two aggregate tables into a temporary in-memory SQLite database."""
    connection.executescript(
        """
        CREATE TABLE monthly (
            month TEXT PRIMARY KEY, gross_sales INTEGER NOT NULL,
            net_sales INTEGER NOT NULL, cancellation_value INTEGER NOT NULL,
            orders INTEGER NOT NULL, partial_month TEXT NOT NULL
        );
        CREATE TABLE markets (
            country TEXT PRIMARY KEY, gross_sales INTEGER NOT NULL,
            net_sales INTEGER NOT NULL, cancellation_value INTEGER NOT NULL,
            orders INTEGER NOT NULL
        );
        """
    )
    for table, file_name, label in (
        ("monthly", "monthly.csv", "month"),
        ("markets", "country.csv", "Country"),
    ):
        with (source / file_name).open(encoding="utf-8-sig", newline="") as stream:
            records = list(csv.DictReader(stream))
        if not records:
            raise ValueError(f"{file_name} contains no summary rows.")
        rows = [
            (
                row[label], cents(row["gross_sales"]), cents(row["net_sales"]),
                cents(row["cancellation_value"]), int(row["orders"]),
            )
            for row in records
        ]
        if table == "monthly":
            connection.executemany(
                "INSERT INTO monthly VALUES (?, ?, ?, ?, ?, ?)",
                ((*values, row["partial_month"]) for values, row in zip(rows, records, strict=True)),
            )
        else:
            connection.executemany("INSERT INTO markets VALUES (?, ?, ?, ?, ?)", rows)
    connection.execute("PRAGMA query_only = ON")


def render(question, metric, sql, parameters, result, coverage):
    heading = "Orders" if metric == "orders" else f"{metric.capitalize()} (GBP)"
    lines = [f"# {question}", "", f"{DEFINITIONS[metric]} {EXCLUDED}", "", coverage, ""]
    columns = [name for name, *_ in result.description]
    labels = {"month": "Month", "country": "Country", "partial_month": "Partial month"}
    lines.append("| " + " | ".join(labels.get(column, heading) for column in columns) + " |")
    lines.append("| " + " | ".join("---" for _ in columns) + " |")
    for row in result:
        formatted = []
        for column, value in zip(columns, row, strict=True):
            if column in {"value", "total"}:
                value = f"{value:,}" if metric == "orders" else f"{Decimal(value) / 100:,.2f}"
            formatted.append(str(value).replace("|", r"\|"))
        lines.append("| " + " | ".join(formatted) + " |")
    lines.extend(["", '~~~sql', sql, '~~~'])
    if parameters:
        lines.extend(["", f"Bound parameters `{parameters}`"])
    return "\n".join(lines) + "\n"


def answer(source, question):
    metric, sql, parameters = plan(question)
    with closing(sqlite3.connect(":memory:")) as connection:
        import_summaries(connection, source)
        start, end = connection.execute("SELECT MIN(month), MAX(month) FROM monthly").fetchone()
        partial = [
            month for month, in connection.execute(
                "SELECT month FROM monthly WHERE lower(partial_month) = 'true' ORDER BY month"
            )
        ]
        coverage = f"Source coverage spans {start} through {end}."
        if partial:
            coverage += f" Partial months include {', '.join(partial)}."
        return render(question, metric, sql, parameters, connection.execute(sql, parameters), coverage)


def mysql_answer(question):
    from database import MONEY, fetch_report

    normalized = " ".join(question.lower().split()).removesuffix("?")
    special = {
        "show germany comparison": "germany",
        "show sales overview": "sales",
    }
    report = special.get(normalized)
    if report:
        frame = fetch_report(report)
    else:
        group, metric, limit = parse_question(question)
        column = MEASURES[metric]
        if group == "total":
            report = "sales" if metric == "orders" else "totals"
            frame = fetch_report(report)[[column]]
        elif group == "markets":
            report = "markets"
            markets = fetch_report(report)
            ranked = markets.sort_values([column, "country"], ascending=[False, True])
            frame = ranked.head(limit)[["country", column]]
        else:
            report = "monthly"
            frame = fetch_report(report)[["month", column]]

    notes = "Retail snapshot, 1 Dec 2010 to 9 Dec 2011 (partial final month)."
    if report == "germany":
        notes = "Germany, October and November 2011."
    if report == "markets":
        notes += " Pandas ranks the markets and selects the requested rows."
    display = frame.copy()
    for column in display.columns:
        if column in MONEY:
            display[column] = display[column].map(
                lambda value: f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"
            )
    table = display.to_string(index=False)
    return f"{question}\n{notes} Amounts in GBP.\n{table}\n\nSQL\n{frame.attrs['sql']}\n"


def local_answer(question):
    from local_model import classify, interpret

    prediction = classify(question)
    metric = interpret(question, prediction)
    if metric == "clarify":
        return ("Please specify one full-period total (net sales, gross sales, "
                "orders or cancellation value). Profit requires cost data.\n")
    return f"Local model selected {metric}.\n" + mysql_answer(f"total {metric}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="Save an interactive HTML report.")
    mode.add_argument("--chat", action="store_true", help="Start a retail conversation in this terminal.")
    mode.add_argument("--knowledge", action="store_true", help="Explain a retail definition with local retrieval.")
    mode.add_argument("--ask", action="store_true", help="Build a filtered MySQL report with local Qwen.")
    mode.add_argument("--local", action="store_true", help="Classify a full-period total with local Qwen and query MySQL.")
    mode.add_argument("--mysql", action="store_true", help="Use the local retail_ai login.")
    mode.add_argument("--source", type=Path, help="Retail data/processed folder.")
    parser.add_argument("question", nargs="?", help="A supported question in quotes.")
    args = parser.parse_args()
    if args.chat:
        from conversation import chat
        chat(args.question)
        return
    if args.question is None:
        parser.error("Provide a question or start --chat.")
    try:
        if args.report:
            from insights import export
            from retail_query import parse
            print(export(parse(args.question)))
        elif args.knowledge:
            from retrieval import explain
            print(explain(args.question))
        elif args.ask:
            from retail_query import answer_question
            print(answer_question(args.question))
        elif args.local:
            print(local_answer(args.question), end="")
        elif args.mysql:
            print(mysql_answer(args.question), end="")
        else:
            print(answer(args.source, args.question), end="")
    except (RuntimeError, ImportError, OSError, ValueError, KeyError, ArithmeticError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
