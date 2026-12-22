"""Exercise live retrieval and Qwen selection on the retail knowledge base."""
from retrieval import UNKNOWN, explain

CASES = [
    ("How do we measure customer retention?", "Customer retention"),
    ("How do we calculate net revenue?", "Net sales"),
    ("What is average order value?", "Average order value"),
    ("How do we calculate profit margin?", "Profit margin"),
    ("How do we count orders?", "Order count"),
    ("What is customer churn?", "Churn"),
    ("What is the weather?", UNKNOWN),
]


if __name__ == "__main__":
    failures = []
    for question, expected in CASES:
        answer = explain(question)
        actual = answer.splitlines()[0]
        if actual != expected or (actual != UNKNOWN and "Source: knowledge.md" not in answer):
            failures.append(question)
        print(question, actual, sep=" -> ", flush=True)
    if failures:
        raise SystemExit(f"Unexpected results for {failures}")
    print(f"All {len(CASES)} knowledge checks passed.")
