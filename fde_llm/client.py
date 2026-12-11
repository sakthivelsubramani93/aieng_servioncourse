"""Minimal Ollama client used by all scripts (requests only, no SDK needed)."""
import os
import time
from pathlib import Path

import numpy as np
import requests

_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA = _host if _host.startswith("http") else f"http://{_host}"
MODEL = os.getenv("LLM_MODEL", "llama3.2:3b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def wait_for_server(timeout=30):
    """Return True once the Ollama server answers, else raise."""
    for _ in range(timeout):
        try:
            requests.get(OLLAMA, timeout=1)
            return True
        except requests.RequestException:
            time.sleep(1)
    raise RuntimeError(
        f"Ollama server not reachable at {OLLAMA}. Start it with `ollama serve` "
        f"and pull models: `ollama pull {MODEL}` and `ollama pull {EMBED_MODEL}`."
    )


def chat_raw(prompt=None, system=None, messages=None, model=None, temperature=0.7,
             top_p=0.9, max_tokens=256, seed=None, fmt=None, tools=None, num_ctx=None):
    """Call /api/chat and return the full JSON response."""
    if messages is None:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
    options = {"temperature": temperature, "top_p": top_p, "num_predict": max_tokens}
    if seed is not None:
        options["seed"] = seed
    if num_ctx:
        options["num_ctx"] = num_ctx
    body = {"model": model or MODEL, "messages": messages, "stream": False, "options": options}
    if fmt:
        body["format"] = fmt
    if tools:
        body["tools"] = tools
    r = requests.post(f"{OLLAMA}/api/chat", json=body, timeout=600)
    r.raise_for_status()
    return r.json()


def ask(prompt=None, **kw):
    """Return only the text of the reply."""
    return chat_raw(prompt, **kw)["message"]["content"].strip()


def embed(texts, model=None):
    r = requests.post(f"{OLLAMA}/api/embed",
                      json={"model": model or EMBED_MODEL, "input": texts}, timeout=300)
    r.raise_for_status()
    return np.array(r.json()["embeddings"])


def cosine(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def save_df(name, df):
    """Save a DataFrame to results/<name>.csv and return the path."""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"Saved {path}")
    return path
