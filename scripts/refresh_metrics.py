"""Refresca vistas, likes, comentarios, suscriptores y métricas de lo ya guardado.

Uso:  python -m scripts.refresh_metrics [--missing] [--only VIDEO_ID ...]

- Sin Gemini: solo la API de YouTube (1 unidad de cuota por 50 videos).
- --missing: solo las filas que aún no tienen métricas (o sin x_canal).
- --only: solo esos video_id.
"""
from __future__ import annotations

import argparse
import json
import logging


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None, metavar="VIDEO_ID")
    ap.add_argument("--missing", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from app.config import Config
    from app.factory import build_youtube_api
    from app.metrics import refresh_stored
    from app.store import PostgresStore

    cfg = Config.from_env()
    store = PostgresStore(cfg.supabase_db_url)
    try:
        store.ensure_schema()
        n = refresh_stored(store, build_youtube_api(cfg), only=args.only or None, missing=args.missing)
        with store._conn.cursor() as cur:
            cur.execute("""SELECT count(*), count(like_rate), count(comment_rate), count(views_per_day),
                                  count(x_canal), min(x_canal), max(x_canal) FROM referentes""")
            tot, lr, cr, vpd, xc, xmin, xmax = cur.fetchone()
    finally:
        store.close()
    print(json.dumps({"actualizados": n, "total": tot, "con_like_rate": lr, "con_comment_rate": cr,
                      "con_views_per_day": vpd, "con_x_canal": xc,
                      "x_canal_min": xmin, "x_canal_max": xmax}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
