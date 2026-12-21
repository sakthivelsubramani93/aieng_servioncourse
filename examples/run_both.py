"""Run BOTH implementations on every sample request and compare (the 'sample execution results' deliverable).

  python -m examples.run_both                    # needs Ollama running
Writes outputs/<request>_<framework>.md, outputs/comparison_run.md and outputs/comparison_run.csv
"""
import time
import traceback

import pandas as pd

from examples._common import ROOT, args_parser, load_requests, setup


def main():
    a = args_parser(__doc__).parse_args()
    client, retriever = setup(a)
    from multiagent.common.checks import cited_sources
    from multiagent.crew import make_llm, run_crewai
    from multiagent.graph import run_langgraph

    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    rows = []
    for item in load_requests():
        for name in ("CrewAI", "LangGraph"):
            print(f"\n=== {item['id']} | {name} ===")
            t0 = time.perf_counter()
            try:
                if name == "CrewAI":
                    res = run_crewai(item["request"], retriever=retriever, llm=make_llm(client.model, client.host),
                                     max_revisions=a.max_revisions, verbose=a.verbose)
                else:
                    res = run_langgraph(item["request"], retriever=retriever, client=client,
                                        max_revisions=a.max_revisions)
            except Exception as e:                       # small models can fail; record it and carry on
                print("FAILED:", type(e).__name__, str(e)[:300])
                if a.verbose:
                    traceback.print_exc()
                rows.append({"request": item["id"], "framework": name, "status": f"FAILED ({type(e).__name__})",
                             "seconds": round(time.perf_counter() - t0, 1)})
                continue
            (out / f"{item['id']}_{name.lower()}.md").write_text(res.report_md)
            print(res.report_md)
            rows.append({"request": item["id"], "framework": name, "status": res.status, "revisions": res.revisions,
                         "llm_calls": res.llm_calls, "tokens_in": res.prompt_tokens, "tokens_out": res.completion_tokens,
                         "seconds": round(res.latency_s, 1), "requirements": len(res.spec.requirements),
                         "recommendations": len(res.notes.recommendations),
                         "sources_cited": len(cited_sources(res.notes)), "review_score": res.review.score,
                         "review_issues": len(res.review.issues)})
    df = pd.DataFrame(rows)
    print("\n" + df.to_string(index=False))
    df.to_csv(out / "comparison_run.csv", index=False)
    (out / "comparison_run.md").write_text(f"# CrewAI vs LangGraph: sample run\n\nModel: `{client.model}`\n\n"
                                           + df.to_markdown(index=False) + "\n")
    print("\nSaved outputs/comparison_run.md|csv and per-run reports")


if __name__ == "__main__":
    main()
