"""Offline demo: both frameworks, no LLM, no Ollama, no internet.

A local scripted server replaces the model. The scripted replies are WRITTEN BY THE REPO AUTHOR, so this is
NOT evidence of how a real model behaves. What is real: CrewAI / LangGraph, the tools, retrieval, schema
validation, the CrewAI guardrail, the automatic review checks and the handoffs. Use run_both.py for real output.

  python -m examples.offline_demo
"""
from examples._common import ROOT


def main():
    from multiagent.common import OllamaClient, build_retriever
    from multiagent.common.mock_server import ScriptedServer
    from multiagent.crew import make_llm, run_crewai
    from multiagent.graph import graph_mermaid, run_langgraph
    from multiagent.scenario import SAMPLE_REQUEST, crewai_script, langgraph_script

    banner = ("> **Scripted demo, not real model output.** The model replies were pre-written by the repo author "
              "(see `multiagent/scenario.py`). The framework, tools, retrieval, validation, guardrail, automatic "
              "review check and handoffs are real. Generate genuine outputs with `python -m examples.run_both`.\n\n")
    retriever, server = build_retriever(mode="lexical"), ScriptedServer()
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)

    server.script(*crewai_script())
    a = run_crewai(SAMPLE_REQUEST, retriever=retriever, llm=make_llm("scripted", server.url))
    assert not server.queue
    server.script(*langgraph_script())
    b = run_langgraph(SAMPLE_REQUEST, retriever=retriever, client=OllamaClient(model="scripted", host=server.url))
    assert not server.queue
    server.close()

    (out / "example_scripted_crewai.md").write_text(banner + a.report_md)
    (out / "example_scripted_langgraph.md").write_text(banner + b.report_md)
    (ROOT / "docs" / "langgraph_graph.mmd").write_text(graph_mermaid())
    for r in (a, b):
        print(f"{r.framework:10s} status={r.status} revisions={r.revisions} llm_calls={r.llm_calls} "
              f"handoffs={len(r.events)} recommendations={len(r.notes.recommendations)}")
    same = [(e.from_role, e.to_role, e.artifact) for e in a.events] == [(e.from_role, e.to_role, e.artifact) for e in b.events]
    print("identical handoff sequence in both frameworks:", same)
    print("Saved outputs/example_scripted_crewai.md, outputs/example_scripted_langgraph.md, docs/langgraph_graph.mmd")


if __name__ == "__main__":
    main()
