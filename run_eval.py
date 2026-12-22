#!/usr/bin/env python
"""Run the golden-dataset evaluation for one configuration.

  python run_eval.py                       # deterministic metrics (offline)
  python run_eval.py --config wider_retrieval
  python run_eval.py --ragas               # + Ragas (needs API key)
  python run_eval.py --ragas --generator llm --prompt v1
"""
import argparse
import dataclasses
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from fde_eval import REPORT_DIR  # noqa: E402
from fde_eval.evaluation import evaluate_config  # noqa: E402
from fde_eval.pipeline import CONFIGS  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="baseline", choices=list(CONFIGS))
    ap.add_argument("--generator", choices=["extractive", "llm"])
    ap.add_argument("--prompt", choices=["v1", "v2"])
    ap.add_argument("--ragas", action="store_true")
    ap.add_argument("--limit", type=int, help="limit Ragas samples (cost control)")
    a = ap.parse_args()

    cfg = CONFIGS[a.config]
    over = {k: v for k, v in {"generator": a.generator, "prompt_version": a.prompt}.items() if v}
    cfg = dataclasses.replace(cfg, **over) if over else cfg

    res = evaluate_config(cfg)
    print(json.dumps(res["aggregate"], indent=2))
    for q in res["questions"]:
        if not q["passed"]:
            print(f"FAIL {q['id']}: {q['failure_reason']} | {q['answer'][:100]}")
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / f"eval_{cfg.name}.json").write_text(json.dumps(res, indent=2))

    if a.ragas:
        from fde_eval.ragas_eval import run_ragas
        out = run_ragas(cfg, limit=a.limit)
        print("\nRagas aggregate:", json.dumps(out["aggregate"], indent=2))


if __name__ == "__main__":
    main()
