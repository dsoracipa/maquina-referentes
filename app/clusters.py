"""Grupos de videos parecidos.

1. Texto de análisis de cada referente (formato + rasgos + gancho + resumen) -> embedding de Gemini.
2. k-means (numpy, sobre vectores normalizados = distancia coseno), k de 2 a 6 por silhouette.
3. Cada grupo recibe UN nombre de Gemini a partir de los rasgos de sus miembros. Si Gemini falla
   el nombre sale del código (los rasgos más comunes del grupo).
Solo numpy: sin scikit-learn, para que la app de Streamlit Cloud siga liviana.
"""
from __future__ import annotations

import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Optional

import numpy as np

from .patterns import _dict, pretty, traits_of

log = logging.getLogger(__name__)

K_MAX = 6
EMBED_WORKERS = 3  # dentro del límite gratis por minuto; el cliente ya reintenta con backoff


def analysis_text(row: dict) -> str:
    """Texto que se convierte en embedding: formato + rasgos + gancho + resumen."""
    a = _dict(row.get("analysis"))
    formato, rasgos = _dict(a.get("formato")), _dict(a.get("rasgos"))
    f = "; ".join(f"{k}={v}" for k, v in formato.items()
                  if k not in ("descripcion", "musica_tipo") and v not in (None, "", [], "otro"))
    r = "; ".join(f"{k}={v}" for k, v in rasgos.items() if v not in (None, "", "otro") and not k.endswith("_detalle"))
    partes = [f"Formato: {f}" if f else "", f"Rasgos: {r}" if r else "",
              f"Gancho: {a.get('hook')}" if a.get("hook") else "",
              f"Resumen: {row.get('summary') or a.get('summary') or ''}"]
    return "\n".join(p for p in partes if p and not p.endswith(": ")).strip()


def embed_rows(rows: list[dict], embed: Callable[[str], list[float]], workers: int = EMBED_WORKERS) -> dict[str, list[float]]:
    """{video_id: embedding} de las filas que traen texto. Un fallo deja ese video fuera
    (no rompe a los demás); si la cuota diaria se agota se propaga para parar todo."""
    from .gemini_client import GeminiQuotaExhausted

    items = [(r["video_id"], analysis_text(r)) for r in rows]
    items = [(v, t) for v, t in items if t]
    out: dict[str, list[float]] = {}

    def one(it):
        try:
            return it[0], embed(it[1])
        except GeminiQuotaExhausted:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning("embedding falló para %s: %s", it[0], e)
            return it[0], None

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for vid, emb in ex.map(one, items):
            if emb:
                out[vid] = list(map(float, emb))
    return out


