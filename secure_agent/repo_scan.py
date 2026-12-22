"""Fail if a hard-coded secret is committed. Usage: python -m secure_agent.repo_scan"""
import re, sys
from pathlib import Path
from .detectors import SECRETS

def scan(root="."):
    hits = []
    for p in Path(root).rglob("*"):
        if p.suffix in {".py", ".json", ".md", ".ipynb", ".env", ".yml", ".csv"} or p.name == ".env":
            text = p.read_text(errors="ignore")
            hits += [(str(p), k) for k, rx in SECRETS.items() if k != "PASSWORD" and re.search(rx, text)]
    return hits

if __name__ == "__main__":
    found = scan()
    print(found or "No hard-coded secrets found")
    sys.exit(bool(found))
