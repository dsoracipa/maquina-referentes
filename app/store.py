"""Store: Supabase Postgres vía psycopg 3.

Tablas:
  referentes(id, platform, video_id, url, account, channel_id, title,
             published_at, duration_seconds, views, likes, summary,
             transcript, analysis jsonb, script jsonb, niche_reason,
             created_at)  UNIQUE(platform, video_id)
  runs(run_id, started_at, finished_at, candidates, passed_viral,
       passed_niche, new_saved, duplicates_skipped, errors, notes)
  app_state(key PK, value)   -- rotación/paginación

El esquema completo también está en schema.sql para aplicarlo a mano.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from .models import Referente, RunStats

log = logging.getLogger(__name__)


class PostgresStore:
    def __init__(self, db_url: str) -> None:
        import psycopg  # import diferido

        self._psycopg = psycopg
        self.db_url = db_url
        self._conn = psycopg.connect(db_url, autocommit=True)

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    # ---- esquema ----
    def ensure_schema(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)

    # ---- runs ----
    def start_run(self, stats: RunStats) -> int:
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO runs (started_at) VALUES (%s) RETURNING run_id",
                (stats.started_at,),
            )
            stats.run_id = cur.fetchone()[0]
        return stats.run_id

    def finish_run(self, stats: RunStats) -> None:
        stats.finish()
        with self._conn.cursor() as cur:
            cur.execute(
                """
                UPDATE runs SET finished_at=%s, candidates=%s, passed_viral=%s,
                    passed_niche=%s, new_saved=%s, duplicates_skipped=%s,
                    errors=%s, notes=%s
                WHERE run_id=%s
                """,
                (
                    stats.finished_at, stats.candidates, stats.passed_viral,
                    stats.passed_niche, stats.new_saved, stats.duplicates_skipped,
                    stats.errors, stats.notes, stats.run_id,
                ),
            )

    # ---- referentes ----
    def exists(self, platform: str, video_id: str) -> bool:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM referentes WHERE platform=%s AND video_id=%s",
                (platform, video_id),
            )
            return cur.fetchone() is not None

    def upsert_referente(self, ref: Referente) -> bool:
        row = ref.db_row()
        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO referentes
                    (platform, video_id, url, account, channel_id, title,
                     published_at, duration_seconds, views, likes, summary,
                     transcript, analysis, script, niche_reason,
                     comment_count, channel_subs, like_rate, comment_rate,
                     views_per_day, x_canal, run_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (platform, video_id) DO UPDATE SET
                    url=EXCLUDED.url, account=EXCLUDED.account,
                    title=EXCLUDED.title, published_at=EXCLUDED.published_at,
                    duration_seconds=EXCLUDED.duration_seconds,
                    views=EXCLUDED.views, likes=EXCLUDED.likes,
                    summary=EXCLUDED.summary, transcript=EXCLUDED.transcript,
                    analysis=EXCLUDED.analysis, script=EXCLUDED.script,
                    niche_reason=EXCLUDED.niche_reason,
                    comment_count=COALESCE(EXCLUDED.comment_count, referentes.comment_count),
                    channel_subs=COALESCE(EXCLUDED.channel_subs, referentes.channel_subs),
                    like_rate=COALESCE(EXCLUDED.like_rate, referentes.like_rate),
                    comment_rate=COALESCE(EXCLUDED.comment_rate, referentes.comment_rate),
                    views_per_day=COALESCE(EXCLUDED.views_per_day, referentes.views_per_day),
                    x_canal=COALESCE(EXCLUDED.x_canal, referentes.x_canal),
                    run_id=COALESCE(referentes.run_id, EXCLUDED.run_id)
                RETURNING (xmax = 0) AS inserted
                """,
                (
                    row["platform"], row["video_id"], row["url"], row["account"],
                    row["channel_id"], row["title"], row["published_at"],
                    row["duration_seconds"], row["views"], row["likes"],
                    row["summary"], row["transcript"],
                    json.dumps(row["analysis"], ensure_ascii=False),
                    json.dumps(row["script"], ensure_ascii=False),
                    row["niche_reason"],
                    row["comment_count"], row["channel_subs"], row["like_rate"],
                    row["comment_rate"], row["views_per_day"], row["x_canal"],
                    row["run_id"],
                ),
            )
            inserted = cur.fetchone()[0]
        return bool(inserted)

    # ---- métricas (refresco de filas ya guardadas) ----
    def metric_rows(self, only: Optional[list[str]] = None, missing: bool = False) -> list[dict]:
        """Filas a refrescar. only=[video_id,...] limita; missing=True solo las sin métricas."""
        sql = "SELECT video_id, channel_id, published_at, views, likes FROM referentes"
        where, params = [], []
        if only:
            where.append("video_id = ANY(%s)")
            params.append(only)
        if missing:
            where.append("(metrics_at IS NULL OR x_canal IS NULL)")
        if where:
            sql += " WHERE " + " AND ".join(where)
        with self._conn.cursor() as cur:
            cur.execute(sql + " ORDER BY created_at", params)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def update_metrics(self, rows: list[dict]) -> int:
        with self._conn.cursor() as cur:
            for r in rows:
                cur.execute(
                    """UPDATE referentes SET views=%s, likes=%s, comment_count=%s, channel_subs=%s,
                           like_rate=%s, comment_rate=%s, views_per_day=%s, x_canal=%s, metrics_at=now()
                       WHERE video_id=%s""",
                    (r["views"], r["likes"], r["comment_count"], r["channel_subs"], r["like_rate"],
                     r["comment_rate"], r["views_per_day"], r["x_canal"], r["video_id"]),
                )
        return len(rows)

    # ---- patrones y grupos ----
    def pattern_rows(self, with_embedding: bool = False) -> list[dict]:
        extra = ", embedding" if with_embedding else ""
        with self._conn.cursor() as cur:
            cur.execute(f"""SELECT video_id, title, account, summary, analysis, views, likes, duration_seconds,
                                   like_rate, comment_rate, views_per_day, x_canal, cluster_id{extra}
                            FROM referentes ORDER BY created_at""")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def save_embeddings(self, embs: dict[str, list[float]]) -> int:
        with self._conn.cursor() as cur:
            for vid, e in embs.items():
                cur.execute("UPDATE referentes SET embedding=%s WHERE video_id=%s", (json.dumps(e), vid))
        return len(embs)

    def load_clusters(self) -> list[dict]:
        with self._conn.cursor() as cur:
            cur.execute("SELECT cluster_id, name, size, signature, detail FROM clusters ORDER BY cluster_id")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def save_clusters(self, result: dict) -> None:
        """Reemplaza los grupos guardados por `result` (salida de app.clusters.build_clusters)."""
        with self._conn.transaction():
            with self._conn.cursor() as cur:
                cur.execute("UPDATE referentes SET cluster_id=NULL")
                cur.execute("DELETE FROM clusters")
                for c in result["clusters"]:
                    detail = {"video_ids": c["video_ids"], "top_traits": c["top_traits"],
                              "k": result["k"], "silhouette": result["silhouette"]}
                    cur.execute("INSERT INTO clusters (cluster_id, name, size, signature, detail) "
                                "VALUES (%s,%s,%s,%s,%s)",
                                (c["cluster_id"], c["name"], c["size"], c["signature"],
                                 json.dumps(detail, ensure_ascii=False)))
                for vid, cid in result["assign"].items():
                    cur.execute("UPDATE referentes SET cluster_id=%s WHERE video_id=%s", (cid, vid))

    def all_summaries(self) -> list[tuple[str, str]]:
        with self._conn.cursor() as cur:
            cur.execute("SELECT video_id, COALESCE(summary,'') FROM referentes")
            return [(r[0], r[1]) for r in cur.fetchall()]

    def winning_channels(self) -> list[str]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT DISTINCT channel_id FROM referentes WHERE channel_id IS NOT NULL AND channel_id<>''"
            )
            return [r[0] for r in cur.fetchall()]

    # ---- estado (rotación/paginación) ----
    def get_state(self, key: str) -> Optional[str]:
        with self._conn.cursor() as cur:
            cur.execute("SELECT value FROM app_state WHERE key=%s", (key,))
            row = cur.fetchone()
            if row is None:
                return None
            return row[0] if row[0] != "" else None

    def set_state(self, key: str, value: str) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO app_state (key, value) VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value
                """,
                (key, value),
            )


SCHEMA_SQL = """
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
"""
