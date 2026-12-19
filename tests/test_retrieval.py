import pytest


@pytest.mark.parametrize("query,expected_file", [
    ("How do I authenticate API requests?", "01_getting_started.md"),
    ("What is the refund window for monthly Pro?", "05_refunds_billing.md"),
    ("Which regions can I store my data in?", "07_security_compliance.md"),
    ("What uptime SLA does Enterprise get?", "08_sla_support.md"),
    ("webhook signature verification", "06_webhooks.md"),
    ("How much does Pro cost per user?", "02_pricing_plans.md"),
])
def test_top3_contains_expected_document(retriever, query, expected_file):
    assert expected_file in [h.chunk.source for h in retriever.search(query, k=3)]


def test_conflicting_documents_are_both_retrievable(retriever):
    files = {h.chunk.source for h in retriever.search("webhook retries how many attempts", k=4)}
    assert {"06_webhooks.md", "04_changelog.md"} <= files


def test_out_of_scope_query_has_no_relevant_hits(retriever):
    assert not [h for h in retriever.search("What is the CEO salary?", k=3) if h.is_relevant()]
