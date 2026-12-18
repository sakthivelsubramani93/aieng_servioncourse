"""
Evaluate the pipeline on eval/qa.json. This is how you know a change (chunk size, thresholds, prompt, model) helped.

    python scripts/run_eval.py                 # compares vector, keyword and hybrid retrieval
    python scripts/run_eval.py --mode hybrid --verbose
    python scripts/run_eval.py --out sample_outputs/eval_report.md

Metrics
  retrieval hit@k    answerable questions whose expected file (and page, if given) is among the retrieved chunks
  MRR                mean of 1/rank of the first correct chunk
  answer correct     the answer contains the expected fact (substring match on `must_contain`)
  cited              answer has at least one valid citation and passes the grounding checks
  refused correctly  unanswerable questions where the system declined instead of making something up
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rag import build_pipeline  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--mode", choices=["vector", "keyword", "hybrid", "all"], default="all")
ap.add_argument("--k", type=int, default=4)
ap.add_argument("--verbose", action="store_true")
ap.add_argument("--out", help="write a markdown report to this path")
a = ap.parse_args()

pipe = build_pipeline()
qa = json.loads((ROOT / "eval" / "qa.json").read_text())
modes = ["vector", "keyword", "hybrid"] if a.mode == "all" else [a.mode]
lines, summary = [], {}


def is_expected(chunk, q) -> bool:
    if chunk.filename not in q["expected_files"]:
        return False
    return not q.get("expected_pages") or chunk.page in q["expected_pages"]


for mode in modes:
    hits_n = mrr = correct = cited = 0
    ans_n = neg_n = refused_ok = 0
    hard_ok = hard_n = 0
    rows = []
    for q in qa:
        hits = pipe.retriever.retrieve(q["question"], a.k, mode)
        res = pipe.ask(q["question"], top_k=a.k, mode=mode)
        if q["answerable"]:
            ans_n += 1
            rank = next((h.rank for h in hits if is_expected(h.chunk, q)), None)
            hits_n += rank is not None
            mrr += 1 / rank if rank else 0
            ok = all(f.lower() in res["answer"].lower() for f in q["must_contain"]) and not res["grounding"]["refused"]
            correct += ok
            good_cite = res["grounding"]["passed"] and bool(res["grounding"]["citations_used"])
            cited += good_cite
            rows.append((q["id"], "answerable", f"rank {rank}" if rank else "MISS", "ok" if ok else "WRONG", "ok" if good_cite else "FLAGGED", q["question"]))
        else:
            neg_n += 1
            refused = res["grounding"]["refused"]
            refused_ok += refused
            if q.get("kind", "").startswith("hard"):
                hard_n += 1
                hard_ok += refused
            rows.append((q["id"], "unanswerable", "-", "refused" if refused else "ANSWERED", "-", q["question"]))
    summary[mode] = dict(hit=hits_n / ans_n, mrr=mrr / ans_n, correct=correct / ans_n, cited=cited / ans_n,
                         refused=refused_ok / neg_n, hard=f"{hard_ok}/{hard_n}")
    if a.verbose:
        print(f"\n--- {mode} ---")
        for r in rows:
            print(f"  {r[0]}  {r[1]:<12} retrieval={r[2]:<8} answer={r[3]:<9} citations={r[4]:<8} {r[5][:60]}")

hdr = f"{'mode':<9}{'hit@'+str(a.k):>8}{'MRR':>7}{'answer correct':>16}{'cited & grounded':>18}{'refused correctly':>19}{'(hard negative)':>17}"
lines += [f"Embedder: {pipe.embedder.name} | LLM: {pipe.generator.provider} | {sum(q['answerable'] for q in qa)} answerable + "
          f"{sum(not q['answerable'] for q in qa)} unanswerable questions\n", hdr, "-" * len(hdr)]
for m, s in summary.items():
    lines.append(f"{m:<9}{s['hit']:>8.2f}{s['mrr']:>7.2f}{s['correct']:>16.2f}{s['cited']:>18.2f}{s['refused']:>19.2f}{s['hard']:>17}")
text = "\n".join(lines)
print("\n" + text)
if a.out:
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("```\n" + text + "\n```\n")
    print(f"\nwrote {a.out}")
