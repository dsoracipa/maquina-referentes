"""Experimento para decidir los interruptores idea-5 con datos reales.

- USE_SCRIPT_JUDGE: puntúa N guiones ya guardados. Si casi todos pasan el
  umbral, el juez solo añade llamadas.
- USE_EMBED_DEDUP: embeddings de los títulos guardados; cuenta pares con
  coseno >= umbral (casi-duplicados que el dedup exacto no ve).

Uso:  python -m scripts.flag_experiment [N]
"""
import json
import sys

from app.config import Config
from app.dedup import cosine
from app.gemini_client import GeminiClient
from app.llm_steps import GeminiScriptJudge
from app.models import Candidate, Script, VideoAnalysis
from app.store import PostgresStore


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    cfg = Config.from_env()
    s = PostgresStore(cfg.supabase_db_url)
    with s._conn.cursor() as c:
        c.execute("SELECT video_id, title, url, analysis, script FROM referentes ORDER BY created_at")
        rows = c.fetchall()
    s.close()
    g = GeminiClient(cfg.gemini_api_key, embed_model=cfg.gemini_embed_model)

    # --- juez de guion ---
    judge = GeminiScriptJudge(g, cfg.gemini_judge_model)
    scores = []
    for vid, title, url, an, sc in rows[:n]:
        cand = Candidate("youtube", vid, url, title, "", "", None, None, None, None)
        analysis = VideoAnalysis(summary=an.get("summary", ""), hook=an.get("hook", ""))
        script = Script(hook=sc.get("hook", ""), desarrollo=sc.get("desarrollo", []), cta=sc.get("cta", ""))
        score, _ = judge.score(cand, analysis, script)
        scores.append(score)
    low = sum(1 for x in scores if x < cfg.script_judge_min_score)

    # --- ¿reescribir con el comentario del juez mejora los bajos? ---
    from app.llm_steps import GeminiScriptWriter
    writer = GeminiScriptWriter(g, cfg.gemini_script_model, cfg.niche, cfg.niche_city)
    rewrites = []
    for (vid, title, url, an, sc), score in zip(rows[:n], scores):
        if score >= cfg.script_judge_min_score:
            continue
        cand = Candidate("youtube", vid, url, title, "", "", None, None, None, None)
        analysis = VideoAnalysis(summary=an.get("summary", ""), hook=an.get("hook", ""),
                                 beats=an.get("beats", []), cta=an.get("cta", ""),
                                 on_screen_text=an.get("on_screen_text", []))
        old = Script(hook=sc.get("hook", ""), desarrollo=sc.get("desarrollo", []), cta=sc.get("cta", ""))
        _, comment = judge.score(cand, analysis, old)
        try:
            new = writer.write(cand, analysis, feedback=comment)
            new_score, _ = judge.score(cand, analysis, new)
        except Exception as e:  # noqa: BLE001
            new_score = None
        rewrites.append({"video_id": vid, "antes": score, "despues": new_score})

    # --- dedup por embeddings ---
    embs = [(vid, title, g.embed(title)) for vid, title, *_ in rows]
    pairs = []
    for i in range(len(embs)):
        for j in range(i + 1, len(embs)):
            sim = cosine(embs[i][2], embs[j][2])
            if sim >= cfg.embed_dedup_threshold:
                pairs.append({"a": embs[i][1], "b": embs[j][1], "sim": round(sim, 3)})

    print(json.dumps({
        "script_judge": {"n": len(scores), "scores": scores, "bajo_umbral": low,
                         "umbral": cfg.script_judge_min_score, "reescrituras": rewrites},
        "embed_dedup": {"n": len(embs), "umbral": cfg.embed_dedup_threshold,
                        "pares_casi_duplicados": pairs},
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
