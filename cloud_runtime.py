"""Install verified CPU inference assets on demand in a disposable cloud worker."""
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
from threading import Lock
from urllib.request import urlopen

from local_model import ROOT

capacity = Lock()
RUNTIME = "https://github.com/ggml-org/llama.cpp/releases/download/b13580/llama-b13580-bin-ubuntu-x64.tar.gz"
DIGEST = "5efec2ff414a3d3ff1755a158a8332442ebd272bcf3e50a6995298c33d4fa05d"


def download(url, name, expected):
    path = ROOT / name
    if path.exists():
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() == expected.lower():
                return path
    partial = path.with_suffix(".part")
    digest = hashlib.sha256()
    with urlopen(url, timeout=90) as response, partial.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != expected.lower():
        raise RuntimeError("Unexpected asset checksum.")
    partial.replace(path)
    return path


@lru_cache(maxsize=2)
def prepare(glossary):
    ROOT.mkdir(exist_ok=True)
    for name, url, sha in ASSETS:
        if glossary or name == "model.gguf":
            download(url, name, sha)
    if os.name != "nt":
        archive = download(RUNTIME, "runtime.tar.gz", DIGEST)
        target = ROOT / "llama-b13580"
        binary = target / "llama-completion"
        if not binary.is_file() or not (target / ".verified").exists():
            with tarfile.open(archive, "r:gz") as files:
                files.extractall(ROOT, filter="data")
            binary.chmod(0o755)
            subprocess.run([str(binary), "--version"], check=True, capture_output=True, timeout=25)
            (target / ".verified").touch()
        os.environ["RETAIL_LLAMA"] = str(binary)


ASSETS = [
    ("model.gguf",
     "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf",
     "6eb923e7d26e9cea28811e1a8e852009b21242fb157b26149d3b188f3a8c8653"),
    ("minilm.onnx",
     "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model_quint8_avx2.onnx",
     "B941BF19F1F1283680F449FA6A7336BB5600BDCD5F84D10DDC5CD72218A0FD21"),
    ("tokenizer.json",
     "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json",
     "BE50C3628F2BF5BB5E3A7F17B1F74611B2561A3A27EEAB05E5AA30F411572037"),
]
