import pytest

from fde_eval.llm import has_llm_credentials

try:
    import ragas  # noqa: F401
    HAS_RAGAS = True
except Exception:  # noqa: BLE001
    HAS_RAGAS = False

_skip_llm = pytest.mark.skipif(not has_llm_credentials(), reason="no LLM API key set")
_skip_ragas = pytest.mark.skipif(not (HAS_RAGAS and has_llm_credentials()), reason="ragas not installed or no LLM API key")


def needs_llm(fn):
    return pytest.mark.llm(_skip_llm(fn))


def needs_ragas(fn):
    return pytest.mark.ragas(_skip_ragas(fn))
