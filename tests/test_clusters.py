"""Grupos: texto de análisis, k-means/silhouette en numpy, elección de k, nombre con Gemini mockeado."""
import numpy as np
import pytest

from app.clusters import (analysis_text, embed_rows, kmeans, silhouette, choose_k, name_cluster, fallback_name,
                          build_clusters, signature, top_traits)
from app.gemini_client import GeminiQuotaExhausted


def mk(i, gancho="error_comun", visual="animacion_3d", title=None):
    return {"video_id": f"v{i}", "title": title or f"titulo {i}", "summary": f"resumen {i}",
            "analysis": {"hook": f"gancho {i}",
                         "formato": {"tipo_visual": visual, "audio": "sin_voz", "descripcion": "x"},
                         "rasgos": {"tipo_gancho": gancho, "tono": "educativo", "tipo_cta": "otro"}}}


def blobs(n_per=5, centers=((1, 0, 0), (0, 1, 0), (0, 0, 1)), noise=0.02, seed=1):
    rng = np.random.default_rng(seed)
    pts = [np.array(c) + rng.normal(0, noise, 3) for c in centers for _ in range(n_per)]
    return [list(p) for p in pts]


class FakeGemini:
    def __init__(self, reply="Animación 3D + error común + sin voz", fail=False):
        self.reply, self.fail, self.prompts = reply, fail, []

    def generate_text(self, model, prompt, **kw):
        self.prompts.append(prompt)
        if self.fail:
            raise RuntimeError("caído")
        return self.reply


def test_texto_de_analisis_incluye_formato_rasgos_gancho_y_resumen():
    t = analysis_text(mk(1))
    assert "tipo_visual=animacion_3d" in t and "tipo_gancho=error_comun" in t
    assert "Gancho: gancho 1" in t and "Resumen: resumen 1" in t
    assert "otro" not in t and "descripcion" not in t        # 'otro' y campos libres no ensucian el embedding
    assert analysis_text({"video_id": "x", "analysis": None}) == ""


def test_embed_rows_salta_vacios_y_aisla_fallos():
    def embed(text):
        if "resumen 2" in text:
            raise RuntimeError("falló")
        return [1.0, 2.0]
    rows = [mk(1), mk(2), {"video_id": "v3", "analysis": {}}]
    assert embed_rows(rows, embed, workers=3) == {"v1": [1.0, 2.0]}


def test_embed_rows_propaga_cuota_agotada():
    def embed(_):
        raise GeminiQuotaExhausted("cuota")
    with pytest.raises(GeminiQuotaExhausted):
        embed_rows([mk(1)], embed)


def test_kmeans_separa_tres_grupos_y_es_determinista():
    x = np.array(blobs())
    a, b = kmeans(x, 3, seed=0), kmeans(x, 3, seed=0)
    assert (a == b).all()
    assert sorted(np.bincount(a)) == [5, 5, 5]
    assert len({tuple(sorted(np.where(a == c)[0])) for c in range(3)}) == 3


def test_silhouette_alto_en_grupos_claros_y_bordes():
    x = np.array(blobs())
    assert silhouette(x, kmeans(x, 3)) > 0.9
    assert silhouette(x, np.zeros(len(x), dtype=int)) == -1.0              # un solo grupo
    assert silhouette(x[:3], np.array([0, 1, 2])) == -1.0                  # todos singletons


def test_choose_k_elige_3_y_respeta_el_tope():
    k, labels, sc = choose_k(blobs(), k_max=6)
    assert k == 3 and sc > 0.9 and len(labels) == 15
    k2, _, _ = choose_k(blobs(), k_max=2)
    assert k2 == 2
    assert choose_k(blobs(n_per=1))[0] == 1                                # 3 puntos: un solo grupo
    assert choose_k([[1, 0], [0, 1], [1, 1], [1, 2]], k_max=6)[0] <= 3     # k <= n-1


def test_nombre_de_grupo_con_gemini_mock_y_un_solo_llamado():
    g = FakeGemini(reply="«Animación 3D + error común + sin voz»\nexplicación extra")
    name = name_cluster(g, "m", [mk(1), mk(2)])
    assert name == "Animación 3D + error común + sin voz"
    assert len(g.prompts) == 1 and "animacion 3d" in g.prompts[0].lower() and "titulo 1" in g.prompts[0]


def test_nombre_cae_a_codigo_si_gemini_falla_o_responde_basura():
    assert name_cluster(FakeGemini(fail=True), "m", [mk(1), mk(2)]) == fallback_name([mk(1), mk(2)])
    assert name_cluster(FakeGemini(reply="  "), "m", [mk(1)]) == fallback_name([mk(1)])
    assert name_cluster(FakeGemini(reply="palabra " * 20), "m", [mk(1)]) == fallback_name([mk(1)])
    assert fallback_name([{"analysis": {}}]) == "Grupo sin rasgos"


def _rows_y_embs():
    rows = [mk(i, gancho="error_comun" if i < 5 else "humor" if i < 10 else "reto") for i in range(15)]
    return rows, {f"v{i}": e for i, e in enumerate(blobs())}


def test_build_clusters_asigna_nombra_y_reusa_nombres():
    rows, embs = _rows_y_embs()
    g = FakeGemini()
    res = build_clusters(rows, embs, client=g, model="m")
    assert res["k"] == 3 and len(res["clusters"]) == 3 and len(g.prompts) == 3     # UN llamado por grupo
    assert sum(c["size"] for c in res["clusters"]) == 15 and set(res["assign"]) == set(embs)
    assert [c["cluster_id"] for c in res["clusters"]] == [0, 1, 2]
    prev = {c["signature"]: c for c in res["clusters"]}
    g2 = FakeGemini(reply="otro nombre")
    res2 = build_clusters(rows, embs, client=g2, model="m", previous=prev)
    assert g2.prompts == [] and [c["name"] for c in res2["clusters"]] == [c["name"] for c in res["clusters"]]


def test_build_clusters_sin_embeddings_suficientes():
    rows, embs = _rows_y_embs()
    assert build_clusters(rows, {}, client=FakeGemini())["clusters"] == []
    assert build_clusters(rows, {"v0": embs["v0"]}, client=FakeGemini())["k"] == 0
    r = build_clusters(rows[:2], {k: embs[k] for k in ("v0", "v1")}, client=None)   # 2 videos: un grupo, nombre por código
    assert r["k"] == 1 and r["clusters"][0]["size"] == 2


def test_signature_no_depende_del_orden_y_top_traits():
    assert signature(["b", "a"]) == signature(["a", "b"]) != signature(["a"])
    assert top_traits([mk(1), mk(2), mk(3, gancho="humor")])[0] == ("audio:sin_voz", 3)
