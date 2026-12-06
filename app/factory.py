"""Construye el pipeline real desde la Config (todo intercambiable aquí).

Separado de run.py para poder testear el cableado sin ejecutar nada.
"""
from __future__ import annotations

from .config import Config
from .gemini_client import GeminiClient
from .store import PostgresStore
from .youtube_source import YouTubeSource
from .queries import FixedQueryPlanner, GeminiQueryPlanner
from .viral_filter import ThresholdViralFilter
from .dedup import ExactDedup, EmbedDedup
from .embedder import GeminiEmbedder
from .llm_steps import (
    GeminiNicheJudge, GeminiVideoAnalyzer, GeminiScriptWriter, GeminiScriptJudge,
)
from .metrics import refresh_stored
from .pipeline import Pipeline


def build_youtube_api(cfg: Config):
    from googleapiclient.discovery import build  # import diferido
    return build("youtube", "v3", developerKey=cfg.youtube_api_key, cache_discovery=False)


def build_pipeline(cfg: Config) -> tuple[Pipeline, PostgresStore]:
    store = PostgresStore(cfg.supabase_db_url)
    store.ensure_schema()

    gemini = GeminiClient(cfg.gemini_api_key, embed_model=cfg.gemini_embed_model)
    yt_api = build_youtube_api(cfg)

    # Planner (idea-5: USE_QUERY_PLANNER)
    if cfg.use_query_planner:
        winners = [t for _vid, t in store.all_summaries()][:20]
        planner = GeminiQueryPlanner(gemini, cfg.gemini_niche_model, winners)
    else:
        planner = FixedQueryPlanner()

    source = YouTubeSource(
        yt_api, store, planner,
        max_results_per_run=cfg.max_results_per_run,
        pages_per_run=cfg.youtube_pages_per_run,
        short_max_seconds=cfg.short_max_seconds,
        latam_pages_per_run=cfg.latam_pages_per_run,
    )

    viral = ThresholdViralFilter(cfg.viral_min_views, cfg.viral_min_likes)

    # Dedup (idea-5: USE_EMBED_DEDUP)
    if cfg.use_embed_dedup:
        dedup = EmbedDedup(store, GeminiEmbedder(gemini), threshold=cfg.embed_dedup_threshold)
    else:
        dedup = ExactDedup(store)

    analyzer = GeminiVideoAnalyzer(gemini, cfg.gemini_video_model)
    judge = GeminiNicheJudge(gemini, cfg.gemini_niche_model, cfg.niche, cfg.niche_city)
    writer = GeminiScriptWriter(gemini, cfg.gemini_script_model, cfg.niche, cfg.niche_city)

    # Juez de guion (idea-5: USE_SCRIPT_JUDGE)
    script_judge = GeminiScriptJudge(gemini, cfg.gemini_judge_model) if cfg.use_script_judge else None

    pipeline = Pipeline(
        source=source, viral_filter=viral, dedup=dedup,
        video_analyzer=analyzer, niche_judge=judge, script_writer=writer,
        store=store, script_judge=script_judge,
        max_results=cfg.max_results_per_run,
        script_judge_min_score=cfg.script_judge_min_score,
        metrics_refresher=lambda: refresh_stored(store, yt_api),
    )
    return pipeline, store
