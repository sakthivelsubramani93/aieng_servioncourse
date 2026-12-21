"""Run the 3-role workflow with LangGraph on a free local model (Ollama).

  python -m examples.run_langgraph "We need EU data residency and webhooks on a $100 budget"
  python -m examples.run_langgraph --sample order_sync
"""
from examples._common import args_parser, load_requests, setup


def main():
    ap = args_parser(__doc__)
    ap.add_argument("request", nargs="?")
    ap.add_argument("--sample", help="id from data/sample_requests.json")
    a = ap.parse_args()
    request = a.request or next(r["request"] for r in load_requests() if r["id"] == (a.sample or "order_sync"))
    client, retriever = setup(a)
    from multiagent.graph import run_langgraph
    res = run_langgraph(request, retriever=retriever, client=client, max_revisions=a.max_revisions)
    print(res.report_md)


if __name__ == "__main__":
    main()
