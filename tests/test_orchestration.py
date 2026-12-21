import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from orchestrator import agents
from orchestrator.config import Limits
from orchestrator.graph import run, build_graph

GOOD = "Ensure a lost laptop is reported quickly. Set up a travel expense approval flow within 30 days."


def route_of(r):
    return [t.split("-> ")[1].split(":")[0] for t in r["trace"] if t.startswith("supervisor")]


def test_happy_path_order_and_grounding():
    r = run(GOOD)
    assert r["status"] == "complete" and route_of(r) == ["analyze", "retrieve", "design", "review", "finalize"]
    f = r["final"]
    assert len(f["objectives"]) == 2 and all(x["grounded"] and x["references"] for x in f["recommendations"])
    assert {x["doc"] for x in f["references"]} >= {"it_security_policy.md", "expense_policy.md"}
    assert r["errors"] == []


def test_shared_state_flows_between_stages():
    r = run(GOOD)
    assert r["spec"]["objectives"] and r["evidence"] and r["design"] and r["review"]["ok"]
    ids = {e["id"] for e in r["evidence"]}
    assert all(ref in ids for x in r["design"]["recommendations"] for ref in x["references"])


def test_routing_asks_for_clarification_when_no_domain():
    r = run("Please build me something really amazing for the company.")
    assert r["status"] == "needs_clarification" and route_of(r) == ["analyze", "clarify"]
    assert "retrieve" not in r["attempts"] and r["final"]["questions"]


def test_retry_recovers_from_flaky_tool():
    n = [0]
    def flaky(s):
        n[0] += 1
        if n[0] < 3:
            raise ConnectionError("down")
        return agents.retrieve_knowledge(s)
    r = run(GOOD, workers={"retrieve": flaky})
    assert r["status"] == "complete" and n[0] == 3 and len(r["errors"]) == 2


def test_fallback_when_retrieval_always_fails():
    def dead(s): raise ConnectionError("down")
    r = run(GOOD, workers={"retrieve": dead})
    assert r["status"] == "complete_degraded" and r["degraded"] and len(r["errors"]) == 3
    assert all(not x["grounded"] for x in r["final"]["recommendations"]) and r["final"]["references"] == []


def test_node_timeout_triggers_fallback_and_is_fast():
    def slow(s): time.sleep(3); return agents.retrieve_knowledge(s)
    t = time.monotonic()
    r = run(GOOD, Limits(node_timeout_s=0.2, retries=1, backoff_s=0.01), {"retrieve": slow})
    assert time.monotonic() - t < 1.5
    assert r["status"] == "complete_degraded" and {e["type"] for e in r["errors"]} == {"Timeout"}


def test_total_deadline_stops_run():
    def slowish(s): time.sleep(0.3); return agents.retrieve_knowledge(s)
    r = run(GOOD, Limits(total_timeout_s=0.25, node_timeout_s=5, retries=0), {"retrieve": slowish})
    assert r["status"] in {"terminated", "complete_degraded", "complete_with_gaps"} and r["final"]["status"] == r["status"]


def test_step_budget_bounds_the_run():
    r = run(GOOD, Limits(max_steps=3))
    assert r["step"] <= 4 and r["status"] == "complete_with_gaps" and "not reviewed" in r["reason"]


def test_hard_failure_without_fallback_terminates_cleanly():
    def bad(s): raise ValueError("boom")
    r = run(GOOD, workers={"analyze": bad})
    assert r["status"] == "terminated" and "analyze failed" in r["reason"] and r["final"]["recommendations"] == []


def test_refine_loop_is_bounded():
    r = run("Create a plan for the new hire first week. Improve morale with unicorn parties.")
    lim = Limits()
    assert r["attempts"]["retrieve"] == 1 + lim.max_retrieval_rounds and r["status"] == "complete_with_gaps"
    assert r["final"]["gaps"]


def test_refine_loop_can_succeed():
    real = agents.retrieve_knowledge
    def stingy_first_round(s):           # first pass finds evidence for O1 only; refinement uses the real retriever
        out = real(s)
        if s["attempts"].get("retrieve", 0) == 0:
            out["evidence"] = [e for e in out["evidence"] if "O2" not in e["for"] or "O1" in e["for"]]
            for e in out["evidence"]:
                e["for"] = [x for x in e["for"] if x != "O2"]
        return out
    r = run(GOOD, workers={"retrieve": stingy_first_round})
    assert r["attempts"]["retrieve"] == 2 and r["status"] == "complete" and "refine" in " ".join(r["trace"])


def test_graph_structure_has_supervisor_hub():
    g = build_graph().get_graph()
    names = set(g.nodes)
    assert {"supervisor", "analyze", "retrieve", "design", "review", "clarify", "finalize"} <= names


def test_refine_loop_succeeds_naturally_via_synonyms():
    r = run("Ensure staff know what to do after misplacing hardware.")
    assert r["attempts"]["retrieve"] == 2 and r["status"] == "complete"
    assert "it_security_policy.md" in {x["doc"] for x in r["final"]["references"]}


def test_widening_cannot_ground_an_objective_by_domain_words_alone():
    r = run("Set up onboarding for new hires. Track morale with unicorn parties.")
    assert r["status"] == "complete_with_gaps" and r["final"]["recommendations"][1]["grounded"] is False
