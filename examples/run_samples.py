"""Run all sample queries through the agent and save outputs (the 'sample queries and responses' deliverable).

  python -m examples.run_samples --retrieval hybrid
Writes outputs/agent_samples.md and outputs/agent_samples.json
"""
import json

from examples._common import ROOT, common_args, load_samples, make_agent


def evaluate(sample, state):
    used = set(state.tools_used)
    checks = {"tools_ok": set(sample.get("expect_tools_include", [])) <= used
                          and not (set(sample.get("expect_tools_exclude", [])) & used)}
    if sample.get("expect_any"):
        text = state.answer.lower().replace("\u2019", "'")
        checks["answer_ok"] = any(k.lower() in text for k in sample["expect_any"])
    return checks


def main():
    args = common_args(__doc__).parse_args()
    agent, _, _ = make_agent(args)
    results, md = [], [f"# Agent sample outputs\n\nModel: `{agent.llm.model}` | retrieval: `{args.retrieval}` | parser: `{args.parser}`\n",
                       "Checks are simple heuristics (expected tools used, expected keyword present). Read the answers yourself.\n"]
    for s in load_samples():
        if not s.get("continues"):
            agent.reset()                       # fresh memory unless this is a follow-up turn
        print(f"\n=== {s['id']} ===")
        state = agent.run(s["question"])
        checks = evaluate(s, state)
        print(state.pretty())
        print("CHECKS:", checks)
        results.append({"id": s["id"], "question": s["question"], "checks": checks, **state.to_dict()})
        md += [f"\n## {s['id']}\n\n**Question:** {s['question']}\n", f"*Why:* {s['why']}\n",
               f"**Plan:** {' -> '.join(state.plan) or '(none)'}\n",
               "**Steps:**\n" + "\n".join(f"{x.n}. `{x.action}` {json.dumps(x.args, ensure_ascii=False)[:160]}" for x in state.steps),
               f"\n**Answer:** {state.answer}\n", f"**Sources:** {', '.join(state.sources) or '-'}\n",
               f"`status={state.status} tools={dict(state.tools_used)} llm_calls={state.llm_calls} "
               f"tokens={state.prompt_tokens}+{state.completion_tokens} time={state.latency_s:.1f}s checks={checks}`\n"]
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (out / "agent_samples.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    (out / "agent_samples.md").write_text("\n".join(md))
    passed = sum(all(r["checks"].values()) for r in results)
    print(f"\nSaved outputs/agent_samples.md|json   checks passed: {passed}/{len(results)}")


if __name__ == "__main__":
    main()
