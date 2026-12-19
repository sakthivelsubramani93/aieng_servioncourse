"""Checks the golden set itself: every gold quote must exist verbatim (whitespace-insensitive) in its source file/page.
A golden set with a wrong reference silently corrupts every score, so run this after every edit."""
import json
import re
import sys

import _bootstrap  # noqa: F401
from rag.config import get_settings
from rag.loaders import load_pages

ROOT = _bootstrap.ROOT
squash = lambda s: re.sub(r"\s+", " ", s).strip().lower()


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "golden" / "golden_v2.json")
    data = json.loads(open(path).read())
    kb = get_settings().kb_dir
    pages: dict[str, list] = {}
    problems, ids = [], set()
    for g in data["questions"]:
        if g["id"] in ids:
            problems.append(f"{g['id']}: duplicate id")
        ids.add(g["id"])
        for key in ("question", "expected_answer", "category"):
            if not g.get(key):
                problems.append(f"{g['id']}: missing {key}")
        if g["answerable"] and (not g["gold_evidence"] or not g["key_facts"]):
            problems.append(f"{g['id']}: answerable question needs gold_evidence and key_facts")
        if not g["answerable"] and g["gold_evidence"]:
            problems.append(f"{g['id']}: unanswerable question must not have gold_evidence")
        for e in g["gold_evidence"]:
            if e["file"] not in pages:
                path = f"{kb}/{e['file']}"
                try:
                    pages[e["file"]] = load_pages(e["file"], open(path, "rb").read())
                except OSError:
                    problems.append(f"{g['id']}: file not found {path}")
                    continue
            hay = [p for p in pages[e["file"]] if not e.get("page") or p.number == e["page"]]
            if not any(squash(e["quote"]) in squash(p.text) for p in hay):
                problems.append(f"{g['id']}: quote not found in {e['file']}" + (f" page {e['page']}" if e.get("page") else "") + f": {e['quote'][:60]}...")
    n = len(data["questions"])
    answerable = sum(g["answerable"] for g in data["questions"])
    print(f"{n} questions ({answerable} answerable, {n - answerable} unanswerable)")
    for p in problems:
        print("PROBLEM:", p)
    print("golden set OK" if not problems and n >= 15 else "golden set has problems" if problems else f"warning: only {n} questions")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
