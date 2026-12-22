"""Configurable RAG pipeline: chunk -> retrieve -> generate."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .generator import ExtractiveGenerator, LLMGenerator, is_abstain
from .kb import Chunk, chunk_docs, load_kb
from .retriever import BM25Retriever


@dataclass(frozen=True)
class PipelineConfig:
    name: str = "baseline"
    chunk_words: int = 60
    overlap_sentences: int = 1
    top_k: int = 3
    generator: str = "extractive"  # extractive | llm
    max_sentences: int = 2         # extractive only
    min_coverage: float = 0.28     # extractive abstention threshold (calibrated on this golden set - see docs)
    prompt_version: str = "v1"     # llm only

    def to_dict(self) -> dict:
        return asdict(self)


# Named configurations used for regression testing (Step 7)
CONFIGS: dict[str, PipelineConfig] = {
    "baseline": PipelineConfig(),
    # retrieval change: tiny one-sentence chunks + top_k=1  (typical "optimise for cost" tweak)
    "tiny_chunks_top1": PipelineConfig(name="tiny_chunks_top1", chunk_words=12, overlap_sentences=0, top_k=1),
    # prompt change: terse prompt / shorter answers
    "terse_prompt": PipelineConfig(name="terse_prompt", max_sentences=1, prompt_version="v2"),
    # retrieval change that should be neutral or better
    "wider_retrieval": PipelineConfig(name="wider_retrieval", top_k=5),
}


@dataclass
class RAGResult:
    question: str
    answer: str
    chunks: list[Chunk]
    abstained: bool
    config: str = ""
    retrieved_doc_ids: list[str] = field(default_factory=list)

    @property
    def contexts(self) -> list[str]:
        return [c.text for c in self.chunks]


class RAGPipeline:
    def __init__(self, config: PipelineConfig | None = None, docs: list[dict] | None = None):
        self.config = config or PipelineConfig()
        self.docs = docs or load_kb()
        self.chunks = chunk_docs(self.docs, self.config.chunk_words, self.config.overlap_sentences)
        self.retriever = BM25Retriever(self.chunks)
        if self.config.generator == "llm":
            self.generator = LLMGenerator(self.config.prompt_version)
        else:
            self.generator = ExtractiveGenerator(self.retriever, self.config.max_sentences, self.config.min_coverage)

    def retrieve(self, query: str, top_k: int | None = None) -> list[Chunk]:
        return self.retriever.search(query, top_k or self.config.top_k)

    def answer_with_chunks(self, question: str, chunks: list[Chunk]) -> RAGResult:
        ans = self.generator.generate(question, chunks)
        return RAGResult(question, ans, chunks, is_abstain(ans), self.config.name, [c.doc_id for c in chunks])

    def answer(self, question: str, top_k: int | None = None) -> RAGResult:
        return self.answer_with_chunks(question, self.retrieve(question, top_k))
