"""Local extractive RAG for the retail glossary."""
import hashlib
import re
from pathlib import Path
import sqlite3
from contextlib import closing

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from local_model import ROOT, generate

SOURCE = Path(__file__).with_name("knowledge.md")
INDEX = ROOT / "knowledge.sqlite"
UNKNOWN = "I couldn't find a reliable definition. Try a single retail metric or reporting rule."


class Encoder:
    def __init__(self):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(ROOT / "minilm.onnx"), options,
                                            providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()

    def encode(self, text):
        tokens = self.tokenizer.encode(text)
        if len(tokens.ids) > 256:
            raise ValueError("Please shorten the question or knowledge section.")
        inputs = {"input_ids": tokens.ids, "attention_mask": tokens.attention_mask,
                  "token_type_ids": tokens.type_ids}
        feed = {field.name: np.array([inputs[field.name]], dtype=np.int64)
                for field in self.session.get_inputs()}
        hidden = self.session.run(None, feed)[0]
        if not isinstance(hidden, np.ndarray):
            raise RuntimeError("Expected a dense embedding tensor.")
        vector = hidden[0].mean(axis=0)
        return vector / np.linalg.norm(vector)


def retrieve(question, encoder):
    source = SOURCE.read_text(encoding="utf-8-sig")
    sections = [part.strip().split("\n", 1) for part in source.split("\n## ")[1:]]
    if len(sections) < 2:
        raise ValueError("The retail glossary requires at least two sections.")
    version = hashlib.sha256(("minilm-avx2-v1" + source).encode()).hexdigest()
    with closing(sqlite3.connect(INDEX)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS chunks (version TEXT, title TEXT PRIMARY KEY, vector BLOB)")
        rows = dict(db.execute("SELECT title, vector FROM chunks WHERE version = ?", (version,)))
        if len(rows) != len(sections):
            rows = {title: encoder.encode(title + ". " + body).tobytes() for title, body in sections}
            db.execute("DELETE FROM chunks")
            db.executemany("INSERT INTO chunks VALUES (?, ?, ?)",
                           [(version, title, vector) for title, vector in rows.items()])
    query = encoder.encode(question)
    matches = []
    for title, body in sections:
        similarity = float(query @ np.frombuffer(rows[title], dtype=np.float32))
        matches.append((similarity, title, body))
    return sorted(matches, reverse=True)[:2]


def explain(question):
    if not question.strip() or len(question) > 180 or "<|" in question:
        raise ValueError("Ask one short question about the retail glossary.")
    first, second = retrieve(question, Encoder())
    if first[0] < 0.40:
        return UNKNOWN
    prompt = f"""<|im_start|>system
Choose the passage answering the question. Reply A or B, or X if neither answers.
A. {first[1]}: {first[2]}
B. {second[1]}: {second[2]}<|im_end|>
<|im_start|>user
{question}<|im_end|>
<|im_start|>assistant
"""
    choice = generate(prompt, "root ::= [ABX]")
    if choice not in ("A", "B"):
        return UNKNOWN
    score, title, body = first if choice == "A" else second
    # Embeddings can put gross and net very close together.
    wording = question.casefold().replace("revenue", "sales")
    explicit = [item for item in (first, second) if item[1].casefold() in wording]
    # A feasibility question about profit needs the cost limitation even
    # when the question also names a revenue measure.
    if re.search(r"\bprofit(?:s|ability|able)?\b", wording):
        explicit = [item for item in (first, second) if item[1] == "Profit margin"]
        if not explicit:
            return UNKNOWN
    if len(explicit) > 1:
        return UNKNOWN
    if explicit:
        score, title, body = explicit[0]
    if score < 0.40 or first[0] - score > 0.10:
        return UNKNOWN
    return f"{title}\n{body}\n\nSource: knowledge.md / {title} (cosine similarity {score:.3f})"

