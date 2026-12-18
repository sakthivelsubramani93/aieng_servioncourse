"""Turn evaluation results into files a person reads: Markdown report, JSON, and a CSV sheet for manual review."""
import csv
import json
from pathlib import Path

PCT = lambda v: "n/a" if v is None else f"{v:.2f}"

HEADLINE = [("retrieval_precision", "Retrieval precision@k"), ("retrieval_recall", "Context recall"),
            ("context_precision", "Context precision (rank-aware)"), ("hit_rate", "Hit rate"), ("mrr", "MRR"),
            ("faithfulness", "Faithfulness (heuristic)"), ("answer_relevancy", "Answer relevancy (heuristic)"),
            ("answer_correct_strict", "Answer correct (all key facts)"), ("citation_precision", "Citation precision"),
            ("citation_recall", "Citation recall"), ("false_refusal_rate", "False refusals (lower is better)"),
            ("correct_refusal_rate", "Correct refusals on unanswerable")]


def summary_table(result: dict) -> str:
    a = result["aggregate"]
    lines = ["| Metric | Score |", "|---|---|"] + [f"| {label} | {PCT(a.get(key))} |" for key, label in HEADLINE]
    for key, label in (("judge_faithfulness", "Faithfulness (LLM judge)"), ("judge_relevancy", "Relevancy (LLM judge)"),
                       ("judge_correctness", "Correctness (LLM judge)")):
        if key in a:
            lines.append(f"| {label} | {PCT(a[key])} |")
    return "\n".join(lines)


def to_markdown(result: dict, title: str = "RAG evaluation report") -> str:
    c, rows = result["config"], result["rows"]
    out = [f"# {title}", "",
           f"Config: mode=`{c['mode']}` top_k={c['top_k']} chunk_size={c['chunk_size']} embedder=`{c['embedder']}` "
           f"generator=`{c['generator']}` gate(cos>={c['min_vector_score']}, coverage>={c['min_coverage']}) "
           f"chunks={c['chunks_in_index']}",
           f"Questions: {result['aggregate']['n_answerable']} answerable + {result['aggregate']['n_unanswerable']} unanswerable.", "",
           "## Scores", "", summary_table(result), "", "## By question type", "",
           "| Type | n | Recall | Precision | MRR | Answer correct / refused |", "|---|---|---|---|---|---|"]
    for cat, v in sorted(result["by_category"].items()):
        out.append(f"| {cat} | {v['n']} | {PCT(v['recall'])} | {PCT(v['precision'])} | {PCT(v['mrr'])} | {PCT(v['answer_correct'])} |")
    out += ["", "## Diagnosis counts", "", ", ".join(f"**{k}**: {v}" for k, v in sorted(result["diagnosis"].items())), "",
            "## Per question", "", "| id | type | diagnosis | recall | prec@k | first rel. rank | faithful | facts | why |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["answerable"]:
            rt = r["retrieval"]
            out.append(f"| {r['id']} | {r['category']} | {r['diagnosis']} | {PCT(rt['recall'])} | {PCT(rt['precision'])} | "
                       f"{rt['first_relevant_rank'] or '-'} | {PCT(r['faithfulness'])} | {PCT(r['fact_recall'])} | {r['why']} |")
        else:
            out.append(f"| {r['id']} | {r['category']} | {r['diagnosis']} | - | - | - | - | - | {r['why']} |")
    bad = [r for r in rows if r["diagnosis"] != "PASS"]
    out += ["", f"## Failures and near-misses ({len(bad)})", ""]
    if not bad:
        out.append("None.")
    for r in bad:
        out += [f"### {r['id']} ({r['category']}): {r['diagnosis']}", f"- Question: {r['question']}", f"- Answer: {r['answer']}",
                f"- Expected: {r['expected_answer']}", f"- Why: {r['why']}",
                "- Retrieved: " + "; ".join(f"{x['rank']}. {x['file']}" + (f" p.{x['page']}" if x['page'] else "") + f" > {x['section']}"
                                            + (" [relevant]" if x["relevant"] else "") for x in r["retrieved"]), ""]
    return "\n".join(out) + "\n"


def review_sheet(result: dict, path: Path) -> None:
    """CSV for MANUAL evaluation: a person fills the empty columns (1 = bad ... 5 = good), then compares with the metrics."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "question", "expected_answer", "system_answer", "sources_used", "auto_diagnosis",
                    "human_retrieval_1to5", "human_faithfulness_1to5", "human_relevancy_1to5", "human_correct_yes_no", "notes"])
        for r in result["rows"]:
            src = "; ".join(f"{x['file']}" + (f" p.{x['page']}" if x["page"] else "") + f" > {x['section']}" for x in r["retrieved"])
            w.writerow([r["id"], r["question"], r["expected_answer"], r["answer"], src, r["diagnosis"], "", "", "", "", ""])


def write_reports(result: dict, out_dir: str | Path, stem: str = "eval", title: str = "RAG evaluation report") -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"json": out / f"{stem}_results.json", "md": out / f"{stem}_report.md", "csv": out / f"{stem}_manual_review_sheet.csv"}
    paths["json"].write_text(json.dumps(result, indent=1, default=str))
    paths["md"].write_text(to_markdown(result, title))
    review_sheet(result, paths["csv"])
    return {k: str(v) for k, v in paths.items()}
