"""Config: parseo de env y detección de secretos faltantes."""
import os

from app.config import Config


def test_missing_secrets_lista_los_vacios():
    cfg = Config()  # todo vacío
    missing = cfg.missing_secrets()
    assert "GEMINI_API_KEY" in missing
    assert "YOUTUBE_API_KEY" in missing
    assert "SUPABASE_DB_URL" in missing


def test_missing_secrets_vacio_cuando_estan():
    cfg = Config(gemini_api_key="x", youtube_api_key="y", supabase_db_url="z")
    assert cfg.missing_secrets() == []


def test_from_env_parsea_flags_y_numeros(monkeypatch):
    monkeypatch.setenv("USE_SCRIPT_JUDGE", "true")
    monkeypatch.setenv("USE_EMBED_DEDUP", "no")
    monkeypatch.setenv("MAX_RESULTS_PER_RUN", "7")
    monkeypatch.setenv("EMBED_DEDUP_THRESHOLD", "0.8")
    cfg = Config.from_env()
    assert cfg.use_script_judge is True
    assert cfg.use_embed_dedup is False
    assert cfg.max_results_per_run == 7
    assert cfg.embed_dedup_threshold == 0.8


def test_defaults_viral():
    cfg = Config()
    assert cfg.viral_min_views == 500_000
    assert cfg.viral_min_likes == 30_000
    assert cfg.short_max_seconds == 180
