"""Patrones entre los referentes. TODO son números calculados por código (pandas):
sin IA, deterministas y repetibles. La IA solo pone nombre a los grupos (app/clusters.py).

Un "rasgo" es un valor del vocabulario controlado (app/vocab.py), con id "campo:valor",
por ejemplo "tipo_gancho:lista_numerada". Los valores "otro" y los vacíos no cuentan.

shortcut: el lift compara promedios con muestras chicas (decenas de videos); por eso cada
fila trae n_con / n_sin y `confiable` (ambos >= MIN_N). Correlación no es causa.
"""
from __future__ import annotations

import json
from itertools import combinations
from typing import Any, Iterable, Optional

import pandas as pd

MIN_N = 3  # mínimo de videos con y sin el rasgo para llamar "confiable" a un lift

# (objeto de analysis, campo)
CAMPOS_RASGO: tuple[tuple[str, str], ...] = (
    ("rasgos", "tipo_gancho"), ("rasgos", "estructura"), ("rasgos", "tipo_cta"), ("rasgos", "tono"),
    ("rasgos", "tema"), ("rasgos", "zona_corporal"),
    ("formato", "tipo_visual"), ("formato", "audio"), ("formato", "ritmo_cortes"),
    ("formato", "musica_ritmo"), ("formato", "estilo_texto_pantalla"),
)
ETIQUETA_CAMPO = {
    "tipo_gancho": "Gancho", "estructura": "Estructura", "tipo_cta": "CTA", "tono": "Tono", "tema": "Tema",
    "zona_corporal": "Zona", "tipo_visual": "Formato visual", "audio": "Audio", "ritmo_cortes": "Ritmo de cortes",
    "musica_ritmo": "Música", "estilo_texto_pantalla": "Texto en pantalla",
    "elemento_visual": "Elemento visual", "persona_hablando": "Persona hablando",
}
NUM_COLS = ("views", "likes", "like_rate", "comment_rate", "views_per_day", "x_canal", "duration_seconds")
AVISO = ("Correlación no es causa: son pocos videos y todos ya son virales, así que un rasgo común "
         "puede ser solo el estilo del nicho. Úsalo como pista para probar, no como regla.")


def _dict(v: Any) -> dict:
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v:
        try:
            d = json.loads(v)
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}
    return {}


def traits_of(analysis: Any) -> frozenset[str]:
    """Rasgos de un video como ids "campo:valor" (sin 'otro' ni vacíos)."""
    a = _dict(analysis)
    out: set[str] = set()
    for obj, campo in CAMPOS_RASGO:
        v = _dict(a.get(obj)).get(campo)
        if isinstance(v, str) and v and v != "otro":
            out.add(f"{campo}:{v}")
    formato = _dict(a.get("formato"))
    for e in formato.get("elementos_visuales_clave") or []:
        if isinstance(e, str) and e and e != "otro":
            out.add(f"elemento_visual:{e}")
    hablando = formato.get("hay_persona_hablando")
    if isinstance(hablando, bool):
        out.add(f"persona_hablando:{'si' if hablando else 'no'}")
    return frozenset(out)


def pretty(trait: str) -> str:
    campo, _, valor = trait.partition(":")
    return f"{ETIQUETA_CAMPO.get(campo, campo)}: {valor.replace('_', ' ')}"


