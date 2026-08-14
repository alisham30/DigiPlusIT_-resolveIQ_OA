"""Thin wrapper around the OpenAI SDK: one client, embeddings, error type."""
from __future__ import annotations

from openai import OpenAI

from .. import config


class AIUnavailable(Exception):
    """Raised when the AI layer cannot be used (no key, network down, etc.)."""


_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    if not config.ai_available():
        raise AIUnavailable("OPENAI_API_KEY is not configured")
    if _client is None:
        _client = OpenAI(api_key=config.OPENAI_API_KEY)
    return _client


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Batches of 100 to stay under request limits."""
    out: list[list[float]] = []
    for i in range(0, len(texts), 100):
        batch = [t[:6000] for t in texts[i : i + 100]]
        resp = client().embeddings.create(model=config.EMBED_MODEL, input=batch)
        out.extend(d.embedding for d in resp.data)
    return out


def embed_one(text: str) -> list[float]:
    return embed_texts([text])[0]
