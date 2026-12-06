"""Prueba de deduplicación: consulta la DB y muestra que no hay duplicados.

Uso:  python -m scripts.dedup_proof
Imprime:
  - total de referentes
  - cuántos (platform, video_id) distintos hay (deben coincidir: 0 duplicados)
  - cuántos tienen guion (deben ser todos)
  - la tabla `runs`
"""
from __future__ import annotations

import json

from app.config import Config
from app.store import PostgresStore


DEDUP_QUERY = """
SELECT platform, video_id, COUNT(*) AS n
FROM referentes
GROUP BY platform, video_id
HAVING COUNT(*) > 1;
"""


def main() -> int:
    cfg = Config.from_env()
    if cfg.missing_secrets(need_gemini=False, need_youtube=False, need_db=True):
        print("Falta SUPABASE_DB_URL")
        return 2
    store = PostgresStore(cfg.supabase_db_url)
    try:
        with store._conn.cursor() as cur:
            cur.execute("SELECT COUNT(*), COUNT(DISTINCT (platform, video_id)) FROM referentes")
            total, distintos = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM referentes WHERE script IS NOT NULL AND script::text <> '{}'")
            con_guion = cur.fetchone()[0]
            cur.execute(
                "SELECT MIN(views), MIN(likes), MAX(duration_seconds), "
                "COUNT(*) FILTER (WHERE COALESCE(script->>'hook','')<>'' AND COALESCE(script->>'cta','')<>'' "
                "AND jsonb_array_length(COALESCE(script->'desarrollo','[]'::jsonb))>0) FROM referentes"
            )
            min_views, min_likes, max_dur, guiones_completos = cur.fetchone()
            cur.execute(DEDUP_QUERY)
            dups = cur.fetchall()
            cur.execute(
                "SELECT run_id, new_saved, duplicates_skipped, candidates, errors "
                "FROM runs ORDER BY run_id"
            )
            runs = cur.fetchall()

        print(json.dumps({
            "total_referentes": total,
            "distintos_platform_video_id": distintos,
            "sin_duplicados": total == distintos and not dups,
            "con_guion": con_guion,
            "guiones_completos (hook+desarrollo+cta)": guiones_completos,
            "min_views (>=500000)": min_views,
            "min_likes (>=30000)": min_likes,
            "max_duration_seconds (<=180)": max_dur,
            "filas_duplicadas (deben ser 0)": len(dups),
            "runs": [
                {"run_id": r[0], "new_saved": r[1], "duplicates_skipped": r[2],
                 "candidates": r[3], "errors": r[4]} for r in runs
            ],
        }, ensure_ascii=False, indent=2))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
