"""Pipeline completo con dobles: filtra, dedup, nicho, guarda, cuenta runs."""
from app.pipeline import Pipeline
from app.viral_filter import ThresholdViralFilter
from app.dedup import ExactDedup
from tests.fakes import (
    FakeStore, FakeSource, FakeAnalyzer, FakeNicheJudge, FakeScriptWriter,
    FakeScriptJudge, make_candidate,
)


def build(candidates, store=None, niche_ok=True, script_judge=None, max_results=12):
    store = store or FakeStore()
    return Pipeline(
        source=FakeSource(candidates),
        viral_filter=ThresholdViralFilter(500_000, 30_000),
        dedup=ExactDedup(store),
        video_analyzer=FakeAnalyzer(),
        niche_judge=FakeNicheJudge(niche_ok),
        script_writer=FakeScriptWriter(),
        store=store,
        script_judge=script_judge,
        max_results=max_results,
    ), store


def test_solo_guarda_los_virales():
    cands = [
        make_candidate("ok", 600_000, 40_000),
        make_candidate("pocas_vistas", 100, 40_000),
        make_candidate("sin_likes", 600_000, None),
    ]
    pipe, store = build(cands)
    stats = pipe.run()
    assert stats.candidates == 3
    assert stats.passed_viral == 1
    assert stats.new_saved == 1
    assert ("youtube", "ok") in store.rows


def test_no_duplica_entre_corridas():
    store = FakeStore()
    cand = make_candidate("ok", 600_000, 40_000)
    pipe, _ = build([cand], store=store)
    r1 = pipe.run()
    assert r1.new_saved == 1
    # Segunda corrida con el mismo candidato: dedup lo salta
    pipe2, _ = build([cand], store=store)
    r2 = pipe2.run()
    assert r2.new_saved == 0
    assert r2.duplicates_skipped == 1
    assert len(store.rows) == 1


def test_rechaza_fuera_de_nicho():
    cand = make_candidate("ok", 600_000, 40_000)
    pipe, store = build([cand], niche_ok=False)
    stats = pipe.run()
    assert stats.passed_viral == 1
    assert stats.passed_niche == 0
    assert stats.new_saved == 0
    assert len(store.rows) == 0


def test_cada_guardado_tiene_guion():
    cands = [make_candidate(f"v{i}", 600_000, 40_000, channel=f"UC{i}") for i in range(3)]
    pipe, store = build(cands)
    pipe.run()
    assert len(store.rows) == 3
    for row in store.rows.values():
        assert row["script"]["hook"]  # guion presente
        assert row["script"]["cta"]


def test_respeta_el_cap():
    cands = [make_candidate(f"v{i}", 600_000, 40_000, channel=f"UC{i}") for i in range(10)]
    pipe, store = build(cands, max_results=4)
    stats = pipe.run()
    assert stats.new_saved == 4
    assert len(store.rows) == 4


def test_falla_un_video_no_mata_la_corrida():
    class ExplodingAnalyzer:
        def analyze(self, c):
            if c.video_id == "boom":
                raise RuntimeError("fallo del modelo")
            return FakeAnalyzer().analyze(c)

    store = FakeStore()
    cands = [
        make_candidate("ok1", 600_000, 40_000, channel="UCa"),
        make_candidate("boom", 600_000, 40_000, channel="UCb"),
        make_candidate("ok2", 600_000, 40_000, channel="UCc"),
    ]
    pipe = Pipeline(
        source=FakeSource(cands),
        viral_filter=ThresholdViralFilter(500_000, 30_000),
        dedup=ExactDedup(store),
        video_analyzer=ExplodingAnalyzer(),
        niche_judge=FakeNicheJudge(True),
        script_writer=FakeScriptWriter(),
        store=store,
    )
    stats = pipe.run()
    assert stats.new_saved == 2
    assert stats.errors == 1


def test_runs_quedan_registradas():
    cand = make_candidate("ok", 600_000, 40_000)
    pipe, store = build([cand])
    stats = pipe.run()
    assert len(store.runs) == 1
    assert stats.run_id == 1
    assert stats.finished_at is not None


def test_script_judge_reescribe_si_bajo():
    # el juez da 3 la primera vez y 9 la segunda -> usa el reescrito
    cand = make_candidate("ok", 600_000, 40_000)
    judge = FakeScriptJudge(first_low=True)
    pipe, store = build([cand], script_judge=judge)
    stats = pipe.run()
    assert stats.new_saved == 1  # se guardó igual, con el mejor guion
