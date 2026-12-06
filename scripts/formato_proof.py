"""Revisa en la DB que los guiones respeten el formato del original.

Uso:  python -m scripts.formato_proof
"""
import json
from collections import Counter

from app.config import Config
from app.llm_steps import cambia_formato_sin_explicar, formato_no_factible, inventa_persona_hablando
from app.models import Script, VideoAnalysis
from app.store import PostgresStore


def main() -> int:
    s = PostgresStore(Config.from_env().supabase_db_url)
    with s._conn.cursor() as c:
        c.execute("SELECT video_id, analysis, script FROM referentes")
        rows = c.fetchall()
    s.close()
    tipos, sin_formato, inventa, sin_explicar, no_factible, adaptados = Counter(), [], [], [], [], 0
    for vid, a, sc in rows:
        if not (a or {}).get("formato"):
            sin_formato.append(vid)
            continue
        an = VideoAnalysis(formato=a["formato"])
        sc = sc or {}
        script = Script(desarrollo=sc.get("desarrollo") or [], notas=sc.get("notas", ""),
                        formato=sc.get("formato") or {}, adaptacion_formato=sc.get("adaptacion_formato") or {})
        tipos[str(a["formato"].get("tipo_visual"))] += 1
        if formato_no_factible(script):
            no_factible.append(vid)
        if inventa_persona_hablando(an, script):
            inventa.append(vid)
        if cambia_formato_sin_explicar(an, script):
            sin_explicar.append(vid)
        if str(script.adaptacion_formato.get("cambia", "")).strip().lower() not in ("", "nada", "ninguno"):
            adaptados += 1
    print(json.dumps({
        "total": len(rows),
        "con_formato": len(rows) - len(sin_formato),
        "sin_formato (análisis viejo)": sin_formato,
        "tipo_visual_original": dict(tipos),
        "guiones que adaptan el formato (y lo explican)": adaptados,
        "inventan persona hablando (deben ser 0)": inventa,
        "cambian formato sin explicar (deben ser 0)": sin_explicar,
        "piden animación 3D que el gym no puede grabar (deben ser 0)": no_factible,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
