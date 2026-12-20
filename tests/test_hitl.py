import importlib.util
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from day14_hitl.decisions import parse_decision
from day14_hitl.llm import MockLLM
from day14_hitl.nodes import route_after_approval, route_after_error, route_after_generate, route_after_intake
from day14_hitl.recommendations import RecommendationError, validate_recommendations

HAS_LANGGRAPH = importlib.util.find_spec("langgraph") is not None
REQ = "Build an internal support assistant that answers employee questions from company documents."


class DecisionParsingTests(unittest.TestCase):
    def test_synonyms(self):
        self.assertEqual(parse_decision("Yes")[0]["action"], "approve")
        self.assertEqual(parse_decision("REJECTED")[0]["action"], "reject")
        self.assertEqual(parse_decision({"action": "revise", "feedback": "x"})[0]["action"], "changes")

    def test_changes_need_feedback(self):
        decision, problem = parse_decision({"action": "changes"})
        self.assertIsNone(decision)
        self.assertIn("feedback", problem)

    def test_garbage_is_rejected_not_crashed(self):
        self.assertIsNone(parse_decision("maybe")[0])
        self.assertIsNone(parse_decision(42)[0])
        self.assertIsNone(parse_decision(None)[0])


class RecommendationTests(unittest.TestCase):
    def test_mock_output_is_valid(self):
        validate_recommendations(MockLLM().generate_recommendations(REQ, 0, "", []))

    def test_rejects_malformed(self):
        for bad in ([], [{"id": "R1"}] * 3, "nope"):
            with self.assertRaises(RecommendationError):
                validate_recommendations(bad)

    def test_strategy_changes_content(self):
        a = MockLLM().generate_recommendations(REQ, 0, "", [])
        b = MockLLM().generate_recommendations(REQ, 1, "", [])
        self.assertNotEqual(a[0]["details"], b[0]["details"])

    def test_feedback_adds_items_and_extras_carry_over(self):
        v1 = MockLLM().generate_recommendations(REQ, 0, "", [])
        v2 = MockLLM().generate_recommendations(REQ, 0, "Add security and monitoring", v1)
        self.assertEqual({r["id"] for r in v2} - {r["id"] for r in v1}, {"X-security", "X-monitoring"})
        v3 = MockLLM().generate_recommendations(REQ, 0, "Make it cheaper", v2)
        self.assertTrue({"X-security", "X-monitoring", "X-cost"} <= {r["id"] for r in v3})


class RoutingTests(unittest.TestCase):
    def test_intake_generate_error(self):
        self.assertEqual(route_after_intake({"requirements": "x"}), "generate")
        self.assertEqual(route_after_intake({"requirements": ""}), "fail")
        self.assertEqual(route_after_generate({"error": ""}), "approval")
        self.assertEqual(route_after_generate({"error": "boom"}), "handle_error")
        self.assertEqual(route_after_error({"error_retries": 2, "max_error_retries": 2}), "generate")
        self.assertEqual(route_after_error({"error_retries": 3, "max_error_retries": 2}), "fail")

    def test_approval(self):
        s = lambda a, rr=1, inv=0: {"human_decision": {"action": a}, "review_rounds": rr, "max_review_rounds": 3, "invalid_inputs": inv}
        self.assertEqual(route_after_approval(s("approve")), "finalize")
        self.assertEqual(route_after_approval(s("reject")), "revise")
        self.assertEqual(route_after_approval(s("changes")), "revise")
        self.assertEqual(route_after_approval(s("reject", rr=3)), "close")
        self.assertEqual(route_after_approval(s("invalid", inv=1)), "approval")
        self.assertEqual(route_after_approval(s("invalid", inv=3)), "close")


@unittest.skipUnless(HAS_LANGGRAPH, "langgraph is not installed")
class GraphTests(unittest.TestCase):
    def run_flow(self, decisions, fail=0, req=REQ, **opts):
        from langgraph.checkpoint.memory import MemorySaver
        from day14_hitl.graph import build_graph, drive, new_config
        from day14_hitl.llm import FlakyLLM
        from day14_hitl.reviewers import ScriptedReviewer

        llm = FlakyLLM(MockLLM(), fail) if fail else MockLLM()
        app = build_graph(llm, MemorySaver())
        return drive(app, req, ScriptedReviewer(decisions, log=lambda *_: None), new_config(), **opts).state

    def test_approve(self):
        s = self.run_flow(["approve"])
        self.assertEqual((s["status"], s["version"]), ("approved", 1))
        self.assertIn("FINAL APPROVED", s["final_report"])

    def test_changes_then_approve(self):
        s = self.run_flow([{"action": "changes", "feedback": "Add security"}, "approve"])
        self.assertEqual((s["status"], s["version"]), ("approved", 2))
        self.assertIn("Security & access control", s["final_report"])

    def test_reject_switches_approach(self):
        s = self.run_flow([{"action": "reject", "feedback": "too costly"}, "approve"])
        self.assertEqual(s["status"], "approved")
        self.assertEqual(s["strategy_index"], 1)

    def test_invalid_replies_reasked(self):
        s = self.run_flow(["maybe", {"action": "changes"}, "approve"])
        self.assertEqual(s["status"], "approved")
        self.assertEqual(s["version"], 1)  # no regeneration happened for invalid input
        self.assertEqual(sum(t.startswith("approval: invalid") for t in s["trace"]), 2)

    def test_too_many_invalid_replies_close(self):
        s = self.run_flow(["?", "?", "?"])
        self.assertEqual(s["status"], "rejected")

    def test_review_limit(self):
        s = self.run_flow([{"action": "reject", "feedback": "no"}] * 3)
        self.assertEqual(s["status"], "rejected")
        self.assertIn("NOT approved", s["final_report"])

    def test_llm_failure_recovers(self):
        s = self.run_flow(["approve"], fail=2)
        self.assertEqual(s["status"], "approved")
        self.assertEqual(sum(t.startswith("generate: FAILED") for t in s["trace"]), 2)

    def test_llm_failure_exhausts_without_asking_human(self):
        s = self.run_flow([], fail=99)  # an empty script would raise if a human were consulted
        self.assertEqual(s["status"], "failed")

    def test_empty_requirements_fail(self):
        self.assertEqual(self.run_flow([], req="   ")["status"], "failed")

    def test_pause_and_resume_from_a_different_app_instance(self):
        from langgraph.checkpoint.memory import MemorySaver
        from day14_hitl.graph import build_graph, new_config, resume, start

        saver, cfg = MemorySaver(), new_config("thread-A")
        paused = start(build_graph(MockLLM(), saver), REQ, cfg)
        self.assertTrue(paused.paused)
        self.assertEqual(paused.next_nodes, ("approval",))
        self.assertEqual(paused.payload["type"], "approval_request")
        self.assertNotIn("final_report", paused.state)          # nothing is released before approval
        done = resume(build_graph(MockLLM(), saver), "approve", cfg)   # a brand-new app, same checkpointer
        self.assertFalse(done.paused)
        self.assertEqual(done.state["status"], "approved")

    def test_threads_are_isolated(self):
        from langgraph.checkpoint.memory import MemorySaver
        from day14_hitl.graph import build_graph, new_config, resume, start

        saver = MemorySaver(); app = build_graph(MockLLM(), saver)
        a, b = new_config("A"), new_config("B")
        start(app, REQ, a); start(app, "Build a billing dashboard for finance analysts.", b)
        self.assertEqual(resume(app, "approve", a).state["status"], "approved")
        self.assertTrue(app.get_state(b).next)  # B is still waiting


if __name__ == "__main__":
    unittest.main()
