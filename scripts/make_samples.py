"""
Generates the files in sample_outputs/ from a real run of the pipeline:
  1_retrieved_context_samples.md   what the retriever returns and what context assembly keeps or drops
  2_grounded_qa_examples.md        answers with citations, evidence sentences and the grounding verdict
  3_assembled_prompt.txt           the exact system + user prompt that goes to the LLM
  6_grounding_checker_catches_bad_answers.md   a misbehaving model (simulated) and what the checker flags

    python scripts/make_samples.py
Uses whatever EMBEDDER / LLM_PROVIDER you have configured; the committed samples were made offline (hash + extractive).
"""
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rag import Generator, build_pipeline  # noqa: E402
from rag.assembly import assemble  # noqa: E402
from rag.grounding import check_answer  # noqa: E402

OUT = ROOT / "sample_outputs"
OUT.mkdir(exist_ok=True)
pipe = build_pipeline()
mode_note = (f"> Generated with `EMBEDDER={pipe.embedder.name}` and `LLM={pipe.generator.provider}`. "
             + ("This is OFFLINE mode: retrieval uses a word-matching stand-in embedder and answers are quoted sentences, "
                "not fluent LLM text. With the real model and Claude the answers read naturally and retrieval handles paraphrases.\n"
                if pipe.embedder.name == "hash" else "\n"))

# ---- 1. retrieved context samples ---------------------------------------------------------------------------------
md = ["# Retrieved context samples\n", mode_note,
      "For each question: the ranked hits (with the scores that explain the ranking), the relevance gate verdict, and the context that "
      "survives assembly. `vector` = cosine similarity, `keyword` = BM25, `fused` = reciprocal-rank-fusion score, `coverage` = share of "
      "question terms found in the chunk.\n"]
for q in ["How long is customer data kept after a contract ends?", "Who has to approve an expense above 500 USD?",
          "What is the company policy on bringing pets to the office?"]:
    hits = pipe.retriever.retrieve(q, 5, "hybrid")
    pack = assemble(hits, budget_tokens=pipe.s.context_token_budget, max_chunks=pipe.s.top_k)
    md += [f"\n## Question: {q}\n", "| rank | source | vector | keyword | fused | coverage | passes gate |", "|---|---|---|---|---|---|---|"]
    for h in hits:
        c = h.chunk
        loc = f"{c.filename}" + (f" p.{c.page}" if c.page else "") + f" > {c.section}"
        md.append(f"| {h.rank} | {loc} | {h.vector_score:.2f} | {h.keyword_score:.2f} | {h.fused_score:.4f} | {h.coverage:.2f} | {'yes' if h.relevant else 'no'} |")
    if pack.items:
        md += ["\n**Context that goes into the prompt:**\n", "```xml", pack.to_prompt_block(), "```"]
    else:
        md += ["\n**Nothing passed the relevance gate, so no context is built and the model is not called.**"]
    if pack.dropped:
        md.append("\nDropped during assembly: " + ", ".join(f"`{d['chunk_id']}` ({d['reason']})" for d in pack.dropped))
(OUT / "1_retrieved_context_samples.md").write_text("\n".join(md) + "\n")

# ---- 2. grounded Q&A ------------------------------------------------------------------------------------------------
examples = [
    ("A simple fact from a Markdown file", "How many days of annual leave do full-time employees get?"),
    ("A fact from a PDF: the citation includes the PAGE", "How long is customer data kept after a contract ends?"),
    ("Two sources both mention data breaches: which one answers THIS question?", "Within how many hours must affected customers be told about a confirmed data breach?"),
    ("A number the user can verify", "What is the API rate limit on the Pro plan?"),
    ("Nothing relevant in the documents: refuse, do not guess", "What is the capital of France?"),
    ("Hard negative: the topic is in the documents, this fact is not", "Does the Enterprise plan include on-premise deployment?"),
]
md = ["# Source-grounded Q&A examples\n", mode_note]
for title, q in examples:
    r = pipe.ask(q)
    md += [f"\n## {title}\n", f"**Question:** {q}\n", f"**Answer:** {r['answer']}\n"]
    cited = [c for c in r["citations"] if c["cited_in_answer"]]
    if cited:
        md.append("**Sources**\n")
        for c in cited:
            loc = c["file"] + (f", page {c['page']}" if c["page"] else "") + (f", section \"{c['section']}\"" if c["section"] else "")
            md += [f"- **[{c['ref']}]** {loc} (chunk `{c['chunk_id']}`, vector score {c['scores']['vector']})",
                   f"  - evidence: \"{c['evidence']}\""]
    others = [c for c in r["citations"] if not c["cited_in_answer"]]
    if others:
        md.append("\n*Retrieved but not used in the answer:* " + "; ".join(f"[{c['ref']}] {c['file']} > {c['section']}" for c in others))
    g = r["grounding"]
    md.append(f"\n**Grounding check:** {'passed' if g['passed'] else 'FLAGGED'}"
              f" | answerable: {r['answerable']} | answered by: {r['provider']['name']} | context chunks: {r['retrieval']['used_in_context']}"
              f" | total {r['timings_ms']['total']} ms")
(OUT / "2_grounded_qa_examples.md").write_text("\n".join(md) + "\n")

# ---- 3. the assembled prompt ---------------------------------------------------------------------------------------
q = "How long is customer data kept after a contract ends?"
d = pipe.ask(q, debug=True)["debug"]
(OUT / "3_assembled_prompt.txt").write_text(
    "# The exact prompt sent to the LLM for the question below (offline mode does not send it anywhere)\n"
    f"# Question: {q}\n\n===== SYSTEM =====\n{d['system_prompt']}\n\n===== USER =====\n{d['user_prompt']}\n")

# ---- 6. the grounding checker in action ----------------------------------------------------------------------------------
bad_answers = [
    ("Wrong number", "Full-time employees receive 30 days of paid annual leave per calendar year [1]."),
    ("Invented citation", "Full-time employees receive 25 days of paid annual leave per calendar year [4]."),
    ("Missing citation", "Full-time employees receive 25 days of paid annual leave per calendar year."),
    ("Correct", "Full-time employees receive 25 days of paid annual leave per calendar year [1]."),
]
hits = pipe.retriever.retrieve("How many days of annual leave do full-time employees get?", 3)
pack = assemble(hits, budget_tokens=2000, max_chunks=3)
md = ["# The grounding checker catches bad answers\n",
      "Simulated model outputs (not from a real LLM) run through `check_answer`. Sources available: "
      + ", ".join(f"[{it.ref}] {it.chunk.filename} > {it.chunk.section}" for it in pack.items) + "\n"]
for label, text in bad_answers:
    g = check_answer(text, pack)
    md += [f"\n## {label}\n", f"> {text}\n", "```json", json.dumps({k: v for k, v in g.items() if k != "evidence"}, indent=2), "```"]
(OUT / "6_grounding_checker_catches_bad_answers.md").write_text("\n".join(md) + "\n")
print("wrote", *sorted(p.name for p in OUT.glob("*")), sep="\n  ")
