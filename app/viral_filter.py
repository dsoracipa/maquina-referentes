"""Filtro de viralidad. SOLO código con los números reales del video.

Reglas (del enunciado):
  - views  >= 500.000  Y  likes >= 30.000
  - si falta views o likes -> rechaza
Nunca interviene una IA aquí.
"""
from __future__ import annotations

from .models import Candidate


class ThresholdViralFilter:
    def __init__(self, min_views: int = 500_000, min_likes: int = 30_000) -> None:
        self.min_views = min_views
        self.min_likes = min_likes

    def passes(self, c: Candidate) -> bool:
        if c.views is None or c.likes is None:
            return False
        return c.views >= self.min_views and c.likes >= self.min_likes
