"""Compare the two local GGUF files on the existing Windows classifier."""
import csv
import ctypes as ct
from ctypes import wintypes
from statistics import mean, median
import subprocess
from threading import Event, Thread
from time import perf_counter
from unittest.mock import patch

from evaluate_model import CASES
from local_model import ROOT, classify, interpret


class Memory(ct.Structure):
    _fields_ = [("size", wintypes.DWORD), ("load", wintypes.DWORD),
                ("total", ct.c_ulonglong), ("available", ct.c_ulonglong),
                ("remaining", ct.c_ulonglong * 5)]


class Counters(ct.Structure):
    _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                ("peak", ct.c_size_t), ("remaining", ct.c_size_t * 7)]


def available():
    data = Memory()
    data.size = ct.sizeof(data)
    if not ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(data)):
        raise ct.WinError()
    return data.available // 1048576


def benchmark(model, question):
    original = subprocess.Popen
    minimum = available()
    peak = 0
    done = Event()

    def sample(process):
        nonlocal minimum, peak
        counters = Counters()
        while not done.is_set():
            minimum = min(minimum, available())
            if ct.windll.psapi.GetProcessMemoryInfo(
                wintypes.HANDLE(process._handle), ct.byref(counters), ct.sizeof(counters)
            ):
                peak = max(peak, counters.peak // 1048576)
            done.wait(0.05)

    def launch(command, **kwargs):
        command = command.copy()
        command[command.index("-m") + 1] = str(ROOT / model)
        process = original(command, **kwargs)
        watcher = Thread(target=sample, args=(process,), daemon=True)
        watcher.start()
        return process

    start = perf_counter()
    try:
        with patch("subprocess.Popen", launch):
            raw = classify(question)
    finally:
        done.set()
    elapsed = round(perf_counter() - start, 3)
    if not peak:
        raise RuntimeError("No memory measurements collected")
    return raw, interpret(question, raw), elapsed, peak, minimum


def run(label, filename):
    rows = []
    with open(f"benchmark-{label}.csv", "w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(["question", "expected", "raw", "checked", "seconds", "peak_MiB", "min_available_MiB"])
        for question, expected in CASES:
            row = (question, expected, *benchmark(filename, question))
            writer.writerow(row)
            output.flush()
            print(row, flush=True)
            rows.append(row)
    times = [r[4] for r in rows]
    print(label, "raw", sum(r[1] == r[2] for r in rows), "checked", sum(r[1] == r[3] for r in rows),
          "average", mean(times), "median", median(times), "peak", max(r[5] for r in rows),
          "min available", min(r[6] for r in rows), flush=True)


if __name__ == "__main__":
    run("0.5B", "model.gguf")
    run("1.5B", "qwen15.gguf")
