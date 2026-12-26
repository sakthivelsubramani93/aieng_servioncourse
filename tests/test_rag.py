import asyncio

import pytest

from reliable_agent.services import Retriever


@pytest.mark.parametrize("tenant,days", [("acme", "20 days"), ("globex", "25 days")])
def test_retrieval_is_tenant_scoped(tenant, days):
    docs = asyncio.run(Retriever().search(tenant, "annual leave"))
    assert len(docs) == 1
    assert days in docs[0]


def test_unknown_tenant_gets_nothing():
    assert asyncio.run(Retriever().search("nobody", "annual leave")) == []
