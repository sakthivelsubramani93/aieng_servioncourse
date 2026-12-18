"""evalkit: measure a RAG system. Retrieval (precision, recall, MRR, context precision), answers (faithfulness, relevancy,
correctness, citations, refusals), failure diagnosis, reports and experiment sweeps."""
from .runner import evaluate, load_golden, ReplayGenerator
from .report import write_reports, summary_table
