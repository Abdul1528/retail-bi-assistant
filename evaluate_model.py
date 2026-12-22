from time import perf_counter
from local_model import classify, interpret

CASES = [
    ("How many orders did we receive?", "orders"),
    ("What was our net revenue?", "net sales"),
    ("Show total gross revenue", "gross sales"),
    ("How much money was lost to cancellations?", "cancellation value"),
    ("How are sales doing?", "clarify"),
    ("What was our profit margin?", "clarify"),
    ("Count the invoices", "orders"),
    ("What revenue remained after cancellations?", "net sales"),
    ("What were sales before cancellations?", "gross sales"),
    ("What is the value of cancelled orders?", "cancellation value"),
]


if __name__ == "__main__":
    correct = 0
    checked = 0
    for question, expected in CASES:
        start = perf_counter()
        actual = classify(question)
        correct += actual == expected
        decision = interpret(question, actual)
        checked += decision == expected
        print(question, expected, actual, decision, round(perf_counter() - start, 2), sep=" | ", flush=True)
    print(f"Raw model matches: {correct}/{len(CASES)}")
    print(f"Checked matches: {checked}/{len(CASES)}")
