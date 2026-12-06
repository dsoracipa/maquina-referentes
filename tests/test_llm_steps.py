"""Pasos LLM: un fallo o respuesta vacía NO produce un referente sin guion."""
import json

import pytest

from app.gemini_client import _is_rate_limit
from app.llm_steps import GeminiNicheJudge, GeminiScriptWriter, GeminiVideoAnalyzer
from app.models import VideoAnalysis
from app.pipeline import Pipeline
from app.viral_filter import ThresholdViralFilter
from app.dedup import ExactDedup
from tests.fakes import FakeStore, FakeSource, make_candidate


class StubClient:
    def __init__(self, text="", video="", exc=None):
        self.text, self.video, self.exc = text, video, exc

    def generate_text(self, model, prompt, json_mode=False):
        if self.exc:
            raise self.exc
        return self.text

    def generate_from_youtube(self, model, url, prompt, json_mode=False):
        if self.exc:
            raise self.exc
        return self.video


c = make_candidate("v", 600_000, 40_000)


def test_guion_incompleto_lanza():
    w = GeminiScriptWriter(StubClient(text=json.dumps({"hook": "x"})), "m", with_video=False)
    with pytest.raises(ValueError):
        w.write(c, VideoAnalysis(summary="s"))


def test_guion_completo_ok():
    body = {"hook": "h", "desarrollo": [{"beat": "1", "texto": "t"}], "cta": "ven"}
    s = GeminiScriptWriter(StubClient(text=json.dumps(body)), "m", with_video=False).write(c, VideoAnalysis(summary="s"))
    assert s.hook == "h" and s.cta == "ven"


def test_analisis_vacio_lanza():
    with pytest.raises(ValueError):
        GeminiVideoAnalyzer(StubClient(video="{}"), "m").analyze(c)


def test_juez_nicho_error_se_propaga():
    with pytest.raises(RuntimeError):
        GeminiNicheJudge(StubClient(exc=RuntimeError("404")), "m").is_adaptable(c, None)


def test_modelo_caido_no_guarda_nada():
    store = FakeStore()
    client = StubClient(exc=RuntimeError("404 NOT_FOUND"))
    pipe = Pipeline(
        source=FakeSource([c]),
        viral_filter=ThresholdViralFilter(),
        dedup=ExactDedup(store),
        video_analyzer=GeminiVideoAnalyzer(client, "m"),
        niche_judge=GeminiNicheJudge(client, "m"),
        script_writer=GeminiScriptWriter(client, "m"),
        store=store,
    )
    stats = pipe.run()
    assert stats.new_saved == 0 and stats.errors == 1
    assert store.rows == {}


def test_rate_limit_no_confunde_la_url():
    e = RuntimeError("404 NOT_FOUND https://generativelanguage.googleapis.com/v1/models/x")
    assert _is_rate_limit(e) is False
    assert _is_rate_limit(RuntimeError("429 RESOURCE_EXHAUSTED")) is True


def test_cuota_diaria_corta_la_corrida():
    from app.gemini_client import GeminiQuotaExhausted, _retry_delay_seconds

    assert _retry_delay_seconds(RuntimeError("{'retryDelay': '6727s'}")) == 6727

    class QuotaAnalyzer:
        calls = 0

        def analyze(self, cand):
            QuotaAnalyzer.calls += 1
            raise GeminiQuotaExhausted("cuota diaria agotada")

    store = FakeStore()
    cands = [make_candidate(f"v{i}", 600_000, 40_000) for i in range(5)]
    pipe = Pipeline(
        source=FakeSource(cands), viral_filter=ThresholdViralFilter(),
        dedup=ExactDedup(store), video_analyzer=QuotaAnalyzer(),
        niche_judge=GeminiNicheJudge(StubClient(), "m"),
        script_writer=GeminiScriptWriter(StubClient(), "m"), store=store,
    )
    stats = pipe.run()
    assert QuotaAnalyzer.calls == 1          # paró en el primero
    assert stats.errors == 1 and stats.new_saved == 0
    assert "cuota" in stats.notes
