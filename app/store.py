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
                     transcript, analysis, script, niche_reason)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (platform, video_id) DO UPDATE SET
                    url=EXCLUDED.url, account=EXCLUDED.account,
                    title=EXCLUDED.title, published_at=EXCLUDED.published_at,
                    duration_seconds=EXCLUDED.duration_seconds,
                    views=EXCLUDED.views, likes=EXCLUDED.likes,
                    summary=EXCLUDED.summary, transcript=EXCLUDED.transcript,
                    analysis=EXCLUDED.analysis, script=EXCLUDED.script,
                    niche_reason=EXCLUDED.niche_reason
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
                ),
            )
            inserted = cur.fetchone()[0]
        return bool(inserted)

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
"""