def build_frame(rows: Iterable[dict]) -> pd.DataFrame:
    """DataFrame con una fila por referente. Solo los que tienen análisis con rasgos
    cuentan como 'analizados' (columna `analizado`)."""
    recs = []
    for r in rows:
        a = _dict(r.get("analysis"))
        formato, rasgos = _dict(a.get("formato")), _dict(a.get("rasgos"))
        t = traits_of(a)
        rec = {c: r.get(c) for c in NUM_COLS}
        rec.update(
            video_id=r.get("video_id"), title=r.get("title"), account=r.get("account"),
            cluster_id=r.get("cluster_id"), traits=t, analizado=bool(t),
            gancho=rasgos.get("tipo_gancho") if isinstance(rasgos.get("tipo_gancho"), str) else None,
            cortes_por_10s=formato.get("cortes_por_10s"),
        )
        recs.append(rec)
    df = pd.DataFrame(recs, columns=["video_id", "title", "account", "cluster_id", "traits", "analizado",
                                     "gancho", "cortes_por_10s", *NUM_COLS])
    for c in (*NUM_COLS, "cortes_por_10s"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    return df


def _analizados(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["analizado"]] if len(df) else df


def _has(df: pd.DataFrame, trait: str) -> pd.Series:
    return df["traits"].apply(lambda s: trait in s)


def _mean(s: pd.Series) -> Optional[float]:
    s = s.dropna()
    return float(s.mean()) if len(s) else None


def _median(s: pd.Series) -> Optional[float]:
    s = s.dropna()
    return float(s.median()) if len(s) else None


def _ratio(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return a / b if a is not None and b else None


def trait_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Cuántos videos usan cada rasgo y qué parte del total es."""
    d = _analizados(df)
    total = len(d)
    cols = ["trait", "campo", "valor", "n", "total", "share", "frase"]
    if not total:
        return pd.DataFrame(columns=cols)
    counts: dict[str, int] = {}
    for s in d["traits"]:
        for t in s:
            counts[t] = counts.get(t, 0) + 1
    rows = []
    for t, n in counts.items():
        campo, _, valor = t.partition(":")
        rows.append({"trait": t, "campo": campo, "valor": valor, "n": n, "total": total, "share": n / total,
                     "frase": f"{n} de {total} · {pretty(t)}"})
    return pd.DataFrame(rows, columns=cols).sort_values(["n", "trait"], ascending=[False, True],
                                                        ignore_index=True)


def trait_lift(df: pd.DataFrame, min_n: int = MIN_N) -> pd.DataFrame:
    """Por rasgo: promedio de vistas y like_rate CON vs SIN el rasgo, y la razón (lift).
    Solo rasgos presentes en al menos uno y ausentes en al menos uno."""
    d = _analizados(df)
    cols = ["trait", "n_con", "n_sin", "vistas_con", "vistas_sin", "lift_vistas", "like_rate_con",
            "like_rate_sin", "lift_like_rate", "mediana_vistas_con", "mediana_vistas_sin", "confiable"]
    rows = []
    for t in trait_counts(d)["trait"] if len(d) else []:
        m = _has(d, t)
        con, sin = d[m], d[~m]
        if con.empty or sin.empty:
            continue
        vc, vs = _mean(con["views"]), _mean(sin["views"])
        lc, ls = _mean(con["like_rate"]), _mean(sin["like_rate"])
        rows.append({
            "trait": t, "n_con": len(con), "n_sin": len(sin), "vistas_con": vc, "vistas_sin": vs,
            "lift_vistas": _ratio(vc, vs), "like_rate_con": lc, "like_rate_sin": ls,
            "lift_like_rate": _ratio(lc, ls), "mediana_vistas_con": _median(con["views"]),
            "mediana_vistas_sin": _median(sin["views"]),
            "confiable": len(con) >= min_n and len(sin) >= min_n,
        })
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values(["confiable", "lift_vistas"], ascending=[False, False], ignore_index=True,
                           na_position="last")


def rasgos_universales(df: pd.DataFrame, max_share: float = 0.8) -> list[str]:
    """Rasgos que tiene más del max_share de los videos (el "estilo base" del nicho)."""
    tc = trait_counts(df)
    return list(tc[tc["share"] > max_share]["trait"]) if len(tc) else []


def top_combinations(df: pd.DataFrame, sizes: tuple[int, ...] = (2, 3), min_count: int = MIN_N,
                     top: int = 10, max_share: float = 0.8) -> pd.DataFrame:
    """Combinaciones de 2-3 rasgos que se repiten en >= min_count videos. Si varias describen
    exactamente los mismos videos, solo se muestra una (no aportan nada nuevo).
    Los rasgos que casi todos tienen (share > max_share) no cuentan: no distinguen a nadie."""
    d = _analizados(df)
    cols = ["combo", "size", "n", "total", "vistas_prom", "like_rate_prom"]
    tc = trait_counts(d)
    comunes = set(rasgos_universales(d, max_share))
    counts: dict[tuple[str, ...], list[int]] = {}
    for pos, s in enumerate(d["traits"]):
        for k in sizes:
            for c in combinations(sorted(s - comunes), k):
                counts.setdefault(c, []).append(pos)
    keep = {c: p for c, p in counts.items() if len(p) >= min_count}
    # Varias combinaciones pueden describir exactamente los mismos videos: dejo UNA por grupo de
    # videos, la más grande y, a igual tamaño, la de rasgos más raros (la que mejor los distingue).
    share = dict(zip(tc["trait"], tc["share"])) if len(tc) else {}
    best: dict[tuple[int, ...], tuple[str, ...]] = {}
    for c, p in sorted(keep.items()):
        key = tuple(p)
        cur = best.get(key)
        rank = lambda x: (-len(x), sum(share.get(t, 0) for t in x), x)  # noqa: E731
        if cur is None or rank(c) < rank(cur):
            best[key] = c
    closed = {c: list(k) for k, c in best.items()}
    rows = []
    for c, pos in closed.items():
        sub = d.iloc[pos]
        rows.append({"combo": " + ".join(pretty(t) for t in c), "size": len(c), "n": len(pos), "total": len(d),
                     "vistas_prom": _mean(sub["views"]), "like_rate_prom": _mean(sub["like_rate"])})
    out = pd.DataFrame(rows, columns=cols)
    if out.empty:
        return out
    return out.sort_values(["n", "size", "combo"], ascending=[False, False, True], ignore_index=True).head(top)


def duration_stats(df: pd.DataFrame) -> dict[str, Optional[float]]:
    df = _analizados(df)   # misma muestra que el resto de los patrones
    return {
        "n": int(df["duration_seconds"].notna().sum()),
        "duracion_media": _mean(df["duration_seconds"]), "duracion_mediana": _median(df["duration_seconds"]),
        "n_cortes": int(df["cortes_por_10s"].notna().sum()),
        "cortes_por_10s_media": _mean(df["cortes_por_10s"]), "cortes_por_10s_mediana": _median(df["cortes_por_10s"]),
    }


def hook_vs_views(df: pd.DataFrame) -> pd.DataFrame:
    """Tipo de gancho contra vistas, like_rate y x_canal (promedios) y cuántos videos."""
    cols = ["gancho", "n", "vistas_prom", "vistas_mediana", "like_rate_prom", "x_canal_prom"]
    d = df[df["gancho"].notna()]
    if d.empty:
        return pd.DataFrame(columns=cols)
    rows = [{"gancho": g, "n": len(sub), "vistas_prom": _mean(sub["views"]), "vistas_mediana": _median(sub["views"]),
             "like_rate_prom": _mean(sub["like_rate"]), "x_canal_prom": _mean(sub["x_canal"])}
            for g, sub in d.groupby("gancho")]
    return pd.DataFrame(rows, columns=cols).sort_values(["n", "vistas_prom"], ascending=False, ignore_index=True)


def fmt_pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def top_findings(df: pd.DataFrame, n: int = 5) -> list[dict]:
    """Hasta n hallazgos "qué comparten los virales". Cada texto sale de un número calculado
    aquí (campo `numeros`); ninguno lo escribe una IA. Los de lift solo si son confiables."""
    d = _analizados(df)
    if d.empty:
        return []
    cands: list[dict] = []
    tc = trait_counts(d)
    comunes = tc[tc["share"] >= 0.5].head(3)
    if not comunes.empty:
        txt = "; ".join(f"{r.n} de {r.total} ({fmt_pct(r.share)}) tienen {pretty(r.trait)}" for r in comunes.itertuples())
        cands.append({"titulo": "Lo que más se repite", "texto": txt,
                      "numeros": {r.trait: [int(r.n), int(r.total)] for r in comunes.itertuples()}})
    combos = top_combinations(d)
    if not combos.empty:
        c = combos.iloc[0]
        cands.append({"titulo": "Combinación que se repite",
                      "texto": f"{c['combo']} aparecen juntos en {int(c['n'])} de {int(c['total'])} videos",
                      "numeros": {"n": int(c["n"]), "total": int(c["total"])}})
    lift = trait_lift(d)
    ok = lift[lift["confiable"]] if len(lift) else lift
    if not ok.empty:
        v = ok.sort_values("lift_vistas", ascending=False).iloc[0]
        if v["lift_vistas"] and v["lift_vistas"] > 1:
            cands.append({"titulo": "Rasgo con más vistas",
                          "texto": (f"Los videos con {pretty(v['trait'])} ({int(v['n_con'])}) promedian "
                                    f"{v['lift_vistas']:.1f}× las vistas de los demás ({int(v['n_sin'])})"),
                          "numeros": {"trait": v["trait"], "lift_vistas": round(float(v["lift_vistas"]), 2),
                                      "n_con": int(v["n_con"]), "n_sin": int(v["n_sin"])}})
        okl = ok.dropna(subset=["lift_like_rate"])
        if not okl.empty:
            w = okl.sort_values("lift_like_rate", ascending=False).iloc[0]
            if w["lift_like_rate"] > 1:
                cands.append({"titulo": "Rasgo con más likes por vista",
                              "texto": (f"Con {pretty(w['trait'])} el like_rate promedio es {fmt_pct(w['like_rate_con'])} "
                                        f"contra {fmt_pct(w['like_rate_sin'])} sin él ({int(w['n_con'])} vs {int(w['n_sin'])} videos)"),
                              "numeros": {"trait": w["trait"], "lift_like_rate": round(float(w["lift_like_rate"]), 2),
                                          "n_con": int(w["n_con"]), "n_sin": int(w["n_sin"])}})
    xs = d["x_canal"].dropna()
    if len(xs):
        k = int((xs >= 1).sum())
        cands.append({"titulo": "Canales chicos que se volvieron virales",
                      "texto": (f"En {k} de {len(xs)} videos las vistas superan a los suscriptores del canal "
                                f"(x_canal ≥ 1; mediana {xs.median():.1f}×): señal de que el formato pesó más que la audiencia del canal"),
                      "numeros": {"x_canal_mayor_1": k, "total": len(xs), "mediana": round(float(xs.median()), 2)}})
    st = duration_stats(d)
    if st["duracion_mediana"] is not None:
        extra = (f" y {st['cortes_por_10s_mediana']:.1f} cortes por cada 10 s"
                 if st["cortes_por_10s_mediana"] is not None else "")
        cands.append({"titulo": "Duración y ritmo",
                      "texto": f"Duración mediana {st['duracion_mediana']:.0f} s (media {st['duracion_media']:.0f} s){extra}",
                      "numeros": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in st.items()}})
    hv = hook_vs_views(d)
    hv = hv[hv["n"] >= MIN_N]
    if not hv.empty:
        h = hv.sort_values("vistas_prom", ascending=False).iloc[0]
        cands.append({"titulo": "Gancho con más vistas",
                      "texto": f"El gancho «{str(h['gancho']).replace('_', ' ')}» ({int(h['n'])} videos) promedia "
                               f"{h['vistas_prom'] / 1e6:.1f} M de vistas",
                      "numeros": {"gancho": h["gancho"], "n": int(h["n"]), "vistas_prom": round(float(h["vistas_prom"]))}})
    orden = ["Lo que más se repite", "Combinación que se repite", "Rasgo con más vistas",
             "Canales chicos que se volvieron virales", "Duración y ritmo",
             "Rasgo con más likes por vista", "Gancho con más vistas"]
    cands.sort(key=lambda c: orden.index(c["titulo"]))
    return [{**c, "respaldo": "datos"} for c in cands[:n]]


def resumen_muestra(df: pd.DataFrame) -> dict[str, Any]:
    d = _analizados(df)
    return {"n_total": int(len(df)), "n_analizados": int(len(d)), "aviso": AVISO}
