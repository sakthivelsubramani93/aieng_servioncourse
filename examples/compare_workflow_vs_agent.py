"""Workflow vs agent on the same questions: steps, LLM calls, tokens, time, answer.

  python -m examples.compare_workflow_vs_agent
Writes outputs/workflow_vs_agent.csv
"""
import pandas as pd

from agent_foundations import run_workflow
from examples._common import ROOT, common_args, load_samples, make_agent


def main():
    args = common_args(__doc__).parse_args()
    agent, retriever, parser = make_agent(args)
    rows = []
    for s in [x for x in load_samples() if not x.get("continues")]:
        agent.reset()
        a = agent.run(s["question"])
        w = run_workflow(agent.llm, parser, retriever, s["question"])
        rows.append({"id": s["id"],
                     "agent_tools": sum(a.tools_used.values()), "agent_llm_calls": a.llm_calls,
                     "agent_tokens": a.prompt_tokens + a.completion_tokens, "agent_s": round(a.latency_s, 1),
                     "workflow_tools": len(w.steps) - 1, "workflow_llm_calls": w.llm_calls,
                     "workflow_tokens": w.prompt_tokens + w.completion_tokens, "workflow_s": round(w.latency_s, 1),
                     "agent_answer": a.answer, "workflow_answer": w.answer})
        print(rows[-1]["id"], "done")
    df = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(df.drop(columns=["agent_answer", "workflow_answer"]).to_string(index=False))
    (ROOT / "outputs").mkdir(exist_ok=True)
    df.to_csv(ROOT / "outputs" / "workflow_vs_agent.csv", index=False)
    print("\nSaved outputs/workflow_vs_agent.csv")


if __name__ == "__main__":
    main()
