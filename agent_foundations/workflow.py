"""Baseline: a fixed WORKFLOW (predefined path), to contrast with the decision-making agent.

parse -> search once per requirement -> ONE answer call. It always runs every step, in this order,
whatever the question is. It cannot skip steps, search again, read a file, or do arithmetic.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .tokens import truncate_to_tokens

WORKFLOW_SYSTEM = ("You are a solutions-support assistant for Zentrix Cloud (fictional). Answer ONLY from the "
                   "documentation passages provided. Cite sources like [file.md#section]. If the passages do not "
                   "contain the answer, say so. If sources conflict, prefer the most recently updated one. Be concise.")


@dataclass
class WorkflowResult:
    answer: str
    steps: list = field(default_factory=list)
    llm_calls: int = 1
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0


def run_workflow(llm, parser, retriever, goal: str, k_per_requirement: int = 2, max_passages: int = 8) -> WorkflowResult:
    t0 = time.perf_counter()
    parsed = parser.parse(goal)                                         # step 1: always
    passages, seen = [], set()
    for req in parsed.requirements:                                     # step 2: always, one search each
        for h in retriever.search(req.description, k=k_per_requirement):
            if h.is_relevant() and h.chunk.id not in seen and len(passages) < max_passages:
                seen.add(h.chunk.id)
                passages.append(f"[{h.chunk.cite}] (updated {h.chunk.updated})\n{h.chunk.text}")
    context = truncate_to_tokens("\n\n".join(passages) or "(no relevant passages found)", 1800)
    res = llm.chat([{"role": "system", "content": WORKFLOW_SYSTEM},
                    {"role": "user", "content": f"Documentation passages:\n{context}\n\nUser request: {goal}"}],
                   temperature=0.0, max_tokens=500)                     # step 3: always
    return WorkflowResult(res.text.strip(),
                          [f"parse_requirements ({len(parsed.requirements)} reqs)",
                           f"search x{len(parsed.requirements)} ({len(passages)} passages)", "answer"],
                          1, res.prompt_tokens, res.completion_tokens, time.perf_counter() - t0)