def _normalize(x: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return x / n


def kmeans(x: np.ndarray, k: int, seed: int = 0, n_init: int = 10, iters: int = 100) -> np.ndarray:
    """Etiquetas de k-means (init k-means++), la mejor de n_init corridas. Determinista por seed."""
    rng = np.random.default_rng(seed)
    best_labels, best_inertia = None, np.inf
    for _ in range(n_init):
        centers = [x[rng.integers(len(x))]]
        for _c in range(1, k):
            d2 = np.min(((x[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
            p = d2 / d2.sum() if d2.sum() > 0 else np.full(len(x), 1 / len(x))
            centers.append(x[rng.choice(len(x), p=p)])
        centers = np.array(centers)
        labels = np.zeros(len(x), dtype=int)
        for _i in range(iters):
            labels = ((x[:, None, :] - centers[None]) ** 2).sum(-1).argmin(1)
            new = np.array([x[labels == j].mean(0) if (labels == j).any() else centers[j] for j in range(k)])
            if np.allclose(new, centers):
                break
            centers = new
        inertia = ((x - centers[labels]) ** 2).sum()
        if inertia < best_inertia:
            best_labels, best_inertia = labels, inertia
    return best_labels


def silhouette(x: np.ndarray, labels: np.ndarray) -> float:
    """Silhouette medio (distancia euclídea). Con 1 grupo o todos singletons devuelve -1."""
    ks = np.unique(labels)
    if len(ks) < 2 or len(ks) >= len(x):
        return -1.0
    d = np.sqrt(((x[:, None, :] - x[None]) ** 2).sum(-1))
    s = np.zeros(len(x))
    for i in range(len(x)):
        same = labels == labels[i]
        if same.sum() <= 1:
            continue  # singleton: silhouette 0
        a = d[i, same].sum() / (same.sum() - 1)
        b = min(d[i, labels == c].mean() for c in ks if c != labels[i])
        s[i] = (b - a) / max(a, b) if max(a, b) > 0 else 0.0
    return float(s.mean())


def choose_k(vectors: list[list[float]], k_max: int = K_MAX, seed: int = 0) -> tuple[int, np.ndarray, float]:
    """(k, etiquetas, silhouette) con el k (2..k_max) de mejor silhouette. Con < 4 videos: un solo grupo."""
    x = _normalize(np.array(vectors, dtype=float))
    n = len(x)
    if n < 4:
        return 1, np.zeros(n, dtype=int), 0.0
    best = (1, np.zeros(n, dtype=int), -1.0)
    for k in range(2, min(k_max, n - 1) + 1):
        labels = kmeans(x, k, seed=seed)
        sc = silhouette(x, labels)
        if sc > best[2]:
            best = (k, labels, sc)
    return best


def top_traits(members: list[dict], n: int = 5) -> list[tuple[str, int]]:
    """Rasgos más comunes del grupo [(trait, cuántos)]."""
    cnt: dict[str, int] = {}
    for m in members:
        for t in traits_of(m.get("analysis")):
            cnt[t] = cnt.get(t, 0) + 1
    return sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def fallback_name(members: list[dict]) -> str:
    tt = [pretty(t).split(": ", 1)[1] for t, _ in top_traits(members, 3)]
    return " + ".join(tt).capitalize() if tt else "Grupo sin rasgos"


def signature(video_ids: list[str]) -> str:
    return hashlib.sha1(",".join(sorted(video_ids)).encode()).hexdigest()[:16]


def name_cluster(client, model: str, members: list[dict]) -> str:
    """UN llamado a Gemini: nombre corto (máx. 6 palabras) a partir de los rasgos de los miembros."""
    lines = [f"- «{m.get('title', '')}»: " + ", ".join(pretty(t) for t in sorted(traits_of(m.get("analysis"))))
             for m in members[:12]]
    prompt = (
        "Estos videos cortos de gimnasio son parecidos entre sí. Con sus rasgos, escribe UN nombre corto en "
        "español (máximo 6 palabras) que diga qué los une, por ejemplo «Animación 3D + error común + sin voz». "
        "Responde SOLO el nombre, sin comillas ni explicación.\n" + "\n".join(lines)
    )
    try:
        lines = (client.generate_text(model, prompt) or "").strip().splitlines()
        text = lines[0].strip().strip("«»\"'` ") if lines else ""
    except Exception as e:  # noqa: BLE001
        log.warning("no pude nombrar el grupo con Gemini: %s", e)
        text = ""
    if not text or len(text.split()) > 12:
        return fallback_name(members)
    return text[:80]


def build_clusters(rows: list[dict], embeddings: dict[str, list[float]], client=None, model: str = "",
                   previous: Optional[dict[str, dict]] = None, k_max: int = K_MAX) -> dict[str, Any]:
    """Agrupa los referentes que tienen embedding y nombra cada grupo.

    previous: {signature: {"name": ...}} de una corrida anterior; un grupo con los mismos miembros
    reutiliza su nombre sin llamar a Gemini.
    Devuelve {"k", "silhouette", "assign": {video_id: cluster_id}, "clusters": [{cluster_id, name, size,
    signature, video_ids, top_traits}]}. Con < 2 videos con embedding no hay grupos.
    """
    con = [r for r in rows if r["video_id"] in embeddings]
    if len(con) < 2:
        return {"k": 0, "silhouette": None, "assign": {}, "clusters": []}
    k, labels, sc = choose_k([embeddings[r["video_id"]] for r in con], k_max=k_max)
    previous = previous or {}
    clusters, assign = [], {}
    # ids estables: ordenados por tamaño desc y luego por primer video
    groups = sorted(({int(c) for c in set(labels)}),
                    key=lambda c: (-int((labels == c).sum()), min(r["video_id"] for r, l in zip(con, labels) if l == c)))
    for new_id, c in enumerate(groups):
        members = [r for r, l in zip(con, labels) if l == c]
        ids = [m["video_id"] for m in members]
        sig = signature(ids)
        name = (previous.get(sig) or {}).get("name")
        if not name:
            name = name_cluster(client, model, members) if client is not None else fallback_name(members)
        for v in ids:
            assign[v] = new_id
        clusters.append({"cluster_id": new_id, "name": name, "size": len(ids), "signature": sig,
                         "video_ids": ids, "top_traits": top_traits(members)})
    return {"k": k, "silhouette": round(sc, 4), "assign": assign, "clusters": clusters}
