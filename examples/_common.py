"""Shared helpers for the example scripts."""
import argparse
import json
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def common_args(desc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--model", default=None, help="Ollama chat model (default llama3.2:3b or $LLM_MODEL)")
    ap.add_argument("--retrieval", default="hybrid", choices=["lexical", "semantic", "hybrid"],
                    help="lexical needs no embedding model")
    ap.add_argument("--parser", default="llm", choices=["llm", "rule"])
    ap.add_argument("--max-steps", type=int, default=6)
    ap.add_argument("--no-plan", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    return ap


def make_agent(args):
    from agent_foundations import OllamaClient, build_agent
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    llm = OllamaClient(model=args.model)
    return build_agent(llm, retrieval=args.retrieval, parser=args.parser,
                       max_steps=args.max_steps, plan=not args.no_plan)


def load_samples():
    return json.loads((ROOT / "data" / "sample_queries.json").read_text())
