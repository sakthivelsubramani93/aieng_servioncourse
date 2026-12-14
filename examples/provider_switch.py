"""Same application code, different providers. Only the name changes.

  LLM_PROVIDER=ollama    python -m examples.provider_switch
  LLM_PROVIDER=openai    OPENAI_API_KEY=...    python -m examples.provider_switch
  LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=... python -m examples.provider_switch
"""
from llm_connector import get_connector
from llm_connector.schemas import SupportTicket

conn = get_connector()          # provider chosen by LLM_PROVIDER (default: ollama)
ticket = conn.generate(
    "Customer Ravi says he cannot log in after a password reset and is a bit annoyed.",
    SupportTicket)
print(type(ticket).__name__, ticket.model_dump())
