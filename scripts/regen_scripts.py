"""Rehace análisis (con formato) y guion de los referentes ya guardados.

Uso:  python -m scripts.regen_scripts [--force] [--limit N] [video_id ...]

- NO busca videos nuevos: solo relee las filas de `referentes`.
- En serie, un video a la vez. Si se agota la cuota diaria de Gemini, para;
  al correrlo otra vez sigue con los que faltan (los que ya tienen
  `analysis.formato` y `analysis.rasgos` se saltan, salvo --force).
- Nunca borra filas. Si el análisis o el guion nuevo falla, la fila queda
  como estaba (análisis y guion viejos).
"""
from __future__ import annotations

import argparse
import json
import logging

from app.gemini_client import GeminiQuotaExhausted
from app.models import Candidate, Referente

log = logging.getLogger("regen")

COLS = ("platform, video_id, url, account, channel_id, title, published_at, "
        "duration_seconds, views, likes, niche_reason, analysis")


def row_to_candidate(r: dict) -> Candidate:
    return Candidate(
        platform=r["platform"], video_id=r["video_id"], url=r["url"], title=r["title"] or "",
        channel_id=r["channel_id"] or "", channel_title=r["account"] or "",
        published_at=r["published_at"].isoformat() if hasattr(r["published_at"], "isoformat") else r["published_at"],
        duration_seconds=r["duration_seconds"], views=r["views"], likes=r["likes"],
    )


def ya_rehecho(r: dict) -> bool:
    """Ya tiene el análisis nuevo (formato + rasgos con vocabulario fijo)."""
    a = r.get("analysis")
    if isinstance(a, str):
        a = json.loads(a or "{}")
    return bool((a or {}).get("formato")) and bool((a or {}).get("rasgos"))


def regen_rows(rows: list[dict], analyzer, write_script, upsert, *, force: bool = False) -> dict:
    """Núcleo testeable. write_script(cand, analysis) -> Script; upsert(Referente)."""
    out = {"total": len(rows), "rehechos": 0, "saltados": 0, "fallidos": 0, "fallos": [], "cuota_agotada": False}
    for r in rows:
        if not force and ya_rehecho(r):
            out["saltados"] += 1
            continue
        cand = row_to_candidate(r)
        try:
            analysis = analyzer.analyze(cand)
            script = write_script(cand, analysis)
        except GeminiQuotaExhausted as e:
            log.warning("cuota agotada, paro: %s", e)
            out["cuota_agotada"] = True
            break
        except Exception as e:  # noqa: BLE001 — conserva la fila vieja
            log.warning("falló %s, conservo análisis y guion viejos: %s", cand.video_id, e)
            out["fallidos"] += 1
            out["fallos"].append(cand.video_id)
            continue
        upsert(Referente(candidate=cand, analysis=analysis, script=script,
                         niche_ok=True, niche_reason=r.get("niche_reason") or ""))
        out["rehechos"] += 1
        log.info("ok %s (%s)", cand.video_id, analysis.formato.get("tipo_visual"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_ids", nargs="*")
    ap.add_argument("--force", action="store_true", help="rehace también los que ya tienen formato")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from app.config import Config
    from app.factory import build_pipeline

    pipe, store = build_pipeline(Config.from_env())
    try:
        with store._conn.cursor() as cur:
            if args.video_ids:
                cur.execute(f"SELECT {COLS} FROM referentes WHERE video_id = ANY(%s) ORDER BY created_at",
                            (args.video_ids,))
            else:
                cur.execute(f"SELECT {COLS} FROM referentes ORDER BY created_at")
            cols = [d[0] for d in cur.description]
            rows = [dict(zip(cols, x)) for x in cur.fetchall()]
        if args.limit:
            rows = rows[: args.limit]
        out = regen_rows(rows, pipe.video_analyzer, pipe.write_script, store.upsert_referente, force=args.force)
    finally:
        store.close()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
