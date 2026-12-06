"""Patrones de los referentes: números (código) y grupos de videos parecidos (embeddings + 1 nombre por grupo).

Uso:
  python -m scripts.patterns                    # solo el reporte de números (sin Gemini, determinista)
  python -m scripts.patterns --cluster          # además: embeddings que falten, k-means, nombres, guardado en DB
  python -m scripts.patterns --cluster --only ID ...   # embeddings solo de esos video_id (el agrupado usa todos)
  python -m scripts.patterns --cluster --force-embed   # rehace todos los embeddings

Los embeddings ya guardados NO se piden de nuevo, y un grupo con los mismos miembros que antes
conserva su nombre (cero llamados a Gemini si nada cambió).
"""
from __future__ import annotations

import argparse
import json
import logging

from app.clusters import build_clusters, embed_rows
from app.patterns import (build_frame, duration_stats, hook_vs_views, resumen_muestra, top_combinations,
                          top_findings, trait_counts, trait_lift)

log = logging.getLogger("patterns")


def report(rows: list[dict]) -> dict:
    df = build_frame(rows)
    tc = trait_counts(df)
    return {
        "muestra": resumen_muestra(df),
        "rasgos_mas_comunes": tc.head(12)[["trait", "frase"]].to_dict("records"),
        "lift_confiable": trait_lift(df).query("confiable").head(8).round(3).to_dict("records"),
        "combinaciones": top_combinations(df).round(3).to_dict("records"),
        "duracion_y_cortes": duration_stats(df),
        "gancho_vs_vistas": hook_vs_views(df).round(3).to_dict("records"),
        "hallazgos": top_findings(df),
    }


def run_cluster(store, client, cfg, only=None, force_embed=False) -> dict:
    rows = store.pattern_rows(with_embedding=True)
    pend = [r for r in rows if (force_embed or not r.get("embedding")) and (not only or r["video_id"] in only)]
    log.info("embeddings por pedir: %d de %d", len(pend), len(rows))
    if pend:
        store.save_embeddings(embed_rows(pend, client.embed))
        rows = store.pattern_rows(with_embedding=True)
    embs = {r["video_id"]: r["embedding"] for r in rows if r.get("embedding")}
    previous = {c["signature"]: c for c in store.load_clusters() if c.get("signature")}
    res = build_clusters(rows, embs, client=client, model=cfg.gemini_niche_model, previous=previous)
    if res["clusters"]:
        store.save_clusters(res)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cluster", action="store_true")
    ap.add_argument("--only", nargs="*", default=None, metavar="VIDEO_ID")
    ap.add_argument("--force-embed", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from app.config import Config
    from app.store import PostgresStore

    cfg = Config.from_env()
    store = PostgresStore(cfg.supabase_db_url)
    try:
        store.ensure_schema()
        out: dict = {}
        if args.cluster:
            from app.gemini_client import GeminiClient
            client = GeminiClient(cfg.gemini_api_key, embed_model=cfg.gemini_embed_model)
            res = run_cluster(store, client, cfg, only=args.only, force_embed=args.force_embed)
            out["grupos"] = {"k": res["k"], "silhouette": res["silhouette"],
                             "clusters": [{k: c[k] for k in ("cluster_id", "name", "size")} for c in res["clusters"]]}
        out.update(report(store.pattern_rows()))
    finally:
        store.close()
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
