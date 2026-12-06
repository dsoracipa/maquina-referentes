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
    comment_count: Optional[int] = None
    channel_subs: Optional[int] = None   # suscriptores del canal (None si están ocultos)

    def is_short(self, max_seconds: int) -> bool:
        return self.duration_seconds is not None and self.duration_seconds <= max_seconds


@dataclass
class VideoAnalysis:
    """Resultado del análisis de video (Gemini)."""
    summary: str = ""
    transcript: str = ""
    hook: str = ""
    # [{timestamp, duracion_seg, lo_que_se_ve, lo_que_se_oye, texto_en_pantalla}]
    beats: list[dict[str, Any]] = field(default_factory=list)
    on_screen_text: list[str] = field(default_factory=list)
    cta: str = ""
    why_it_worked: list[str] = field(default_factory=list)
    # Cómo se ve y se oye, vocabulario fijo (app/vocab.py): {tipo_visual, audio,
    # hay_persona_hablando, ritmo_cortes, cortes_por_10s, musica_ritmo, musica_tipo,
    # estilo_texto_pantalla, elementos_visuales_clave, descripcion}
    formato: dict[str, Any] = field(default_factory=dict)
    # Rasgos de contenido con vocabulario fijo (app/vocab.py): {tipo_gancho, estructura,
    # tipo_cta, tono, tema, zona_corporal}; "otro" lleva "<campo>_detalle".
    rasgos: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Script:
    """Guion de 30-60s para el negocio del nicho."""
    hook: str = ""
    # [{beat, duracion_seg, lo_que_se_ve, lo_que_se_oye, texto_en_pantalla}]
    desarrollo: list[dict[str, Any]] = field(default_factory=list)
    cta: str = ""
    duracion_estimada_seg: Optional[int] = None
    notas: str = ""
    formato: dict[str, Any] = field(default_factory=dict)              # {tipo_visual, hay_persona_hablando, audio}
    adaptacion_formato: dict[str, Any] = field(default_factory=dict)   # {se_mantiene, cambia, por_que}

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
    run_id: Optional[int] = None

    def db_row(self) -> dict[str, Any]:
        from .metrics import compute_metrics  # import local: metrics no depende de models

        c = self.candidate
        return {
            **compute_metrics(c.views, c.likes, c.comment_count, c.published_at, c.channel_subs),
            "comment_count": c.comment_count,
            "channel_subs": c.channel_subs,
            "run_id": self.run_id,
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
