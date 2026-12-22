import json

import pytest

from fde_eval import DATA_DIR
from fde_eval.evaluation import evaluate_config
from fde_eval.kb import load_golden, load_kb
from fde_eval.pipeline import CONFIGS, RAGPipeline


@pytest.fixture(scope="session")
def kb():
    return load_kb()


@pytest.fixture(scope="session")
def golden():
    return load_golden()


@pytest.fixture(scope="session")
def thresholds():
    return json.loads((DATA_DIR / "thresholds.json").read_text())


@pytest.fixture(scope="session")
def pipeline(kb):
    return RAGPipeline(CONFIGS["baseline"], kb)


@pytest.fixture(scope="session")
def baseline_eval(kb, golden):
    return evaluate_config(CONFIGS["baseline"], kb, golden)
