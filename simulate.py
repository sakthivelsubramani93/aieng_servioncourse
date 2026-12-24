"""Failure simulation with REAL 1/2/4 s waits. Writes reports/."""
import asyncio, logging, time
from pathlib import Path
from reliable_agent.graph import ReliableAgent
from reliable_agent.services import Retriever, LLM
from reliable_agent.resilience import Policy, log

SCENARIOS = [  # name, retriever script, primary script, backup script
    ("Healthy", [], [], []),
    ("Network failures then recovery", [], ["down", "down"], []),
    ("Tool failure then recovery", ["down"], [], []),
    ("Timeout then recovery", [], ["slow"], []),
    ("Rate limit (retry-after 2s)", [], ["429"], []),
    ("Empty response then recovery", [], ["empty"], []),
    ("Primary down, backup model", [], ["down"] * 4, []),
    ("Bad credentials, backup model", [], ["auth"], []),
    ("Retrieval unavailable", ["down"] * 4, [], []),
    ("Unexpected crash", ["crash"], [], []),
]

async def main():
    Path("reports").mkdir(exist_ok=True)
    handler = logging.FileHandler("reports/logs.jsonl", mode="w")
    log.handlers, log.propagate = [handler], False
    log.setLevel(logging.INFO)
    rows = ["| Scenario | Status | Retriever calls | Primary | Backup | Seconds | Request ID |",
            "|---|---|---|---|---|---|---|"]
    for name, r, p, b in SCENARIOS:
        tool, first, second = Retriever(r), LLM("primary", p), LLM("backup", b)
        agent = ReliableAgent(tool, first, second, Policy(timeout=1.0))
        start = time.perf_counter()
        out = await agent.run("annual leave")
        rows.append(f"| {name} | {out['status']} | {tool.calls} | {first.calls} | {second.calls} "
                    f"| {time.perf_counter() - start:.1f} | {out['request_id'][:8]} |")
        print(rows[-1], flush=True)
    agent = ReliableAgent()
    a, b = await agent.run("annual leave"), await agent.run("annual leave")
    rows.append(f"\nCache: 2 requests, {agent.retriever.calls} retrieval call, {agent.primary.calls} LLM call.")
    Path("reports/failure_simulation.md").write_text("# Failure simulation\n\n" + "\n".join(rows) + "\n")
    print(rows[-1])

if __name__ == "__main__":
    asyncio.run(main())
