"""Fuente: YouTube Data API v3.

Estrategia para traer contenido NUEVO cada corrida:
  1. Rota la lista de queries (guarda el Ã­ndice en DB: state `yt_query_index`).
  2. Pagina por query (guarda el pageToken por query en DB).
  3. Re-escanea "canales ganadores" (los que ya dieron un referente):
     lee su playlist de uploads para pescar subidas recientes.
  4. Confirma que es Short: duraciÃ³n <= SHORT_MAX_SECONDS (videos.list).

El cliente de API es inyectable para poder testear con mocks.
"""
from __future__ import annotations

import logging
from typing import Optional

import isodate

from .interfaces import QueryPlanner, Store
from .metrics import fetch_channel_subs
from .queries import ES_QUERIES
from .models import Candidate, RunStats

log = logging.getLogger(__name__)

STATE_QUERY_INDEX = "yt_query_index"
STATE_LATAM_INDEX = "yt_latam_index"
# Pasada extra con sesgo Latam: regiÃ³n de la bÃºsqueda + idioma de relevancia.
LATAM_REGIONS = ("CO", "MX", "AR", "CL", "PE")


def _parse_duration(iso: Optional[str]) -> Optional[int]:
    if not iso:
        return None
    try:
        return int(isodate.parse_duration(iso).total_seconds())
    except Exception:
        return None


