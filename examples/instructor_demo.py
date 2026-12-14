"""The same task using the `instructor` library from the video, pointed at Ollama.
Requires: pip install -r requirements-instructor.txt  and a running Ollama server."""
import os

try:
    import instructor
    from openai import OpenAI
except ImportError:
    raise SystemExit("Install extras first: pip install -r requirements-instructor.txt")

from llm_connector.schemas import SupportTicket

client = instructor.from_openai(
    OpenAI(base_url=os.getenv("OLLAMA_OPENAI_URL", "http://localhost:11434/v1"), api_key="ollama"),
    mode=instructor.Mode.JSON)

ticket = client.chat.completions.create(
    model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
    response_model=SupportTicket,
    max_retries=3,                      # instructor re-asks on validation failure
    messages=[{"role": "user", "content":
               "Priya from Acme says the payment gateway is down for 3 hours. Fix ASAP."}])
print(ticket.model_dump_json(indent=2))
