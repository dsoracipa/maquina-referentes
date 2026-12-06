"""Métricas extra: fórmulas, bordes (datos que faltan), refresco de filas guardadas,
pasada Latam sin romper el filtro viral ni el dedup."""
from datetime import datetime, timezone

import pytest

from app.metrics import compute_metrics, age_days, fetch_channel_subs, refresh_rows, refresh_stored
from app.models import RunStats, Referente, VideoAnalysis, Script
from app.pipeline import Pipeline
from app.queries import FixedQueryPlanner
from app.viral_filter import ThresholdViralFilter
from app.dedup import ExactDedup
from app.youtube_source import YouTubeSource, STATE_LATAM_INDEX, LATAM_REGIONS
from tests.fakes import (FakeStore, FakeSource, FakeAnalyzer, FakeNicheJudge, FakeScriptWriter,
                         make_candidate)
from tests.test_youtube_source import MockYouTubeAPI, _vitem

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)


def test_formulas_basicas():
    m = compute_metrics(1_000_000, 50_000, 2_000, "2026-12-05T00:00:00Z", 20_000, now=NOW)
    assert m["like_rate"] == pytest.approx(0.05)
    assert m["comment_rate"] == pytest.approx(0.002)
    assert m["views_per_day"] == pytest.approx(200_000)       # 5 días
    assert m["x_canal"] == pytest.approx(50.0)                # 1M vistas / 20K subs


def test_video_de_hoy_no_divide_por_cero_dias():
    m = compute_metrics(600_000, 40_000, 1, "2026-12-10T00:00:00Z", 10, now=NOW)
    assert m["views_per_day"] == pytest.approx(600_000)       # mínimo 1 día


def test_datos_que_faltan_dan_none_no_cero():
    m = compute_metrics(None, None, None, None, None, now=NOW)
    assert m == {"like_rate": None, "comment_rate": None, "views_per_day": None, "x_canal": None}
    m = compute_metrics(100, 10, None, "2026-12-01T00:00:00Z", 0, now=NOW)   # subs ocultos/0
    assert m["x_canal"] is None and m["comment_rate"] is None and m["like_rate"] == 0.1
    assert compute_metrics(0, 0, 0, "2026-12-01T00:00:00Z", 5, now=NOW)["like_rate"] is None  # views=0


def test_fecha_invalida_o_naive():
    assert age_days("no es fecha") is None
    assert age_days(datetime(2026, 12, 9), NOW) == pytest.approx(1.0)  # sin zona = UTC


def test_subs_ocultos_y_canal_inexistente():
    api = MockYouTubeAPI(channel_stats={"A": {"subscriberCount": "1500"},
                                        "B": {"hiddenSubscriberCount": True, "subscriberCount": "0"}})
    assert fetch_channel_subs(api, ["A", "B", "C", "", "A"]) == {"A": 1500, "B": None}


def test_fallo_de_api_en_subs_no_rompe():
    class Boom:
        def channels(self):
            raise RuntimeError("cuota")
    assert fetch_channel_subs(Boom(), ["A"]) == {}


def test_refresh_rows_actualiza_y_omite_los_que_youtube_ya_no_devuelve():
    item = _vitem("a", views="2000000", likes="100000", channel="UC1")
    item["statistics"]["commentCount"] = "4000"
    api = MockYouTubeAPI(videos={"a": item}, channel_stats={"UC1": {"subscriberCount": "100000"}})
    rows = [
        {"video_id": "a", "channel_id": "UC1", "published_at": datetime(2026, 12, 5, tzinfo=timezone.utc),
         "views": 1, "likes": 1},
        {"video_id": "borrado", "channel_id": "UC1", "published_at": None, "views": 9, "likes": 9},
    ]
    out = refresh_rows(rows, api, now=NOW)
    assert [o["video_id"] for o in out] == ["a"]
    o = out[0]
    assert (o["views"], o["likes"], o["comment_count"], o["channel_subs"]) == (2_000_000, 100_000, 4000, 100_000)
    assert o["x_canal"] == pytest.approx(20.0) and o["like_rate"] == pytest.approx(0.05)


def test_refresh_stored_actualiza_el_store():
    store = FakeStore()
    store.upsert_referente(Referente(candidate=make_candidate("a", 600_000, 40_000, channel="UC1"),
                                     analysis=VideoAnalysis(), script=Script()))
    api = MockYouTubeAPI(videos={"a": _vitem("a", views="900000", likes="50000", channel="UC1")},
                         channel_stats={"UC1": {"subscriberCount": "9000"}})
    assert refresh_stored(store, api) == 1
    assert store.rows[("youtube", "a")]["views"] == 900_000
    assert store.rows[("youtube", "a")]["x_canal"] == pytest.approx(100.0)
    assert refresh_stored(FakeStore(), api) == 0   # nada guardado


