"""Ragas evaluation (Step 2): faithfulness, context precision, context recall, response relevancy.

Needs: `pip install ragas langchain-openai` (or google) + an API key. Written against the Ragas 0.2/0.3 API.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import REPORT_DIR
from .kb import load_golden, load_kb
from .pipeline import PipelineConfig, RAGPipeline

INPUT_COLS = {"user_input", "retrieved_contexts", "response", "reference", "reference_contexts",
              "retrieved_context_ids", "reference_context_ids", "rubrics", "multi_responses"}


def build_samples(cfg: PipelineConfig, limit: int | None = None) -> list[dict]:
    pipe = RAGPipeline(cfg, load_kb())
    rows = []
    for g in load_golden():
        if not g["answerable"]:
            continue  # reference-based Ragas metrics are not meaningful for 'no answer' questions
        r = pipe.answer(g["question"])
        rows.append({"id": g["id"], "user_input": g["question"], "retrieved_contexts": r.contexts or [""],
                     "response": r.answer, "reference": g["ground_truth"]})
    return rows[:limit] if limit else rows


def run_ragas(cfg: PipelineConfig, limit: int | None = None, out: Path | None = None) -> dict:
    from ragas import EvaluationDataset, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy

    from .llm import get_chat_model, get_embeddings

    samples = build_samples(cfg, limit)
    ids = [s.pop("id") for s in samples]
    dataset = EvaluationDataset.from_list(samples)
    result = evaluate(
        dataset,
        metrics=[Faithfulness(), LLMContextPrecisionWithReference(), LLMContextRecall(), ResponseRelevancy()],
        llm=LangchainLLMWrapper(get_chat_model()),
        embeddings=LangchainEmbeddingsWrapper(get_embeddings()),
    )
    df = result.to_pandas()
    metric_cols = [c for c in df.columns if c not in INPUT_COLS and df[c].dtype.kind in "fi"]
    df.insert(0, "id", ids)
    payload = {
        "config": cfg.to_dict(),
        "n_samples": len(df),
        "aggregate": {c: round(float(df[c].mean()), 4) for c in metric_cols},
        "per_question": json.loads(df[["id"] + metric_cols].to_json(orient="records")),
        "note": "LLM-judged metrics are noisy: re-run, compare across judges, and spot-check with human review.",
    }
    out = out or REPORT_DIR / "ragas_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2))
    return payload
