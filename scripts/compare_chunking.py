"""Compare chunking strategies on the SAME knowledge base and the SAME golden questions.

  python scripts/compare_chunking.py                 # writes sample_outputs/chunking_comparison.md (+ .json, chunk_examples.md)
  python scripts/compare_chunking.py --sizes 300 700 --strategies fixed heading

Fallbacks are switched OFF here so the numbers isolate the effect of where the cuts fall. For every (strategy, size):
  chunks / avg chars      how the document was cut
  evidence intact         share of gold evidence quotes that survive inside ONE chunk (a cut through the answer sentence loses it)
  recall, precision@k, context precision, MRR       retrieval quality (evalkit)
  correct                 answers containing all key facts (offline extractive generator: indicative only)
  recall (test)           recall on the 12 held-out questions only
"""
import argparse
import json
import tempfile
from pathlib import Path

import _bootstrap
from evalkit import evaluate, load_golden
from evalkit import metrics as M
from evalkit.runner import aggregate
from rag import build_pipeline, get_settings
from rag.chunking import STRATEGIES, chunk_document
from rag.embedder import build_embedder
from rag.loaders import load_pages
from rag.textutil import content_tokens

ROOT = _bootstrap.ROOT


def evidence_intact(chunks, golden) -> float:
    quotes = [e for g in golden if g["answerable"] for e in g["gold_evidence"]]
    ok = 0
    for e in quotes:
        qt = set(content_tokens(e["quote"]))
        ok += any(M._same_place(c, e) and M._containment(qt, set(content_tokens(c.text))) >= 0.9 for c in chunks)
    return ok / len(quotes) if quotes else 0.0


def run_cell(golden, strategy, size, fallbacks=False, tune_only=False):
    with tempfile.TemporaryDirectory() as tmp:
        pipe = build_pipeline(get_settings(index_dir=tmp, chunk_strategy=strategy, chunk_size=size,
                                           chunk_overlap=min(80, size // 5), fallbacks=fallbacks))
        r = evaluate(pipe, golden)
    sizes = [len(c.text) for c in pipe.index.chunks]
    test = aggregate([x for x in r["rows"] if x["id"].startswith("h")])
    ext = {g["id"]: Path(g["gold_evidence"][0]["file"]).suffix for g in golden if g["gold_evidence"]}
    by_type = {}
    for e in sorted(set(ext.values())):
        rs = [x for x in r["rows"] if ext.get(x["id"]) == e]
        by_type[e] = {"n": len(rs), "recall": M.mean(x["retrieval"]["recall"] for x in rs),
                      "correct": M.mean(float(x["fact_recall"] == 1.0) for x in rs)}
    return {"strategy": strategy, "size": size, "chunks": len(sizes), "avg_chars": sum(sizes) / len(sizes), "by_type": by_type,
            "intact": evidence_intact(pipe.index.chunks, golden), "agg": r["aggregate"], "test": test, "diagnosis": r["diagnosis"]}


def fmt(v):
    return "n/a" if v is None else f"{v:.2f}"


def examples(embedder_name: str) -> str:
    """The same passage cut by all four strategies, so the difference is visible, not just a number."""
    kb = ROOT / "kb" / "support_playbook.txt"
    pages = load_pages(kb.name, kb.read_bytes())
    emb = build_embedder(get_settings(embedder=embedder_name))
    out = ["# Same text, four strategies", "",
           "Document: `support_playbook.txt` (plain prose, no headings), size=300. `|` marks where a chunk ends.", ""]
    for st in STRATEGIES:
        cs = chunk_document(kb.name, pages, 300, 40, st, emb)
        pick = [c for c in cs if "refund" in c.text.lower()][:3]
        out += [f"## {st} ({len(cs)} chunks)", ""]
        for c in pick:
            out.append(f"- `{c.chunk_id}` ({len(c.text)} chars): ..." + c.text.replace("\n", " ⏎ ") + "...  |")
        out.append("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategies", nargs="+", default=list(STRATEGIES), choices=STRATEGIES)
    ap.add_argument("--sizes", nargs="+", type=int, default=[200, 350, 700, 1200])
    ap.add_argument("--golden", default=str(ROOT / "golden" / "golden_v2.json"))
    ap.add_argument("--out", default=str(ROOT / "sample_outputs"))
    a = ap.parse_args()
    golden = load_golden(a.golden)
    base = get_settings()
    rows = [run_cell(golden, st, sz) for sz in a.sizes for st in a.strategies]

    md = [f"# Chunking strategy comparison", "",
          f"embedder=`{base.embedder}`, generator=`{base.resolved_llm}`, hybrid retrieval, top_k={base.top_k}, fallbacks off, "
          f"{len(golden)} questions ({sum(g['answerable'] for g in golden)} answerable; ids h01-h12 are the held-out test split). "
          "One question moves a rate by about 0.04, so differences smaller than that are noise.", "",
          "| size | strategy | chunks | avg chars | evidence intact | recall | prec@k | ctx prec | MRR | correct | recall (test) | false answers |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        g, t = r["agg"], r["test"]
        md.append(f"| {r['size']} | {r['strategy']} | {r['chunks']} | {r['avg_chars']:.0f} | {fmt(r['intact'])} | {fmt(g['retrieval_recall'])} | "
                  f"{fmt(g['retrieval_precision'])} | {fmt(g['context_precision'])} | {fmt(g['mrr'])} | {fmt(g['answer_correct_strict'])} | "
                  f"{fmt(t['retrieval_recall'])} | {r['diagnosis'].get('FALSE_ANSWER', 0)} |")
    # average over sizes: a steadier summary than any single cell
    md += ["", "## Average over the sizes above", "", "| strategy | evidence intact | recall | prec@k | ctx prec | MRR | correct |", "|---|---|---|---|---|---|---|"]
    for st in a.strategies:
        rs = [r for r in rows if r["strategy"] == st]
        avg = lambda f: sum(f(r) for r in rs) / len(rs)
        md.append(f"| {st} | {avg(lambda r: r['intact']):.2f} | {avg(lambda r: r['agg']['retrieval_recall']):.2f} | "
                  f"{avg(lambda r: r['agg']['retrieval_precision']):.2f} | {avg(lambda r: r['agg']['context_precision']):.2f} | "
                  f"{avg(lambda r: r['agg']['mrr']):.2f} | {avg(lambda r: r['agg']['answer_correct_strict']):.2f} |")
    md += ["", "## By type of source document (average over sizes)", "",
           "`.md` = headed Markdown, `.txt` = the unstructured playbook (no headings), `.pdf` = 3-page PDF. Gold evidence decides the type.", "",
           "| strategy | .md recall | .md correct | .txt recall | .txt correct | .pdf recall | .pdf correct |", "|---|---|---|---|---|---|---|"]
    for st in a.strategies:
        rs = [r for r in rows if r["strategy"] == st]
        cells = []
        for e in (".md", ".txt", ".pdf"):
            cells += [fmt(sum(r["by_type"][e]["recall"] for r in rs) / len(rs)), fmt(sum(r["by_type"][e]["correct"] for r in rs) / len(rs))]
        md.append(f"| {st} | " + " | ".join(cells) + " |")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "chunking_comparison.md").write_text("\n".join(md) + "\n")
    (out / "chunking_comparison.json").write_text(json.dumps(rows, indent=1, default=str))
    (out / "chunk_examples.md").write_text(examples(base.embedder) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