def _int_or_none(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


class YouTubeSource:
    def __init__(
        self,
        api,                       # cliente googleapiclient.discovery o un mock con .search()/.videos()/.channels()/.playlistItems()
        store: Store,
        planner: QueryPlanner,
        *,
        max_results_per_run: int = 12,
        pages_per_run: int = 2,
        short_max_seconds: int = 180,
        latam_pages_per_run: int = 0,   # Config lo enciende (1)
    ) -> None:
        self.api = api
        self.store = store
        self.planner = planner
        self.max_results_per_run = max_results_per_run
        self.pages_per_run = pages_per_run
        self.short_max_seconds = short_max_seconds
        self.latam_pages_per_run = latam_pages_per_run

    # ---- helpers de estado ----
    def _query_index(self, n_queries: int) -> int:
        raw = self.store.get_state(STATE_QUERY_INDEX)
        try:
            return int(raw) % n_queries if raw is not None else 0
        except ValueError:
            return 0

    def _advance_query_index(self, used: int, n_queries: int) -> None:
        self.store.set_state(STATE_QUERY_INDEX, str((self._query_index(n_queries) + used) % n_queries))

    def _page_state_key(self, query: str) -> str:
        return f"yt_page::{query}"

    # ---- API wrappers (fÃ¡ciles de mockear) ----
    def _search(self, query: str, page_token: Optional[str], region: Optional[str] = None) -> dict:
        extra = {"regionCode": region, "relevanceLanguage": "es"} if region else {}
        req = self.api.search().list(
            q=query,
            part="id",
            type="video",
            videoDuration="short",
            maxResults=25,
            order="viewCount",
            pageToken=page_token,
            **extra,
        )
        return req.execute()

    def _videos(self, ids: list[str]) -> dict:
        req = self.api.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids))
        return req.execute()

    def _uploads_playlist(self, channel_id: str) -> Optional[str]:
        resp = self.api.channels().list(part="contentDetails", id=channel_id).execute()
        items = resp.get("items", [])
        if not items:
            return None
        return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    def _playlist_video_ids(self, playlist_id: str, limit: int = 15) -> list[str]:
        resp = self.api.playlistItems().list(
            part="contentDetails", playlistId=playlist_id, maxResults=limit
        ).execute()
        return [it["contentDetails"]["videoId"] for it in resp.get("items", [])]

    # ---- hidratar ids a Candidate ----
    def _hydrate(self, video_ids: list[str]) -> list[Candidate]:
        items: list[dict] = []
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            if batch:
                items.extend(self._videos(batch).get("items", []))
        subs = fetch_channel_subs(self.api, [it.get("snippet", {}).get("channelId", "") for it in items])
        out: list[Candidate] = []
        for it in items:
            sn = it.get("snippet", {})
            st = it.get("statistics", {})
            cd = it.get("contentDetails", {})
            out.append(Candidate(
                platform="youtube",
                video_id=it["id"],
                url=f"https://www.youtube.com/watch?v={it['id']}",
                title=sn.get("title", ""),
                channel_id=sn.get("channelId", ""),
                channel_title=sn.get("channelTitle", ""),
                published_at=sn.get("publishedAt"),
                duration_seconds=_parse_duration(cd.get("duration")),
                views=_int_or_none(st.get("viewCount")),
                likes=_int_or_none(st.get("likeCount")),
                comment_count=_int_or_none(st.get("commentCount")),
                channel_subs=subs.get(sn.get("channelId", "")),
            ))
        return out

    def _latam_pass(self, queries: list[str], seen: set[str], run_stats: RunStats) -> list[str]:
        """Una o mÃ¡s bÃºsquedas extra en espaÃ±ol por regiÃ³n Latam (rota regiÃ³n y query)."""
        new_ids: list[str] = []
        if self.latam_pages_per_run <= 0:
            return new_ids
        pool = [q for q in queries if q in ES_QUERIES] or queries
        try:
            idx = int(self.store.get_state(STATE_LATAM_INDEX) or 0)
        except ValueError:
            idx = 0
        for _ in range(self.latam_pages_per_run):
            query = pool[idx % len(pool)]
            region = LATAM_REGIONS[idx % len(LATAM_REGIONS)]
            key = f"yt_page::{region}::{query}"
            try:
                resp = self._search(query, self.store.get_state(key), region)
            except Exception as e:  # noqa: BLE001
                log.warning("pasada Latam fallÃ³ (%s, %r): %s", region, query, e)
                run_stats.errors += 1
                idx += 1
                continue
            for it in resp.get("items", []):
                vid = it.get("id", {}).get("videoId")
                if vid and vid not in seen:
                    seen.add(vid)
                    new_ids.append(vid)
            self.store.set_state(key, resp.get("nextPageToken") or "")
            idx += 1
        self.store.set_state(STATE_LATAM_INDEX, str(idx))
        return new_ids

    # ---- entrada principal ----
    def fetch(self, run_stats: RunStats) -> list[Candidate]:
        queries = self.planner.queries()
        if not queries:
            return []
        n = len(queries)
        start = self._query_index(n)

        collected_ids: list[str] = []
        seen: set[str] = set()

        # 1) Canales ganadores: subidas recientes
        try:
            for ch in self.store.winning_channels():
                pl = self._uploads_playlist(ch)
                if not pl:
                    continue
                for vid in self._playlist_video_ids(pl):
                    if vid not in seen:
                        seen.add(vid)
                        collected_ids.append(vid)
                if len(collected_ids) >= self.max_results_per_run * 3:
                    break
        except Exception as e:  # una caÃ­da aquÃ­ no debe matar la corrida
            log.warning("re-escaneo de canales ganadores fallÃ³: %s", e)
            run_stats.errors += 1

        # 2) RotaciÃ³n de queries con paginaciÃ³n
        used = 0
        idx = start
        while used < self.pages_per_run and len(collected_ids) < self.max_results_per_run * 4:
            query = queries[idx % n]
            page_key = self._page_state_key(query)
            page_token = self.store.get_state(page_key)
            try:
                resp = self._search(query, page_token)
            except Exception as e:
                log.warning("search fallÃ³ para %r: %s", query, e)
                run_stats.errors += 1
                idx += 1
                used += 1
                continue
            for it in resp.get("items", []):
                vid = it.get("id", {}).get("videoId")
                if vid and vid not in seen:
                    seen.add(vid)
                    collected_ids.append(vid)
            next_token = resp.get("nextPageToken")
            self.store.set_state(page_key, next_token or "")  # "" => prÃ³xima vez vuelve al inicio
            idx += 1
            used += 1

        self._advance_query_index(used, n)

        # 2b) Pasada extra con sesgo Latam (regionCode + relevanceLanguage=es). Solo AÃ‘ADE
        # candidatos: el filtro viral y el dedup se aplican igual despuÃ©s, y `seen` evita repetidos.
        collected_ids.extend(self._latam_pass(queries, seen, run_stats))

        # 3) Hidratar y confirmar Short
        candidates = self._hydrate(collected_ids)
        shorts = [c for c in candidates if c.is_short(self.short_max_seconds)]
        run_stats.candidates += len(shorts)
        return shorts
