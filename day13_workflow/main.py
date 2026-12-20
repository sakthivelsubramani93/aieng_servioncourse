"""Command line entry point.

Examples (run from the project root):
    python -m day13_workflow.main --demo
    python -m day13_workflow.main --query "What is a StateGraph?"
    python -m day13_workflow.main --query "Explain state, nodes and edges" --stream
    python -m day13_workflow.main --mermaid
"""
import argparse
import json
import os

from day13_workflow.config import DEFAULT_MAX_ATTEMPTS, DEFAULT_TOP_K
from day13_workflow.graph import build_graph, get_mermaid, run_workflow, stream_workflow
from day13_workflow.reporting import format_run, format_update

DEMO_SCENARIOS = [
    ("1. Retry then success (validation fails once, refine widens retrieval)",
     "Explain how state, nodes, edges and conditional routing work together in a LangGraph workflow."),
    ("2. First-pass success (validation passes immediately)",
     "What is a StateGraph?"),
    ("3. Fallback (nothing relevant exists, retry limit reached)",
     "Explain vector database sharding strategies and quantum encryption."),
    ("4. Clarification (request has no usable content)",
     "hi there"),
]


def run_demo(app, save: bool) -> None:
    report = ["# Sample execution results", "", "Generated with `python -m day13_workflow.main --demo --save`.", ""]
    records = []
    for title, query in DEMO_SCENARIOS:
        state = run_workflow(query, app=app)
        text = format_run(query, state)
        print(f"\n##### {title}\n{text}")
        report += [f"## {title}", "", "```text", text, "```", ""]
        records.append({
            "scenario": title, "query": query, "status": state.get("status"),
            "attempts": state.get("attempts"), "topics": state.get("topics"),
            "trace": state.get("trace"), "final_answer": state.get("final_answer"),
        })
    if save:
        out = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_outputs")
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "demo_run.md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(report))
        with open(os.path.join(out, "demo_run.json"), "w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2)
        print(f"\nSaved results to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Day 13 - LangGraph workflow: intake -> retrieve -> draft -> validate")
    parser.add_argument("--query", help="Question to run through the workflow")
    parser.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="documents on the first attempt")
    parser.add_argument("--stream", action="store_true", help="print each node as it executes")
    parser.add_argument("--demo", action="store_true", help="run four scenarios that exercise every route")
    parser.add_argument("--save", action="store_true", help="with --demo, write sample_outputs/")
    parser.add_argument("--mermaid", action="store_true", help="print the workflow diagram (Mermaid)")
    args = parser.parse_args()

    app = build_graph()

    if args.mermaid:
        print(get_mermaid(app))
    elif args.demo:
        run_demo(app, args.save)
    elif args.query:
        if args.stream:
            for update in stream_workflow(args.query, app, args.max_attempts, args.top_k):
                for node, payload in update.items():
                    print(format_update(node, payload))
            print()
        print(format_run(args.query, run_workflow(args.query, app, args.max_attempts, args.top_k)))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
