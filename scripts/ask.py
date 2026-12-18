"""
Ask the pipeline a question from the command line.

    python scripts/ask.py "How many days of annual leave do I get?"
    python scripts/ask.py "How long is customer data kept?" --debug      # also prints the exact prompt sent to the model
    python scripts/ask.py "..." --mode vector
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag import build_pipeline  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("question")
ap.add_argument("--mode", choices=["vector", "keyword", "hybrid"], default="hybrid")
ap.add_argument("-k", type=int, default=None)
ap.add_argument("--debug", action="store_true")
ap.add_argument("--json", action="store_true", help="print the raw JSON response")
a = ap.parse_args()

pipe = build_pipeline()
r = pipe.ask(a.question, top_k=a.k, mode=a.mode, debug=a.debug)
if a.json:
    print(json.dumps(r, indent=2))
    sys.exit(0)

print(f"\nQ: {r['question']}\n")
print(f"A: {r['answer']}\n")
print(f"   [{r['provider']['name']} | retrieval={r['retrieval']['mode']} | "
      f"{r['retrieval']['used_in_context']} chunks in context | {r['timings_ms']['total']} ms]")
if r["citations"]:
    print("\nSources:")
    for c in r["citations"]:
        loc = c["file"] + (f", page {c['page']}" if c["page"] else "") + (f", section '{c['section']}'" if c["section"] else "")
        mark = "cited" if c["cited_in_answer"] else "retrieved, not cited"
        print(f"  [{c['ref']}] {loc}  ({mark}, vector score {c['scores']['vector']})")
        if c["evidence"]:
            print(f"       evidence: \"{c['evidence']}\"")
g = r["grounding"]
print(f"\nGrounding check: {'PASSED' if g['passed'] else 'FLAGGED'}"
      + (f" | invalid citations: {g['invalid_citations']}" if g["invalid_citations"] else "")
      + (f" | uncited: {len(g['uncited_sentences'])}" if g["uncited_sentences"] else "")
      + (f" | unsupported: {len(g['unsupported_sentences'])}" if g["unsupported_sentences"] else ""))
if a.debug:
    print("\n----- SYSTEM PROMPT -----\n" + r["debug"]["system_prompt"])
    print("\n----- USER PROMPT -----\n" + r["debug"]["user_prompt"])
