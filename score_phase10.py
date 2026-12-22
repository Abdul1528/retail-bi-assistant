"""Recalculate score counts and wall-clock timings from completed runs."""
import csv
from statistics import mean, median

from evaluate_phase10 import OUT, INTENTS, TOPICS, UNSUPPORTED
from reference_phase10 import CASES


def load(name, questions):
    with (OUT / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if [row["question"] for row in rows] != questions:
        raise ValueError(f"Missing or stale results in {name}.csv")
    return rows


def show(label, results):
    results = list(results)
    print(f"{label}: {sum(results)}/{len(results)}")


def timings(label, rows):
    times = [float(row["seconds"]) for row in rows]
    print(f"{label} seconds: median {median(times):.2f}, mean {mean(times):.2f}, max {max(times):.2f}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--rerun", action="store_true")
    if parser.parse_args().rerun:
        OUT = OUT / "rerun"
    intents = load("intent", [q for group in INTENTS.values() for q in group])
    reports = load("reports", [case[1] for case in CASES])
    knowledge = load("knowledge", list(TOPICS))
    unsupported = load("unsupported", UNSUPPORTED)
    for key in ("raw", "checked"):
        show(key, (r[key] == r["expected"] for r in intents))
    show("Wrong checked metric", (r["checked"] not in {r["expected"], "clarify"} for r in intents))
    show("Unsupported requests stopped", (r["outcome"] in ("rejected", "clarify") for r in unsupported))
    for key in ("plan", "rows_match", "html"):
        show(key, (r[key] == "True" for r in reports))
    followups = [r for r in reports if r["follow_up"] == "True"]
    show("Follow-ups", (r["plan"] == r["rows_match"] == "True" for r in followups))
    supported = [r for r in knowledge if r["expected"] != "clarify"]
    answered = [r for r in knowledge if r["actual"] != "clarify"]
    show("Top 1", (r["expected"] == r["first"] for r in supported))
    show("Top 2", (r["expected"] in (r["first"], r["second"]) for r in supported))
    show("Correct glossary decisions", (r["actual"] == r["expected"] for r in knowledge))
    show("Verbatim with source", (r["sourced"] == "True" for r in answered))
    show("Wrong topic among answers", (r["expected"] != r["actual"] for r in answered))
    for label, rows in [("Classifier", intents), ("Report", reports), ("Follow-up", followups),
                        ("Glossary", knowledge)]:
        timings(label, rows)
    print("Peak Qwen MiB", max(int(r["peak_MiB"]) for r in intents))
    print("Minimum available MiB", min(int(r["min_available_MiB"]) for r in intents))
