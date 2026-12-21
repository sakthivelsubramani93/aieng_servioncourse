import argparse
import json
import logging
import os
from pathlib import Path

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

ROOT = Path(__file__).resolve().parent.parent


def args_parser(desc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--model", default=None, help="Ollama model (default llama3.1:8b or $LLM_MODEL)")
    ap.add_argument("--retrieval", default="lexical", choices=["lexical", "hybrid"],
                    help="lexical needs no embedding model; hybrid also uses nomic-embed-text")
    ap.add_argument("--max-revisions", type=int, default=1)
    ap.add_argument("-v", "--verbose", action="store_true", help="show CrewAI agent logs / LangGraph warnings")
    return ap


def setup(args):
    from multiagent.common import OllamaClient, build_retriever
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    client = OllamaClient(model=args.model) if args.model else OllamaClient()
    return client, build_retriever(client, mode=args.retrieval)


def load_requests():
    return json.loads((ROOT / "data" / "sample_requests.json").read_text())
