"""Modelos de datos que viajan por el pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class Candidate:
    """Un video candidato recogido de una fuente, antes de filtrar."""
    platform: str            # "youtube"
    video_id: str
    url: str
    title: str
    channel_id: str
    channel_title: str
    published_at: Optional[str]      # ISO-8601
    duration_seconds: Optional[int]
    views: Optional[int]
    likes: Optional[int]

    def is_short(self, max_seconds: int) -> bool:
        return self.duration_seconds is not None and self.duration_seconds <= max_seconds


@dataclass
class VideoAnalysis:
    """Resultado del análisis de video (Gemini)."""
    summary: str = ""
    transcript: str = ""
    hook: str = ""
    beats: list[dict[str, Any]] = field(default_factory=list)   # [{timestamp, description}]
    on_screen_text: list[str] = field(default_factory=list)
    cta: str = ""
    why_it_worked: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Script:
    """Guion de 30-60s para el negocio del nicho."""
    hook: str = ""
    desarrollo: list[dict[str, Any]] = field(default_factory=list)  # [{beat, texto, toma, texto_en_pantalla}]
    cta: str = ""
    duracion_estimada_seg: Optional[int] = None
    notas: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Referente:
    """Fila final que se guarda: candidato + análisis + guion."""
    candidate: Candidate
    analysis: VideoAnalysis
    script: Script
    niche_ok: bool = True
    niche_reason: str = ""

    def db_row(self) -> dict[str, Any]:
        c = self.candidate
        return {
            "platform": c.platform,
            "video_id": c.video_id,
            "url": c.url,
            "account": c.channel_title,
            "channel_id": c.channel_id,
            "title": c.title,
            "published_at": c.published_at,
            "duration_seconds": c.duration_seconds,
            "views": c.views,
            "likes": c.likes,
            "summary": self.analysis.summary,
            "transcript": self.analysis.transcript,
            "analysis": self.analysis.to_dict(),
            "script": self.script.to_dict(),
            "niche_reason": self.niche_reason,
        }


@dataclass
class RunStats:
    """Contadores de una corrida (tabla `runs`)."""
    run_id: Optional[int] = None
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    finished_at: Optional[str] = None
    candidates: int = 0
    passed_viral: int = 0
    passed_niche: int = 0
    new_saved: int = 0
    duplicates_skipped: int = 0
    errors: int = 0
    notes: str = ""

    def finish(self) -> None:
        self.finished_at = datetime.now(timezone.utc).isoformat()
