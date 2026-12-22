"""Optional LLM access (generation, Ragas judge, structured output, LLM router)."""
from __future__ import annotations

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def provider() -> str:
    return os.getenv("LLM_PROVIDER", "openai").lower()


def has_llm_credentials() -> bool:
    key = "GOOGLE_API_KEY" if provider() == "google" else "OPENAI_API_KEY"
    return bool(os.getenv(key))


def get_chat_model(temperature: float = 0.0):
    model = os.getenv("LLM_MODEL")
    if provider() == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model or "gemini-2.5-flash", temperature=temperature)
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=model or "gpt-4o-mini", temperature=temperature)


def get_embeddings():
    name = os.getenv("EMBEDDING_MODEL")
    if provider() == "google":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(model=name or "models/gemini-embedding-001")
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=name or "text-embedding-3-small")
