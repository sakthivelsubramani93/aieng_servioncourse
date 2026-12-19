"""Ask from the terminal; sources are shown under every answer.
  python scripts/ask.py "How many days of annual leave do full-time employees get?"
  python scripts/ask.py "How long is data kept?" --filter doc_type=standard
  python scripts/ask.py "What is the capital of France?"        # clear no-answer with a reason
  options: --strategy fixed|recursive|heading|semantic  --no-fallback  --mode vector|keyword|hybrid  --debug  --json
"""
import argparse
import json

import _bootstrap  # noqa: F401
from rag import build_pipeline, get_settings
from rag.display import render_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--mode", default="hybrid", choices=["vector", "keyword", "hybrid"])
    ap.add_argument("--filter", action="append", default=[], metavar="KEY=VALUE", help="e.g. doc_type=faq (repeatable; comma = one of)")
    ap.add_argument("--strategy", choices=["fixed", "recursive", "heading", "semantic"])
    ap.add_argument("--no-fallback", action="store_true")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    where = {k: (v.split(",") if "," in v else v) for k, v in (f.split("=", 1) for f in a.filter)} or None
    pipe = build_pipeline(get_settings(**({"chunk_strategy": a.strategy} if a.strategy else {})))
    r = pipe.ask(a.question, mode=a.mode, where=where, fallback=False if a.no_fallback else None, debug=a.debug)
    print(json.dumps(r, indent=2, default=str) if a.json else render_text(r))
    if a.debug and not a.json:
        print("\n--- prompt sent to the model ---\n" + r["debug"]["user_prompt"])


if __name__ == "__main__":
    main()
