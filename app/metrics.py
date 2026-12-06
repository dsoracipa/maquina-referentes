"""Métricas derivadas de un video (solo código, sin IA).

- like_rate      = likes / views
- comment_rate   = comentarios / views
- views_per_day  = views / días desde que se publicó (mínimo 1 día, para que un
                   video de hoy no dispare el número)
- x_canal        = views / suscriptores del canal. Un canal chico que se vuelve
                   viral (x_canal alto) dice que el FORMATO ganó, no la audiencia.
Si falta un dato la métrica es None (nunca 0 inventado).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

log = logging.getLogger(__name__)


def _ratio(a: Optional[int], b: Optional[int]) -> Optional[float]:
    if a is None or not b:  # b None o 0
        return None
    return a / b


def _parse_dt(v: Any) -> Optional[datetime]:
    if v is None:
        return None
    if isinstance(v, datetime):
        dt = v
    else:
        try:
            dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def age_days(published_at: Any, now: Optional[datetime] = None) -> Optional[float]:
    dt = _parse_dt(published_at)
    if dt is None:
        return None
    now = now or datetime.now(timezone.utc)
    return max((now - dt).total_seconds() / 86400, 0.0)


def compute_metrics(views, likes, comment_count, published_at, channel_subs,
                    now: Optional[datetime] = None) -> dict[str, Optional[float]]:
    days = age_days(published_at, now)
    views_per_day = None if views is None or days is None else views / max(days, 1.0)
    return {
        "like_rate": _ratio(likes, views),
        "comment_rate": _ratio(comment_count, views),
        "views_per_day": views_per_day,
        "x_canal": _ratio(views, channel_subs),
    }


def _int_or_none(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def parse_video_stats(item: dict) -> dict[str, Optional[int]]:
    st = item.get("statistics", {})
    return {
        "views": _int_or_none(st.get("viewCount")),
        "likes": _int_or_none(st.get("likeCount")),
        "comment_count": _int_or_none(st.get("commentCount")),
    }


def fetch_channel_subs(api, channel_ids: list[str]) -> dict[str, Optional[int]]:
    """{channel_id: suscriptores} (50 por llamada). Canal con subs ocultos -> None.
    Un fallo de la API devuelve lo que haya (las métricas quedan en None)."""
    out: dict[str, Optional[int]] = {}
    ids = sorted({c for c in channel_ids if c})
    for i in range(0, len(ids), 50):
        batch = ids[i : i + 50]
        try:
            resp = api.channels().list(part="statistics", id=",".join(batch), maxResults=50).execute()
        except Exception as e:  # noqa: BLE001
            log.warning("no pude leer suscriptores: %s", e)
            continue
        for it in resp.get("items", []):
            st = it.get("statistics", {})
            hidden = st.get("hiddenSubscriberCount")
            out[it["id"]] = None if hidden else _int_or_none(st.get("subscriberCount"))
    return out


def refresh_rows(rows: list[dict], api, now: Optional[datetime] = None) -> list[dict]:
    """Para filas guardadas {video_id, channel_id, published_at, views, likes}: relee
    vistas/likes/comentarios y suscriptores de YouTube y calcula las métricas.
    Devuelve [{video_id, views, likes, comment_count, channel_subs, like_rate, ...}].
    Un video que YouTube ya no devuelve se omite (la fila queda como estaba)."""
    by_id = {r["video_id"]: r for r in rows}
    stats: dict[str, dict] = {}
    ids = list(by_id)
    for i in range(0, len(ids), 50):
        try:
            resp = api.videos().list(part="snippet,statistics,contentDetails",
                                     id=",".join(ids[i : i + 50])).execute()
        except Exception as e:  # noqa: BLE001
            log.warning("no pude refrescar videos: %s", e)
            continue
        for it in resp.get("items", []):
            stats[it["id"]] = parse_video_stats(it)
    subs = fetch_channel_subs(api, [by_id[v].get("channel_id") for v in stats])
    out = []
    for vid, s in stats.items():
        r = by_id[vid]
        views = s["views"] if s["views"] is not None else r.get("views")
        likes = s["likes"] if s["likes"] is not None else r.get("likes")
        ch_subs = subs.get(r.get("channel_id"))
        out.append({
            "video_id": vid, "views": views, "likes": likes,
            "comment_count": s["comment_count"], "channel_subs": ch_subs,
            **compute_metrics(views, likes, s["comment_count"], r.get("published_at"), ch_subs, now),
        })
    return out


def refresh_stored(store, api, only: Optional[list[str]] = None, missing: bool = False) -> int:
    """Refresca las métricas de las filas guardadas. Devuelve cuántas actualizó.
    Un fallo aquí nunca debe tumbar una corrida: quien llama lo atrapa."""
    rows = store.metric_rows(only=only, missing=missing)
    if not rows:
        return 0
    return store.update_metrics(refresh_rows(rows, api))
