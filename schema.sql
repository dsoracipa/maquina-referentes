-- Esquema de la máquina de referentes (Supabase Postgres).
-- Aplícalo con:  psql "$SUPABASE_DB_URL" -f schema.sql
-- (o pégalo en el SQL Editor de Supabase)

CREATE TABLE IF NOT EXISTS referentes (
    id               BIGSERIAL PRIMARY KEY,
    platform         TEXT NOT NULL,
    video_id         TEXT NOT NULL,
    url              TEXT NOT NULL,
    account          TEXT,
    channel_id       TEXT,
    title            TEXT,
    published_at     TIMESTAMPTZ,
    duration_seconds INTEGER,
    views            BIGINT,
    likes            BIGINT,
    summary          TEXT,
    transcript       TEXT,
    analysis         JSONB,
    script           JSONB,
    niche_reason     TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (platform, video_id)
);
CREATE INDEX IF NOT EXISTS idx_referentes_created ON referentes (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_referentes_channel ON referentes (channel_id);

CREATE TABLE IF NOT EXISTS runs (
    run_id             BIGSERIAL PRIMARY KEY,
    started_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at        TIMESTAMPTZ,
    candidates         INTEGER NOT NULL DEFAULT 0,
    passed_viral       INTEGER NOT NULL DEFAULT 0,
    passed_niche       INTEGER NOT NULL DEFAULT 0,
    new_saved          INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
    errors             INTEGER NOT NULL DEFAULT 0,
    notes              TEXT
);

CREATE TABLE IF NOT EXISTS app_state (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Métricas extra, corrida de origen y grupos de videos parecidos (migración idempotente)
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS run_id        BIGINT;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS comment_count BIGINT;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS channel_subs  BIGINT;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS like_rate     DOUBLE PRECISION;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS comment_rate  DOUBLE PRECISION;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS views_per_day DOUBLE PRECISION;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS x_canal       DOUBLE PRECISION;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS metrics_at    TIMESTAMPTZ;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS embedding     JSONB;
ALTER TABLE referentes ADD COLUMN IF NOT EXISTS cluster_id    INTEGER;
CREATE INDEX IF NOT EXISTS idx_referentes_run ON referentes (run_id);

CREATE TABLE IF NOT EXISTS clusters (
    cluster_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    size       INTEGER NOT NULL,
    signature  TEXT,
    detail     JSONB,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Referentes viejos: la corrida de origen se deduce de created_at (una sola vez)
UPDATE referentes f SET run_id = r.run_id
FROM runs r
WHERE f.run_id IS NULL AND f.created_at >= r.started_at
  AND f.created_at <= COALESCE(r.finished_at, r.started_at + interval '1 hour');

-- Idea-5 (USE_EMBED_DEDUP): columna de embeddings con pgvector.
-- Descomenta si activas ese interruptor:
-- CREATE EXTENSION IF NOT EXISTS vector;
-- ALTER TABLE referentes ADD COLUMN IF NOT EXISTS embedding vector(768);
