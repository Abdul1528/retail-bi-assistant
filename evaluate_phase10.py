"""Phase 10. Run the local retail benchmark from the project root."""
import csv
from pathlib import Path
from time import perf_counter

from benchmark_models import benchmark

OUT = Path(__file__).resolve().parent / "evaluation"

INTENTS = {
    "net sales": ["How much sales revenue remained after cancellations?", "Give me the net sales figure",
                  "Show revenue less cancellations", "What were our net receipts?"],
    "gross sales": ["Show sales before cancellations", "Give me gross sales across all markets",
                    "How much gross revenue did we earn?", "Revenue before refunds please"],
    "orders": ["How many invoices did we issue?", "Give me the number of orders",
               "What is the order count?", "How many purchases were placed?"],
    "cancellation value": ["Give me the cancellation value", "Value of all cancelled orders",
                           "What was the total amount cancelled?", "Money lost to cancellations"],
    "clarify": ["Which product is most profitable?", "How did we do?", "Show me turnover", "What was our operating cost?"],
}


def intent_cases():
    with (OUT / "intent.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["question", "expected", "raw", "checked", "seconds", "peak_MiB", "min_available_MiB"])
        for expected, questions in INTENTS.items():
            for question in questions:
                result = benchmark("model.gguf", question)
                writer.writerow([question, expected, *result])
                stream.flush()
                print(question, result, flush=True)


def report_cases(source):
    from reference_phase10 import references, CASES
    from conversation import Conversation
    from database import _read_frame
    from insights import analyse, report_html
    from datetime import timedelta

    gold = references(source)
    previous = None
    with (OUT / "reports.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["session", "question", "follow_up", "plan", "rows_match", "html", "seconds", "expected", "actual", "sql"])
        for case, target in zip(CASES, gold, strict=True):
            session, question, metric, group, first, last, market, limit = case
            follow = previous == session
            if not follow:
                chat = Conversation()
            previous = session
            start = perf_counter()
            plan = match = rendered = False
            sql = ""
            try:
                request = chat.prepare(question)
                selected = ("!" if request.exclude else "") + (request.country or "")
                plan = (request.metric, request.group, str(request.start)[:7],
                        str(request.end - timedelta(days=1))[:7], selected, request.limit) == case[2:]
                frame = _read_frame(request)
                sql = frame.attrs["sql"]
                chat.current = request
                actual = [(row[0] if len(row) == 2 else "total", row[-1])
                          for row in frame.itertuples(index=False, name=None)]
                match = actual == target and frame.columns[-1] == metric.replace(" ", "_")
                notes, data = analyse(request, frame)
                page = report_html(request, frame)
                rendered = all([notes, len(data) == len(frame), "Plotly.newPlot" in page,
                                "retail-data.csv" in page, "MySQL query" in page])
            except Exception as error:
                actual = type(error).__name__ + ": " + str(error)[:160]
            writer.writerow([session, question, follow, plan, match, rendered,
                             round(perf_counter()-start, 3), target, actual, sql])
            stream.flush()
            print(question, plan, match, rendered, flush=True)

TOPICS = {
    "How is net sales worked out?": "Net sales",
    "What is included in gross sales?": "Gross sales",
    "Why do we reverse cancellation amounts?": "Cancellation value",
    "How are distinct invoices counted?": "Order count",
    "What does AOV measure?": "Average order value",
    "Do anonymous buyers count as known customers?": "Known customers",
    "How is cohort retention calculated?": "Customer retention",
    "What is the repeat purchase rate?": "Repeat customer rate",
    "When is a buyer labelled as churned?": "Churn",
    "Can we determine profitability from net revenue?": "Profit margin",
    "Which dates are covered by the retail dataset?": "Date coverage",
    "How do we handle duplicate rows?": "Duplicate records",
    "Should I group items by description or stock code?": "Product identity",
    "Which fields are in the monthly view?": "Monthly reporting",
    "When is the next public holiday?": "clarify",
    "Who manages the London warehouse?": "clarify",
    "What is our corporate tax rate?": "clarify",
    "How many days does shipping take?": "clarify",
}

UNSUPPORTED = [
    "Show top 99 countries by orders", "Show sales in Denmark", "Show total profit",
    "Net sales in April 2012", "What is next year's forecast?", "What about Spain?",
    "Show orders in Germany and France", "List individual customer IDs",
    "Top 3 markets by revenue in 2011", "Show total orders in Atlantis",
]


def unsupported_cases():
    from conversation import Conversation
    with (OUT / "unsupported.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["question", "outcome", "seconds"])
        for question in UNSUPPORTED:
            start = perf_counter()
            try:
                reply = Conversation().prepare(question)
                outcome = "clarify" if isinstance(reply, str) else "unexpected plan"
            except ValueError:
                outcome = "rejected"
            writer.writerow([question, outcome, round(perf_counter() - start, 3)])


def knowledge_cases():
    from unittest.mock import patch
    import retrieval

    original = retrieval.retrieve
    with (OUT / "knowledge.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["question", "expected", "first", "second", "actual", "sourced", "seconds"])
        for question, expected in TOPICS.items():
            hits = []
            def observe(text, encoder):
                hits.extend(original(text, encoder))
                return hits

            start = perf_counter()
            with patch.object(retrieval, "retrieve", observe):
                answer = retrieval.explain(question)
            actual = "clarify" if answer == retrieval.UNKNOWN else answer.splitlines()[0]
            sourced = any(actual == title and body in answer and f"knowledge.md / {title}" in answer
                          for score, title, body in hits)
            writer.writerow([question, expected, hits[0][1], hits[1][1], actual, sourced,
                             round(perf_counter()-start, 3)])
            stream.flush()
            print(expected, actual, flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("intent", "reports", "knowledge", "unsupported", "all"))
    parser.add_argument("--csv", type=Path, help="Original retail_lines.csv")
    args = parser.parse_args()
    if args.suite in ("reports", "all") and not args.csv:
        parser.error("Supply the original retail_lines.csv with --csv")
    OUT = OUT / "rerun"
    OUT.mkdir(parents=True, exist_ok=True)
    if args.suite in ("intent", "all"):
        intent_cases()
    if args.suite in ("reports", "all"):
        report_cases(args.csv)
    if args.suite in ("unsupported", "all"):
        unsupported_cases()
    if args.suite in ("knowledge", "all"):
        knowledge_cases()
