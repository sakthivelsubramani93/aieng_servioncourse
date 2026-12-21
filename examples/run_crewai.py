"""Run the 3-role workflow with CrewAI on a free local model (Ollama).

  python -m examples.run_crewai "We need EU data residency and webhooks on a $100 budget"
  python -m examples.run_crewai --sample order_sync -v        # -v shows the agents' thinking
Tip: start Ollama with OLLAMA_CONTEXT_LENGTH=8192 so long CrewAI prompts are not truncated.
"""
from examples._common import args_parser, load_requests, setup


def main():
    ap = args_parser(__doc__)
    ap.add_argument("request", nargs="?")
    ap.add_argument("--sample", help="id from data/sample_requests.json")
    a = ap.parse_args()
    request = a.request or next(r["request"] for r in load_requests() if r["id"] == (a.sample or "order_sync"))
    client, retriever = setup(a)
    from multiagent.crew import make_llm, run_crewai
    res = run_crewai(request, retriever=retriever, llm=make_llm(client.model, client.host),
                     max_revisions=a.max_revisions, verbose=a.verbose)
    print(res.report_md)


if __name__ == "__main__":
    main()
