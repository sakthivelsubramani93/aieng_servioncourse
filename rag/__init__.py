from .config import Settings, get_settings
from .embedder import build_embedder
from .generator import Generator
from .index import KnowledgeIndex, load_or_build
from .pipeline import RAGPipeline
from .retriever import Retriever


def build_pipeline(settings=None, generator=None):
    """Convenience: settings -> embedder -> (loaded or built) index -> retriever -> pipeline."""
    s = settings or get_settings()
    embedder = build_embedder(s)
    index = load_or_build(s, embedder)
    return RAGPipeline(s, index, embedder, Retriever(index, embedder, s), generator or Generator(s))
