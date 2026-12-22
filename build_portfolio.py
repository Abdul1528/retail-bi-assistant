"""Build a self-contained case study from the verified local retail snapshot."""
import csv
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from statistics import mean, median
from string import Template

from database import _read_frame, fetch_report
from retail_query import parse
from score_phase10 import load, INTENTS, CASES, TOPICS, UNSUPPORTED

ROOT = Path(__file__).resolve().parent


def benchmark(size):
    with (ROOT / f"benchmark-{size}B.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def matches(rows, key):
    return f"{sum(r[key] == r['expected'] for r in rows)}/{len(rows)}"


def main():
    intents = load("intent", [q for group in INTENTS.values() for q in group])
    reports = load("reports", [case[1] for case in CASES])
    glossary = load("knowledge", list(TOPICS))
    fixed = load("knowledge-after-fix", list(TOPICS))
    rejected = load("unsupported", UNSUPPORTED)
    small, large = benchmark("0.5"), benchmark("1.5")
    def labels(rows):
        return [(r["question"], r["expected"]) for r in rows]
    if labels(small) != labels(large) or len(small) != 10:
        raise ValueError("Model comparison needs the same ten labelled questions.")
    comparison = ""
    for name, rows in [("0.5B", small), ("1.5B", large)]:
        seconds = mean(float(r["seconds"]) for r in rows)
        peak = max(int(r["peak_MiB"]) for r in rows)
        comparison += (f"<tr><th>{name}</th><td>{matches(rows,'raw')}</td>"
                       f"<td>{matches(rows,'checked')}</td><td>{seconds:.2f} s</td><td>{peak:,} MiB</td></tr>")

    question = "Show monthly net sales in 2011"
    request = parse(question)
    result = _read_frame(request)
    monthly = fetch_report("monthly")
    if (monthly.month.tolist() != ["2010-12"] + [f"2011-{n:02}" for n in range(1, 13)]
            or sum(monthly.net_sales) != Decimal("9748131.0740")
            or list(result.itertuples(index=False, name=None)) != list(monthly[["month","net_sales"]].iloc[1:].itertuples(index=False, name=None))
            or any(r.gross_sales - r.cancellation_value != r.net_sales for r in monthly.itertuples())):
        raise ValueError("Retail snapshot or monthly report changed. Review the case study.")
    bars = ""
    for metric, title in [("net_sales","Net sales"), ("cancellation_value","Cancellations"), ("orders","Orders")]:
        values = monthly[metric].tolist()[1:]
        bars += f'<details {"open" if metric=="net_sales" else ""}><summary>{title}</summary>'
        for number, value in enumerate(values, 1):
            month = datetime(2011, number, 1).strftime("%b")
            amount = f"{value:,}" if metric=="orders" else f"£{value:,.2f}"
            bars += (f'<div class="bar"><span>{month}{"*" if number==12 else ""}</span>'
                     f'<div><i style="width:{100*value/max(values):.2f}%"></i></div><b>{amount}</b></div>')
        bars += "</details>"
    oct_, nov = monthly.iloc[-3], monthly.iloc[-2]
    growth = (nov.net_sales / oct_.net_sales - 1) * 100
    change = nov.net_sales - oct_.net_sales
    gross = nov.gross_sales - oct_.gross_sales
    saved = oct_.cancellation_value - nov.cancellation_value
    context = dict(bars=bars, comparison=comparison, growth=f"{growth:.1f}", change=f"{change:,.2f}",
                   gross=f"{gross:,.2f}", saved=f"{saved:,.2f}", sql=escape(result.attrs["sql"]),
                   prediction=escape(request.prediction), raw=matches(intents,"raw"), checked=matches(intents,"checked"),
                   glossary=matches(glossary,"actual"), fixed=matches(fixed,"actual"),
                   reports=sum(r["rows_match"]=="True" for r in reports),
                   stopped=sum(r["outcome"] in ("rejected","clarify") for r in rejected),
                   latency=f"{median(float(r['seconds']) for r in reports):.2f}")
    page = Template((ROOT / "portfolio.template.html").read_text(encoding="utf-8-sig")).substitute(context)
    (ROOT / "portfolio.html").write_text(page, encoding="utf-8")
    print(question, request.prediction, len(result), growth, change, gross, saved)


if __name__ == "__main__":
    main()
