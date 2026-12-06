"""Contratos (interfaces) de cada paso del pipeline.

Cada paso es intercambiable: implementa su Protocol y pásalo al Pipeline.
"""
from __future__ import annotations

from typing import Protocol, Iterable, Optional, runtime_checkable

from .models import Candidate, VideoAnalysis, Script, Referente, RunStats


@runtime_checkable
class Source(Protocol):
    def fetch(self, run_stats: RunStats) -> list[Candidate]:
        """Trae candidatos nuevos del nicho. Usa estado en DB para no repetir."""
        ...


@runtime_checkable
class QueryPlanner(Protocol):
    def queries(self) -> list[str]:
        """Devuelve la lista de queries a usar en esta corrida."""
        ...


@runtime_checkable
class ViralFilter(Protocol):
    def passes(self, c: Candidate) -> bool:
        """True si el video cumple el umbral viral. SOLO código, nunca IA."""
        ...


@runtime_checkable
class Dedup(Protocol):
    def is_duplicate(self, c: Candidate) -> bool:
        """True si el candidato ya está guardado (exacto o near-dup)."""
        ...


@runtime_checkable
class NicheJudge(Protocol):
    def is_adaptable(self, c: Candidate, analysis: Optional[VideoAnalysis]) -> tuple[bool, str]:
        """¿Sirve para el nicho? Devuelve (ok, razón)."""
        ...


@runtime_checkable
class VideoAnalyzer(Protocol):
    def analyze(self, c: Candidate) -> VideoAnalysis:
        ...


@runtime_checkable
class ScriptWriter(Protocol):
    def write(self, c: Candidate, analysis: VideoAnalysis, feedback: str = "") -> Script:
        """feedback: comentario del juez de guion para reescribir (idea-5)."""
        ...


@runtime_checkable
class ScriptJudge(Protocol):
    def score(self, c: Candidate, analysis: VideoAnalysis, script: Script) -> tuple[int, str]:
        """Devuelve (puntaje 0-10, comentario)."""
        ...


@runtime_checkable
class Store(Protocol):
    def ensure_schema(self) -> None: ...
    def start_run(self, stats: RunStats) -> int: ...
    def finish_run(self, stats: RunStats) -> None: ...
    def exists(self, platform: str, video_id: str) -> bool: ...
    def upsert_referente(self, ref: Referente) -> bool:
        """Guarda/actualiza. Devuelve True si insertó una fila nueva."""
        ...
    def get_state(self, key: str) -> Optional[str]: ...
    def set_state(self, key: str, value: str) -> None: ...
    def all_summaries(self) -> list[tuple[str, str]]:
        """[(video_id, summary)] de lo ya guardado (para dedup por embeddings)."""
        ...
    def winning_channels(self) -> list[str]:
        """channel_id de canales que ya produjeron un referente."""
        ...
