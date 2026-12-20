"""Command line entry point.

    python -m day14_hitl.main --demo --save          # 7 scripted scenarios (simulated human)
    python -m day14_hitl.main --interactive          # YOU are the human reviewer
    python -m day14_hitl.main --interactive --requirements "Build a ... "
    python -m day14_hitl.main --mermaid
"""
import argparse
import json
import os

from day14_hitl.config import DEFAULT_MAX_ERROR_RETRIES, DEFAULT_MAX_REVIEW_ROUNDS
from day14_hitl.graph import build_graph, drive, get_mermaid, new_config
from day14_hitl.llm import FlakyLLM, MockLLM, get_llm
from day14_hitl.reporting import format_event
from day14_hitl.reviewers import ConsoleReviewer, ScriptedReviewer

REQ = ("Build an internal support assistant that answers employee questions from company documents "
       "and creates helpdesk tickets when it cannot answer.")

# (title, human decisions, number of simulated LLM failures, extra options)
SCENARIOS = [
    ("1. Approve immediately", ["approve"], 0, {}),
    ("2. Request changes, then approve",
     [{"action": "changes", "feedback": "Add security hardening and monitoring."}, "approve"], 0, {}),
    ("3. Reject -> a different approach is proposed -> approve",
     [{"action": "reject", "feedback": "Too expensive for us, we prefer open-source."}, "approve"], 0, {}),
    ("4. Invalid human replies are handled and re-asked",
     ["maybe", {"action": "changes", "feedback": ""}, "approve"], 0, {}),
    ("5. Rejected repeatedly -> review closed (nothing approved)",
     [{"action": "reject", "feedback": "Not what we need."}] * 3, 0, {}),
    ("6. LLM fails twice, retry recovers, then human approves", ["approve"], 2, {}),
    ("7. LLM keeps failing -> workflow fails gracefully (no human needed)", [], 99, {}),
]


def run_demo(save: bool) -> None:
    md = ["# Sample execution - human-in-the-loop demo", "",
          "Generated with `python -m day14_hitl.main --demo --save` (simulated human reviewer).", "",
          f"Requirements used: *{REQ}*", ""]
    records = []
    for title, decisions, failures, opts in SCENARIOS:
        lines = []
        log = lines.append
        llm = FlakyLLM(MockLLM(), failures) if failures else MockLLM()
        app = build_graph(llm)  # fresh checkpointer per scenario
        reviewer = ScriptedReviewer(decisions, log=log)
        result = drive(app, REQ, reviewer, new_config(), on_event=lambda n, u: log(format_event(n, u)), **opts)
        final = result.state
        block = "\n".join(lines) + f"\n\nSTATUS: {final['status'].upper()}\n\n{final['final_report']}\n"
        print(f"\n##### {title}\n{block}")
        md += [f"## {title}", "", "```text", block, "```", ""]
        records.append({"scenario": title, "status": final["status"], "versions_generated": final.get("version"),
                        "review_rounds": final.get("review_rounds"), "decision_history": final.get("decision_history"),
                        "trace": final["trace"], "final_report": final["final_report"]})
    if save:
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_outputs")
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "demo_run.md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(md))
        with open(os.path.join(out, "demo_run.json"), "w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2)
        print(f"\nSaved to {out}")


def main() -> None:
    p = argparse.ArgumentParser(description="Day 14 - human approval checkpoint with LangGraph interrupt()")
    p.add_argument("--demo", action="store_true", help="run 7 scripted scenarios")
    p.add_argument("--save", action="store_true", help="with --demo, write sample_outputs/")
    p.add_argument("--interactive", action="store_true", help="you act as the human reviewer")
    p.add_argument("--requirements", default=REQ)
    p.add_argument("--max-review-rounds", type=int, default=DEFAULT_MAX_REVIEW_ROUNDS)
    p.add_argument("--max-error-retries", type=int, default=DEFAULT_MAX_ERROR_RETRIES)
    p.add_argument("--fail-llm", type=int, default=0, help="simulate N LLM failures first")
    p.add_argument("--mermaid", action="store_true")
    args = p.parse_args()

    if args.mermaid:
        print(get_mermaid(build_graph(MockLLM())))
    elif args.demo:
        run_demo(args.save)
    elif args.interactive:
        base = get_llm()
        llm = FlakyLLM(base, args.fail_llm) if args.fail_llm else base
        app = build_graph(llm)
        result = drive(app, args.requirements, ConsoleReviewer(), new_config(),
                       on_event=lambda n, u: print(format_event(n, u)),
                       max_review_rounds=args.max_review_rounds, max_error_retries=args.max_error_retries)
        print(f"\nSTATUS: {result.state['status'].upper()}\n\n{result.state['final_report']}")
    else:
        p.print_help()


if __name__ == "__main__":
    main()
