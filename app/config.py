"""Configuración central, cargada de variables de entorno (.env).

Todo es un dataclass inmutable para que los tests puedan construir una
config a mano sin tocar el entorno real.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # dotenv es opcional en producción (los secrets llegan por entorno)
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - entorno sin dotenv
    pass


def _bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on", "y"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Config:
    # Secretos
    gemini_api_key: str = ""
    youtube_api_key: str = ""
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_db_url: str = ""

    # Modelos (intercambiables)
    gemini_niche_model: str = "gemini-3.5-flash-lite"
    gemini_video_model: str = "gemini-3.5-flash-lite"
    gemini_script_model: str = "gemini-3.5-flash-lite"
    gemini_judge_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"

    # Nicho
    niche: str = "gimnasios"
    niche_city: str = "Bogotá"

    # Límites de corrida
    max_results_per_run: int = 12
    youtube_pages_per_run: int = 2
    latam_pages_per_run: int = 1      # pasada extra con sesgo Latam (0 la apaga)
    viral_min_views: int = 500_000
    viral_min_likes: int = 30_000
    short_max_seconds: int = 180

    # Interruptores idea-5
    use_script_judge: bool = True
    use_embed_dedup: bool = False
    use_query_planner: bool = False
    script_judge_min_score: int = 7
    embed_dedup_threshold: float = 0.92

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            youtube_api_key=os.getenv("YOUTUBE_API_KEY", ""),
            supabase_url=os.getenv("SUPABASE_URL", ""),
            supabase_service_key=os.getenv("SUPABASE_SERVICE_KEY", ""),
            supabase_db_url=os.getenv("SUPABASE_DB_URL", ""),
            gemini_niche_model=os.getenv("GEMINI_NICHE_MODEL", "gemini-3.5-flash-lite"),
            gemini_video_model=os.getenv("GEMINI_VIDEO_MODEL", "gemini-3.5-flash-lite"),
            gemini_script_model=os.getenv("GEMINI_SCRIPT_MODEL", "gemini-3.5-flash-lite"),
            gemini_judge_model=os.getenv("GEMINI_JUDGE_MODEL", "gemini-3.5-flash-lite"),
            gemini_embed_model=os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001"),
            niche=os.getenv("NICHE", "gimnasios"),
            niche_city=os.getenv("NICHE_CITY", "Bogotá"),
            max_results_per_run=_int("MAX_RESULTS_PER_RUN", 12),
            youtube_pages_per_run=_int("YOUTUBE_PAGES_PER_RUN", 2),
            latam_pages_per_run=_int("LATAM_PAGES_PER_RUN", 1),
            viral_min_views=_int("VIRAL_MIN_VIEWS", 500_000),
            viral_min_likes=_int("VIRAL_MIN_LIKES", 30_000),
            short_max_seconds=_int("SHORT_MAX_SECONDS", 180),
            use_script_judge=_bool("USE_SCRIPT_JUDGE", True),
            use_embed_dedup=_bool("USE_EMBED_DEDUP", False),
            use_query_planner=_bool("USE_QUERY_PLANNER", False),
            script_judge_min_score=_int("SCRIPT_JUDGE_MIN_SCORE", 7),
            embed_dedup_threshold=_float("EMBED_DEDUP_THRESHOLD", 0.92),
        )

    def missing_secrets(self, *, need_gemini=True, need_youtube=True, need_db=True) -> list[str]:
        """Lista de secretos faltantes para una operación dada (para reportar blocked)."""
        missing: list[str] = []
        if need_gemini and not self.gemini_api_key:
            missing.append("GEMINI_API_KEY")
        if need_youtube and not self.youtube_api_key:
            missing.append("YOUTUBE_API_KEY")
        if need_db and not self.supabase_db_url:
            missing.append("SUPABASE_DB_URL")
        return missing
