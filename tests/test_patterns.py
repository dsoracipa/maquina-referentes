"""Patrones: conteos, lift, combinaciones, duración, gancho vs vistas y hallazgos (todo con números a mano)."""
import json

import pytest

from app.patterns import (build_frame, traits_of, trait_counts, trait_lift, top_combinations, duration_stats,
                          hook_vs_views, top_findings, resumen_muestra, rasgos_universales, pretty)


def row(i, views, likes, gancho="error_comun", visual="animacion_3d", dur=30, cortes=5.0, x_canal=2.0,
        tono="educativo", elementos=("flechas",), hablando=False, analysis=None):
    a = analysis if analysis is not None else {
        "formato": {"tipo_visual": visual, "audio": "voz_en_off", "ritmo_cortes": "rapido", "cortes_por_10s": cortes,
                    "elementos_visuales_clave": list(elementos), "hay_persona_hablando": hablando},
        "rasgos": {"tipo_gancho": gancho, "tono": tono},
    }
    return {"video_id": f"v{i}", "title": f"t{i}", "account": "c", "analysis": a, "views": views, "likes": likes,
            "like_rate": likes / views if views else None, "comment_rate": 0.001, "views_per_day": views / 10,
            "x_canal": x_canal, "duration_seconds": dur, "cluster_id": None}


def sample():
    # 4 con error_comun (1M), 4 con humor (4M): lift de humor = 4.0
    return ([row(i, 1_000_000, 50_000, gancho="error_comun") for i in range(4)] +
            [row(10 + i, 4_000_000, 100_000, gancho="humor", tono="humor", visual="persona_a_camara",
                 hablando=True) for i in range(4)])


def test_traits_ignora_otro_vacios_y_json_en_texto():
    t = traits_of({"formato": {"tipo_visual": "otro", "audio": "", "elementos_visuales_clave": ["flechas", "otro"],
                               "hay_persona_hablando": False},
                   "rasgos": {"tipo_gancho": "pov", "tono": None}})
    assert t == {"elemento_visual:flechas", "persona_hablando:no", "tipo_gancho:pov"}
    assert traits_of(json.dumps({"rasgos": {"tipo_gancho": "pov"}})) == {"tipo_gancho:pov"}
    assert traits_of(None) == frozenset() and traits_of("no es json") == frozenset() and traits_of([1]) == frozenset()


def test_conteos_y_frase():
    tc = trait_counts(build_frame(sample())).set_index("trait")
    assert tc.loc["tipo_gancho:humor", "n"] == 4 and tc.loc["tipo_gancho:humor", "total"] == 8
    assert tc.loc["tipo_gancho:humor", "share"] == 0.5
    assert tc.loc["tipo_gancho:humor", "frase"].startswith("4 de 8")
    assert tc.loc["elemento_visual:flechas", "n"] == 8


def test_sin_filas_o_sin_analisis_no_revienta():
    for rows in ([], [row(1, 10, 1, analysis={})]):
        df = build_frame(rows)
        assert trait_counts(df).empty and trait_lift(df).empty and top_combinations(df).empty
        assert top_findings(df) == []
        assert hook_vs_views(df).empty
    assert resumen_muestra(build_frame([row(1, 10, 1, analysis={})]))["n_analizados"] == 0


def test_lift_vistas_y_like_rate():
    lift = trait_lift(build_frame(sample())).set_index("trait")
    h = lift.loc["tipo_gancho:humor"]
    assert h["n_con"] == 4 and h["n_sin"] == 4
    assert h["vistas_con"] == 4_000_000 and h["vistas_sin"] == 1_000_000 and h["lift_vistas"] == pytest.approx(4.0)
    assert h["like_rate_con"] == pytest.approx(0.025) and h["like_rate_sin"] == pytest.approx(0.05)
    assert h["lift_like_rate"] == pytest.approx(0.5)
    assert bool(h["confiable"])
    assert "elemento_visual:flechas" not in lift.index        # lo tienen todos: no hay "sin"


def test_lift_no_confiable_con_muestra_chica():
    rows = sample() + [row(99, 9_000_000, 90_000, gancho="reto")]
    lift = trait_lift(build_frame(rows)).set_index("trait")
    assert not bool(lift.loc["tipo_gancho:reto", "confiable"])   # 1 solo video con el rasgo
    assert lift.index[0] != "tipo_gancho:reto"                   # los confiables van primero


def test_combinaciones_repetidas_y_cerradas():
    combos = top_combinations(build_frame(sample()), min_count=3, max_share=1.0)
    assert not combos.empty and (combos["n"] >= 3).all()
    # "humor" siempre viene con tono humor y persona a cámara: queda UNA combinación cerrada, no todas las sub-parejas
    humor = combos[combos["combo"].str.contains("humor")]
    assert len(humor) == 1 and humor.iloc[0]["size"] == 3 and humor.iloc[0]["n"] == 4


def test_combinaciones_ignoran_rasgos_casi_universales():
    combos = top_combinations(build_frame(sample()), min_count=3)       # flechas y voz_en_off: 8 de 8
    assert not combos["combo"].str.contains("flechas|voz en off").any()
    assert {"elemento_visual:flechas", "audio:voz_en_off"} <= set(rasgos_universales(build_frame(sample())))


def test_duracion_y_cortes_con_faltantes():
    rows = [row(1, 10, 1, dur=20, cortes=4.0), row(2, 10, 1, dur=40, cortes=None), row(3, 10, 1, dur=90, cortes=6.0)]
    rows[1]["duration_seconds"] = None
    st = duration_stats(build_frame(rows))
    assert st["duracion_media"] == 55 and st["duracion_mediana"] == 55 and st["n"] == 2
    assert st["cortes_por_10s_media"] == 5.0 and st["n_cortes"] == 2
    vacio = duration_stats(build_frame([]))
    assert vacio["duracion_mediana"] is None and vacio["n"] == 0


def test_gancho_vs_vistas():
    hv = hook_vs_views(build_frame(sample())).set_index("gancho")
    assert hv.loc["humor", "n"] == 4 and hv.loc["humor", "vistas_prom"] == 4_000_000
    assert hv.loc["error_comun", "like_rate_prom"] == pytest.approx(0.05)


def test_hallazgos_con_numeros_y_marca_de_respaldo():
    f = top_findings(build_frame(sample()), n=5)
    assert 1 <= len(f) <= 5
    assert all(x["respaldo"] == "datos" and x["numeros"] for x in f)
    textos = " ".join(x["texto"] for x in f)
    assert "4.0×" in textos                       # el lift calculado, no inventado
    assert "mediana 30 s" in textos
    assert len(top_findings(build_frame(sample()), n=2)) == 2


def test_hallazgo_de_lift_solo_si_es_confiable():
    rows = [row(i, 1_000_000, 50_000) for i in range(5)] + [row(50, 50_000_000, 900_000, gancho="reto")]
    textos = " ".join(x["texto"] for x in top_findings(build_frame(rows)))
    assert "reto" not in textos                   # 1 video: no se presenta como patrón


def test_pretty():
    assert pretty("tipo_gancho:lista_numerada") == "Gancho: lista numerada"
    assert pretty("campo_raro:x") == "campo_raro: x"
