"""Adaptador de embeddings sobre GeminiClient (para EmbedDedup, idea-5)."""
from __future__ import annotations


class GeminiEmbedder:
    def __init__(self, client) -> None:
        self.client = client

    def embed(self, text: str) -> list[float]:
        return self.client.embed(text)
