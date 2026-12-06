"""Deduplicación.

- ExactDedup: por (platform, video_id) contra la DB. Siempre activo.
- EmbedDedup (idea-5, flag): además marca near-duplicates por similitud
  de embeddings (Gemini) contra resúmenes ya guardados, usando pgvector
  si está disponible o similitud coseno en memoria como respaldo.
"""
from __future__ import annotations

import math
from typing import Optional

from .interfaces import Store
from .models import Candidate


class ExactDedup:
    def __init__(self, store: Store) -> None:
        self.store = store

    def is_duplicate(self, c: Candidate) -> bool:
        return self.store.exists(c.platform, c.video_id)


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class EmbedDedup:
    """Envuelve un dedup exacto y añade chequeo por embeddings.

    Necesita un `embedder` con .embed(text) -> list[float] y una lista de
    textos de referencia (resúmenes ya guardados). Guarda el embedding del
    último candidato comparado para que el pipeline pueda persistirlo.
    """

    def __init__(
        self,
        store: Store,
        embedder,
        threshold: float = 0.92,
        exact: Optional[ExactDedup] = None,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.threshold = threshold
        self.exact = exact or ExactDedup(store)
        self._ref_embeddings: list[list[float]] = []
        self._loaded = False

    def _load_refs(self) -> None:
        if self._loaded:
            return
        for _vid, summary in self.store.all_summaries():
            if summary:
                try:
                    self._ref_embeddings.append(self.embedder.embed(summary))
                except Exception:
                    continue
        self._loaded = True

    def is_duplicate(self, c: Candidate) -> bool:
        if self.exact.is_duplicate(c):
            return True
        text = c.title or ""
        if not text:
            return False
        self._load_refs()
        try:
            emb = self.embedder.embed(text)
        except Exception:
            return False
        for ref in self._ref_embeddings:
            if cosine(emb, ref) >= self.threshold:
                return True
        self._ref_embeddings.append(emb)  # evita duplicados dentro de la misma corrida
        return False
