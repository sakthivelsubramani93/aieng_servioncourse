"""Runs 7 scenarios through the real graph and writes outputs/sample_executions.txt + outputs/final_example.json."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from orchestrator import agents
from orchestrator.config import Limits
from orchestrator.graph import run

out = []
def emit(s=""): print(s); out.append(s)

def scenario(title, req, limits=None, workers=None, note=""):
    t = time.monotonic(); r = run(req, limits, workers); dt = time.monotonic() - t
    emit(f"\n{'=' * 78}\n{title}\nrequest: {req}\n{note}")
    emit(f"STATUS: {r['status']}  |  steps={r['step']}  attempts={r['attempts']}  wall={dt:.2f}s\nreason: {r['reason']}")
    emit("trace:\n  " + "\n  ".join(r["trace"]))
    if r["errors"]:
        emit("errors:\n  " + "\n  ".join(f"{e['node']}/{e['type']}: {e['msg']}" for e in r["errors"]))
    f = r["final"]
    for rec in f.get("recommendations", []):
        emit(f"  [{rec['objective']}] {'GROUNDED' if rec['grounded'] else 'UNGROUNDED'}: {rec['recommendation']}")
        for s in rec["steps"][:1]: emit(f"       - {s[:150]}")
        if rec["references"]: emit(f"       refs: {rec['references']}")
    if f.get("questions"): emit(f"  questions: {f['questions']}")
    return r

r1 = scenario("1. Happy path (3 stages, no retries)",
    "We must set up a process so a lost laptop is reported quickly. Ensure customer data breach notifications go out within 72 hours. Create a travel expense approval flow.")
Path(ROOT, "outputs", "final_example.json").write_text(json.dumps(r1["final"], indent=2))
scenario("2. Routing: ambiguous request -> clarification, retrieval never runs", "Please build me something really amazing for the company.")
scenario("3. Bounded refine loop: synonym refinement succeeds", "Ensure staff know what to do after misplacing hardware.")
scenario("4. Bounded refine loop: unanswerable objective, stops after 2 refinements, gap flagged",
    "Create a plan for the new hire first week. Improve morale with unicorn parties.")
n = [0]
def flaky(s):
    n[0] += 1
    if n[0] < 3: raise ConnectionError("vector store unreachable (injected)")
    return agents.retrieve_knowledge(s)
scenario("5. Error handling: retrieval fails twice, retry succeeds", "Ensure a lost laptop is reported quickly.", workers={"retrieve": flaky}, note="(retriever fails on tries 1-2 by injection)")
def slow(s): time.sleep(3); return agents.retrieve_knowledge(s)
scenario("6. Timeout + fallback: retriever hangs, 0.3s node limit", "Ensure a lost laptop is reported quickly.",
    Limits(node_timeout_s=0.3, retries=1, backoff_s=0.02), {"retrieve": slow}, "(retriever sleeps 3s by injection)")
scenario("7. Step budget: run cut off, output labelled", "Ensure a lost laptop is reported quickly.", Limits(max_steps=3))
Path(ROOT, "outputs", "sample_executions.txt").write_text("\n".join(out) + "\n")
