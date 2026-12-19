"""Offline demo of the agent LOOP, with no LLM and no Ollama.

The 'model' is a script of pre-written JSON actions, but the tools are REAL: the requirement parser,
the document search over data/knowledge_base, the calculator, and the citation check all run for real.
It shows the loop mechanics and trace format. The thoughts and the final wording are scripted by the
author of this repo, so this is NOT evidence of how a real model behaves. Use run_samples.py for that.

  python -m examples.offline_demo
"""
import json

from agent_foundations import (Agent, DEFAULT_KB, HybridRetriever, RuleBasedParser, ScriptedClient,
                               build_default_tools, load_chunks)
from examples._common import ROOT

QUESTION = ("We're building an integration that will make about 50,000 API calls per day. Our data must stay "
            "in the EU, we need webhooks, and our budget is $150 per month for 1 developer. "
            "Which Zentrix plan should we pick, and does it fit?")


def act(action, thought, **args):
    return json.dumps({"thought": thought, "action": action, "args": args})


SCRIPT = [
    json.dumps({"steps": ["Parse the requirements (parse_requirements)",
                          "Search plan quotas and prices, data regions, and webhooks (search_documents)",
                          "Compute the monthly cost (calculate)", "Answer with citations"]}),
    act("parse_requirements", "The user listed volume, region, a feature and a budget, so structure them first.",
        text=QUESTION),
    act("search_documents", "Check which plan covers this request volume and what overage costs.",
        query="Pro plan included requests overage price"),
    act("search_documents", "Check whether EU data residency exists.", query="data residency regions"),
    act("search_documents", "Check that webhooks are supported.", query="webhook events delivery"),
    act("calculate", "50,000/day x 30 = 1.5M requests. Pro includes 500k; overage is $0.08 per 1,000; plus $29 for 1 seat.",
        expression="29 + (50000 * 30 - 500000) / 1000 * 0.08"),
    act("final_answer", "All requirements checked against the docs.",
        answer=("Recommended: Pro. Volume: about 1.5M requests/month exceeds Pro's 500,000 included, so overage applies "
                "at $0.08 per 1,000, which gives about $109/month in total with 1 seat, within your $150 budget "
                "[02_pricing_plans.md#overage-and-upgrades]. Data residency: eu-west is available "
                "[07_security_compliance.md#data-residency]. Webhooks: supported "
                "[06_webhooks.md#events-and-delivery]."),
        sources=["02_pricing_plans.md#overage-and-upgrades", "07_security_compliance.md#data-residency",
                 "06_webhooks.md#events-and-delivery"]),
]


def main():
    retriever = HybridRetriever(load_chunks(DEFAULT_KB), llm=None, mode="lexical")
    tools = build_default_tools(retriever, RuleBasedParser(), DEFAULT_KB)
    agent = Agent(ScriptedClient(list(SCRIPT)), tools, plan=True)
    state = agent.run(QUESTION)
    print(state.pretty(obs_chars=400))
    banner = ("# Example trace (scripted model, real tools)\n\n> **Not real model output.** The 'model' replies "
              "were pre-written by the repo author to illustrate the agent loop. The tool results, calculation "
              "and citation check are real. Generate genuine outputs with `python -m examples.run_samples`.\n\n")
    (ROOT / "outputs").mkdir(exist_ok=True)
    (ROOT / "outputs" / "example_scripted_trace.md").write_text(
        banner + "```text\n" + state.pretty(obs_chars=500) + "\n```\n")
    print("\nSaved outputs/example_scripted_trace.md")
    assert state.status == "finished" and not state.warnings, "scripted demo should pass the citation check"


if __name__ == "__main__":
    main()
