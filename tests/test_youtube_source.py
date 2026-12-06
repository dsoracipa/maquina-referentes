"""YouTubeSource con un mock del cliente de la API: rotación, paginación,
confirmación de Short y re-escaneo de canales ganadores."""
from app.youtube_source import YouTubeSource, STATE_QUERY_INDEX
from app.queries import FixedQueryPlanner
from app.models import RunStats
from tests.fakes import FakeStore


class _Req:
    def __init__(self, result):
        self._result = result

    def execute(self):
        return self._result


class MockYouTubeAPI:
    """Imita googleapiclient: .search().list(...).execute() etc."""

    def __init__(self, search_pages=None, videos=None, channels=None, playlist=None, channel_stats=None):
        # search_pages: dict query -> list de páginas; cada página = (ids, next_token)
        self.search_pages = search_pages or {}
        self._search_calls = {}
        self.videos_db = videos or {}        # id -> item videos.list
        self.channels_db = channels or {}    # channel_id -> uploads playlist id
        self.playlist_db = playlist or {}    # playlist id -> [video_id]
        self.channel_stats = channel_stats or {}   # channel_id -> statistics
        self.search_kwargs = []              # kwargs de cada search().list

    def search(self):
        return self

    def videos(self):
        return self

    def channels(self):
        return self

    def playlistItems(self):
        return self

    # search().list
    def list(self, **kw):
        if "q" in kw:
            self.search_kwargs.append(kw)
            return self._search_list(**kw)
        if kw.get("part") == "statistics":
            return self._channel_stats(**kw)
        if "id" in kw and "part" in kw and "statistics" in kw.get("part", ""):
            return self._videos_list(**kw)
        if "id" in kw and "contentDetails" == kw.get("part"):
            return self._channels_list(**kw)
        if "playlistId" in kw:
            return self._playlist_list(**kw)
        raise AssertionError(f"llamada inesperada: {kw}")

    def _search_list(self, q, pageToken=None, **_):
        pages = self.search_pages.get(q, [([], None)])
        idx = 0
        if pageToken is not None:
            # pageToken codifica el índice de página como "p<idx>"
            idx = int(pageToken[1:])
        ids, nxt = pages[idx] if idx < len(pages) else ([], None)
        next_token = f"p{idx+1}" if nxt else None
        items = [{"id": {"videoId": v}} for v in ids]
        return _Req({"items": items, "nextPageToken": next_token})

    def _videos_list(self, id, **_):
        wanted = id.split(",")
        items = [self.videos_db[v] for v in wanted if v in self.videos_db]
        return _Req({"items": items})

    def _channel_stats(self, id, **_):
        items = [{"id": c, "statistics": self.channel_stats[c]} for c in id.split(",") if c in self.channel_stats]
        return _Req({"items": items})

    def _channels_list(self, id, **_):
        pl = self.channels_db.get(id)
        if not pl:
            return _Req({"items": []})
        return _Req({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": pl}}}]})

    def _playlist_list(self, playlistId, **_):
        vids = self.playlist_db.get(playlistId, [])
        return _Req({"items": [{"contentDetails": {"videoId": v}} for v in vids]})


def _vitem(vid, dur="PT30S", views="600000", likes="40000", channel="UC1"):
    return {
        "id": vid,
        "snippet": {"title": f"t {vid}", "channelId": channel,
                    "channelTitle": "c", "publishedAt": "2026-01-01T00:00:00Z"},
        "statistics": {"viewCount": views, "likeCount": likes},
        "contentDetails": {"duration": dur},
    }


def test_trae_shorts_y_confirma_duracion():
    api = MockYouTubeAPI(
        search_pages={"rutina gimnasio": [(["a", "b"], None)]},
        videos={"a": _vitem("a", dur="PT30S"), "b": _vitem("b", dur="PT5M1S")},
    )
    store = FakeStore()
    src = YouTubeSource(api, store, FixedQueryPlanner(["rutina gimnasio"]),
                        pages_per_run=1, short_max_seconds=180)
    cands = src.fetch(RunStats())
    ids = {c.video_id for c in cands}
    assert "a" in ids          # 30s -> Short
    assert "b" not in ids      # 5m1s -> no Short


def test_paginacion_avanza_entre_corridas():
    api = MockYouTubeAPI(
        search_pages={"q1": [(["a"], "more"), (["b"], None)]},
        videos={"a": _vitem("a"), "b": _vitem("b")},
    )
    store = FakeStore()
    planner = FixedQueryPlanner(["q1"])
    src = YouTubeSource(api, store, planner, pages_per_run=1, short_max_seconds=180)

    r1 = {c.video_id for c in src.fetch(RunStats())}
    assert r1 == {"a"}
    # el pageToken quedó guardado -> siguiente corrida trae la página 2
    r2 = {c.video_id for c in src.fetch(RunStats())}
    assert r2 == {"b"}


def test_rotacion_de_queries():
    api = MockYouTubeAPI(
        search_pages={"q1": [(["a"], None)], "q2": [(["b"], None)]},
        videos={"a": _vitem("a"), "b": _vitem("b")},
    )
    store = FakeStore()
    planner = FixedQueryPlanner(["q1", "q2"])
    src = YouTubeSource(api, store, planner, pages_per_run=1, short_max_seconds=180)

    r1 = {c.video_id for c in src.fetch(RunStats())}
    assert r1 == {"a"}                     # empieza en q1
    assert store.get_state(STATE_QUERY_INDEX) == "1"
    r2 = {c.video_id for c in src.fetch(RunStats())}
    assert r2 == {"b"}                     # rotó a q2


def test_reescanea_canales_ganadores():
    api = MockYouTubeAPI(
        search_pages={"q1": [([], None)]},
        videos={"win1": _vitem("win1", channel="UCwin")},
        channels={"UCwin": "UU_win"},
        playlist={"UU_win": ["win1"]},
    )
    store = FakeStore()
    # Simula que UCwin ya produjo un referente
    from tests.fakes import make_candidate
    from app.models import Referente, VideoAnalysis, Script
    store.upsert_referente(Referente(
        candidate=make_candidate("old", 600_000, 40_000, channel="UCwin"),
        analysis=VideoAnalysis(), script=Script()))

    src = YouTubeSource(api, store, FixedQueryPlanner(["q1"]),
                        pages_per_run=1, short_max_seconds=180)
    cands = {c.video_id for c in src.fetch(RunStats())}
    assert "win1" in cands   # pescó una subida reciente del canal ganador