def test_candidato_guarda_metricas_en_db_row():
    c = make_candidate("a", 1000, 100)
    c.comment_count, c.channel_subs = 10, 500
    row = Referente(candidate=c, analysis=VideoAnalysis(), script=Script(), run_id=7).db_row()
    assert row["like_rate"] == pytest.approx(0.1) and row["x_canal"] == pytest.approx(2.0)
    assert row["comment_count"] == 10 and row["channel_subs"] == 500 and row["run_id"] == 7


def test_hydrate_trae_comentarios_y_subs():
    item = _vitem("a", channel="UC1")
    item["statistics"]["commentCount"] = "321"
    api = MockYouTubeAPI(search_pages={"q": [(["a"], None)]}, videos={"a": item},
                         channel_stats={"UC1": {"subscriberCount": "1000"}})
    src = YouTubeSource(api, FakeStore(), FixedQueryPlanner(["q"]), pages_per_run=1, latam_pages_per_run=0)
    (c,) = src.fetch(RunStats())
    assert (c.comment_count, c.channel_subs) == (321, 1000)


# ---- pasada Latam ----
def _latam_src(api, store, pages=1):
    return YouTubeSource(api, store, FixedQueryPlanner(["rutina gimnasio"]),
                         pages_per_run=1, latam_pages_per_run=pages)


def test_latam_manda_region_e_idioma_solo_en_la_pasada_extra():
    api = MockYouTubeAPI(search_pages={"rutina gimnasio": [(["a"], None)]},
                         videos={"a": _vitem("a")})
    store = FakeStore()
    _latam_src(api, store).fetch(RunStats())
    normal, latam = api.search_kwargs
    assert "regionCode" not in normal
    assert latam["regionCode"] == LATAM_REGIONS[0] and latam["relevanceLanguage"] == "es"
    assert store.get_state(STATE_LATAM_INDEX) == "1"       # la próxima corrida rota de región


def test_latam_no_duplica_ids_ni_apaga_el_filtro_de_shorts():
    # el mismo video sale en la búsqueda normal y en la Latam: una sola vez
    api = MockYouTubeAPI(search_pages={"rutina gimnasio": [(["a", "largo"], None)]},
                         videos={"a": _vitem("a"), "largo": _vitem("largo", dur="PT10M")})
    cands = _latam_src(api, FakeStore()).fetch(RunStats())
    assert [c.video_id for c in cands] == ["a"]


def test_latam_apagada_con_cero_paginas_y_falla_no_mata_la_corrida():
    api = MockYouTubeAPI(search_pages={"rutina gimnasio": [(["a"], None)]}, videos={"a": _vitem("a")})
    _latam_src(api, FakeStore(), pages=0).fetch(RunStats())
    assert len(api.search_kwargs) == 1

    class Falla(MockYouTubeAPI):
        def _search_list(self, q, pageToken=None, regionCode=None, **kw):
            if regionCode:
                raise RuntimeError("boom")
            return super()._search_list(q, pageToken, **kw)

    api = Falla(search_pages={"rutina gimnasio": [(["a"], None)]}, videos={"a": _vitem("a")})
    stats = RunStats()
    assert [c.video_id for c in _latam_src(api, FakeStore()).fetch(stats)] == ["a"]
    assert stats.errors == 1


def test_latam_no_deja_pasar_no_virales_ni_duplicados_en_el_pipeline():
    store = FakeStore()
    src = FakeSource([make_candidate("v1", 600_000, 40_000),
                      make_candidate("poco", 499_999, 40_000),
                      make_candidate("v1", 600_000, 40_000)])
    pipe = Pipeline(source=src, viral_filter=ThresholdViralFilter(500_000, 30_000), dedup=ExactDedup(store),
                    video_analyzer=FakeAnalyzer(), niche_judge=FakeNicheJudge(), script_writer=FakeScriptWriter(),
                    store=store, metrics_refresher=lambda: 0)
    stats = pipe.run()
    assert set(k[1] for k in store.rows) == {"v1"}
    assert stats.duplicates_skipped == 1


def test_refresco_falla_y_la_corrida_sigue():
    store = FakeStore()
    def boom():
        raise RuntimeError("youtube caído")
    pipe = Pipeline(source=FakeSource([make_candidate("v1", 600_000, 40_000)]),
                    viral_filter=ThresholdViralFilter(500_000, 30_000), dedup=ExactDedup(store),
                    video_analyzer=FakeAnalyzer(), niche_judge=FakeNicheJudge(), script_writer=FakeScriptWriter(),
                    store=store, metrics_refresher=boom)
    assert pipe.run().new_saved == 1
    assert store.rows[("youtube", "v1")]["run_id"] == 1     # la corrida de origen queda guardada
