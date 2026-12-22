"""Local Qwen classifier for whole-dataset retail totals."""
from pathlib import Path
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parent / ".local-llm"
LABELS = {"net": "net sales", "gross": "gross sales", "orders": "orders",
          "cancel": "cancellation value", "other": "clarify"}


def classify(question):
    if not question.strip() or len(question) > 180 or "<|" in question:
        raise ValueError("Please ask a short retail question.")
    prompt = f"""<|im_start|>system
Classify each question as net, gross, orders, cancel or other.
How many invoices were placed? orders
Revenue before cancellations? gross
How much was cancelled? cancel
What was our profit? other
Revenue after cancellations? net
<|im_end|>
<|im_start|>user
{question.strip()}<|im_end|>
<|im_start|>assistant
"""
    label = generate(prompt, 'root ::= "net" | "gross" | "orders" | "cancel" | "other"')
    if label not in LABELS:
        raise RuntimeError(f"Unexpected classifier output {label!r}.")
    return LABELS[label]


def generate(prompt, grammar):
    executable = Path(os.environ.get("RETAIL_LLAMA", ROOT / "bin" / "llama-completion.exe"))
    model = ROOT / "model.gguf"
    if not executable.exists() or not model.exists():
        raise RuntimeError("Local model missing. Run setup_model.ps1 first.")
    command = [
        str(executable), "-m", str(model), "-c", "512", "-t", "3",
        "-ngl", "0", "--no-warmup", "--no-conversation", "--no-display-prompt",
        "--temp", "0", "-n", "5", "--grammar", grammar, "-p", prompt,
    ]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=60, check=True)
    except subprocess.SubprocessError as exc:
        raise RuntimeError("Local inference failed. Check the model and available memory.") from exc
    label = result.stdout.decode("utf-8").strip().removesuffix("[end of text]").strip()
    return label


def interpret(question, prediction):
    """Require explicit evidence for the proposed full-period metric."""
    text = question.casefold()
    if re.search(r"\d|\b(profit|margin|costs?|monthly|year|month|week|country|countries|by|in|for|last|average|rate|top|compare|and)\b", text):
        return "clarify"
    net = re.search(r"\b(net|after|minus|less)\b", text)
    gross = re.search(r"\b(gross|before)\b", text)
    cancellation = re.search(r"\bcancel\w*", text)
    if net and gross:
        return "clarify"
    if net or gross:
        if not re.search(r"\b(sales|revenue)\b", text):
            return "clarify"
        if not re.search(r"\b(net|gross)\b", text) and not cancellation:
            return "clarify"
        expected = "net sales" if net else "gross sales"
    elif cancellation and re.search(r"\b(value|amount|money|much)\b", text):
        expected = "cancellation value"
    elif not cancellation and re.search(r"\b(orders?|invoices?)\b", text):
        expected = "orders"
    else:
        return "clarify"
    return prediction if prediction == expected else "clarify"
