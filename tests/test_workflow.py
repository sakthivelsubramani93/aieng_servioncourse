import importlib.util
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from day13_workflow.nodes import route_after_intake, route_after_validation
from day13_workflow.retriever import KeywordRetriever
from day13_workflow.text_utils import extract_topics, stem
from day13_workflow.validation import validate_draft

HAS_LANGGRAPH = importlib.util.find_spec("langgraph") is not None

GOOD_DRAFT = "Based on the retrieved sources:\n- A StateGraph is the core LangGraph class for building workflows with shared data. [kb-stategraph]"


class TextUtilsTests(unittest.TestCase):
    def test_stem_matches_variants(self):
        self.assertEqual(stem("edges"), stem("edge"))
        self.assertEqual(stem("routing"), stem("route"))
        self.assertEqual(stem("nodes"), stem("node"))

    def test_topics_skip_stopwords_and_generic_terms(self):
        self.assertEqual(extract_topics("Explain how state and nodes work in a LangGraph workflow"), ["state", "nodes"])

    def test_no_topics_for_small_talk(self):
        self.assertEqual(extract_topics("hi there"), [])


class RetrieverTests(unittest.TestCase):
    def test_best_match_first(self):
        docs = KeywordRetriever().search(["stategraph"], top_k=3)
        self.assertEqual(docs[0]["id"], "kb-stategraph")

    def test_top_k_respected_and_zero_matches_dropped(self):
        r = KeywordRetriever()
        self.assertLessEqual(len(r.search(["state", "nodes"], top_k=2)), 2)
        self.assertEqual(r.search(["quantum"], top_k=5), [])

    def test_boost_changes_ranking(self):
        r = KeywordRetriever()
        boosted = r.search(["nodes", "state"], top_k=1, boost_topics=["state"])
        self.assertEqual(boosted[0]["id"], "kb-state")


class ValidationTests(unittest.TestCase):
    def docs(self):
        return KeywordRetriever().search(["stategraph"], top_k=1)

    def test_good_draft_passes(self):
        result = validate_draft(GOOD_DRAFT, ["stategraph"], self.docs())
        self.assertTrue(result["passed"], result["issues"])

    def test_missing_topic_fails(self):
        result = validate_draft(GOOD_DRAFT, ["stategraph", "routing"], self.docs())
        self.assertFalse(result["passed"])
        self.assertEqual(result["missing_topics"], ["routing"])

    def test_uncited_draft_fails(self):
        draft = "Based on the retrieved sources:\n- A StateGraph is the core LangGraph class for building workflows with shared data."
        result = validate_draft(draft, ["stategraph"], self.docs())
        self.assertFalse(result["passed"])

    def test_unknown_citation_fails(self):
        draft = GOOD_DRAFT.replace("kb-stategraph", "kb-made-up")
        self.assertFalse(validate_draft(draft, ["stategraph"], self.docs())["passed"])

    def test_no_documents_fails(self):
        self.assertFalse(validate_draft("nothing found", ["quantum"], [])["passed"])


class RoutingTests(unittest.TestCase):
    def test_after_intake(self):
        self.assertEqual(route_after_intake({"topics": ["state"]}), "retrieve")
        self.assertEqual(route_after_intake({"topics": []}), "clarify")

    def test_after_validation(self):
        ok = {"validation": {"passed": True}, "attempts": 1, "max_attempts": 3}
        retry = {"validation": {"passed": False}, "attempts": 1, "max_attempts": 3}
        stop = {"validation": {"passed": False}, "attempts": 3, "max_attempts": 3}
        self.assertEqual(route_after_validation(ok), "finalize")
        self.assertEqual(route_after_validation(retry), "refine")
        self.assertEqual(route_after_validation(stop), "fallback")


@unittest.skipUnless(HAS_LANGGRAPH, "langgraph is not installed")
class GraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from day13_workflow.graph import build_graph
        from day13_workflow.llm import MockLLM

        cls.app = build_graph(llm=MockLLM())

    def run_q(self, q, **kw):
        from day13_workflow.graph import run_workflow

        return run_workflow(q, app=self.app, **kw)

    def test_retry_then_success(self):
        s = self.run_q("Explain how state, nodes, edges and conditional routing work together in a LangGraph workflow.")
        self.assertEqual(s["status"], "success")
        self.assertEqual(s["attempts"], 2)
        self.assertTrue(any(t.startswith("refine") for t in s["trace"]))

    def test_first_pass_success(self):
        s = self.run_q("What is a StateGraph?")
        self.assertEqual((s["status"], s["attempts"]), ("success", 1))

    def test_fallback_after_max_attempts(self):
        s = self.run_q("Explain vector database sharding strategies and quantum encryption.")
        self.assertEqual((s["status"], s["attempts"]), ("fallback", 3))

    def test_clarify(self):
        self.assertEqual(self.run_q("hi there")["status"], "needs_clarification")

    def test_trace_reducer_appends(self):
        s = self.run_q("What is a StateGraph?")
        self.assertEqual(s["trace"][0].split(":")[0], "intake")
        self.assertGreaterEqual(len(s["trace"]), 5)


if __name__ == "__main__":
    unittest.main()
