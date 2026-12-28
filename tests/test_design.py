import unittest
from langgraph.types import Command
from assistant.workflow import build
from estimate.model import per_request

class DesignTests(unittest.TestCase):
    def run_to(self, text, decision=None):
        graph, cfg = build(), {"configurable": {"thread_id": "t"}}
        graph.invoke({"requirement": text}, cfg)
        if decision:
            graph.invoke(Command(resume=decision), cfg)
        return graph.get_state(cfg).values["status"]

    def test_waits_for_approval(self):
        self.assertEqual(self.run_to("voice support"), "awaiting_approval")

    def test_approve_and_reject(self):
        self.assertEqual(self.run_to("voice", "approve"), "approved")
        self.assertEqual(self.run_to("voice", "maybe"), "rejected")

    def test_missing_details(self):
        self.assertEqual(self.run_to("help us"), "needs_input")

    def test_cost_model(self):
        self.assertLess(per_request(hit_rate=1), per_request(hit_rate=0))

if __name__ == "__main__":
    unittest.main()
