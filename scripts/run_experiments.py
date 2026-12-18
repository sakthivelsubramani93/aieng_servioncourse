"""Change ONE thing at a time and see what it does to the metrics. This is how you turn a score into a decision.

  python scripts/run_experiments.py                 # writes sample_outputs/experiments.md and experiments.json
Sweeps: retrieval mode, top_k, chunk size, relevance-gate thresholds.
"""
import argparse
import json
import tempfile

import _bootstrap
from evalkit import evaluate, load_golden
from rag import build_pipeline, get_settings

ROOT = _bootstrap.ROOT
COLS = [("retrieval_recall", "recall"), ("retrieval_precision", "prec@k"), ("context_precision", "ctx prec"), ("mrr", "MRR"),
        ("answer_correct_strict", "correct"), ("false_refusal_rate", "false refusal"), ("correct_refusal_rate", "correct refusal")]


def run(golden, mode="hybrid", **overrides) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        pipe = build_pipeline(get_settings(index_dir=tmp, **overrides))
        r = evaluate(pipe, golden, mode=mode, top_k=overrides.get("top_k"))
    return {"aggregate": r["aggregate"], "diagnosis": r["diagnosis"], "chunks": r["config"]["chunks_in_index"]}


def table(title: str, label: str, runs: list[tuple[str, dict]]) -> str:
    out = [f"### {title}", "", f"| {label} | chunks | " + " | ".join(c[1] for c in COLS) + " | diagnosis |", "|---|---|" + "---|" * (len(COLS) + 1)]
    for name, r in runs:
        cells = " | ".join("n/a" if r["aggregate"][k] is None else f"{r['aggregate'][k]:.2f}" for k, _ in COLS)
        diag = ", ".join(f"{k} {v}" for k, v in sorted(r["diagnosis"].items()) if k != "PASS") or "all pass"
        out.append(f"| {name} | {r['chunks']} | {cells} | {diag} |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "sample_outputs"))
    a = ap.parse_args()
    golden = load_golden(ROOT / "golden" / "golden_dataset.json")
    base = get_settings()
    sections, raw = [], {}

    def sweep(key, title, label, items):
        runs = [(str(name), run(golden, **kw)) for name, kw in items]
        raw[key] = {n: r for n, r in runs}
        sections.append(table(title, label, runs))

    sweep("mode", "A. Retrieval mode (top_k=4)", "mode", [(m, {"mode": m}) for m in ("keyword", "vector", "hybrid")])
    sweep("top_k", "B. How many chunks (top_k)", "top_k", [(k, {"top_k": k}) for k in (1, 2, 3, 4, 6)])
    sweep("chunk", "C. Chunk size (characters)", "chunk_size", [(s, {"chunk_size": s, "chunk_overlap": min(80, s // 5)}) for s in (200, 400, 700, 1200)])
    sweep("vec_gate", "D. Gate: minimum cosine similarity (coverage fixed)", "min_vector_score",
          [(v, {"min_vector_score": v}) for v in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40)])
    sweep("cov_gate", "E. Gate: minimum query-term coverage (cosine fixed)", "min_coverage",
          [(v, {"min_coverage": v}) for v in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8)])
    header = (f"# Experiments: one change at a time\n\nembedder=`{base.embedder}`, generator=`{base.resolved_llm}`, "
              f"golden set of {len(golden)} questions. Defaults: hybrid, top_k={base.top_k}, chunk_size={base.chunk_size}, "
              f"min_vector_score={base.min_vector_score}, min_coverage={base.min_coverage}.\n\n"
              "`prec@k` is capped at 1/k when a question has one relevant chunk, so compare it across rows, not against 1.0.\n\n")
    from pathlib import Path
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "experiments.md").write_text(header + "\n".join(sections))
    (out / "experiments.json").write_text(json.dumps(raw, indent=1))
    print(header + "\n".join(sections))


if __name__ == "__main__":
    main()
