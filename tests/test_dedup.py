"""Dedup exacto + upsert, y near-dup por embeddings (idea-5)."""
import pytest

from app.dedup import ExactDedup, EmbedDedup, cosine
from app.models import Referente, VideoAnalysis, Script
from tests.fakes import FakeStore, FakeEmbedder, make_candidate


def _ref(video_id, title="t"):
    c = make_candidate(video_id, 600_000, 40_000, title=title)
    return Referente(candidate=c, analysis=VideoAnalysis(summary=title), script=Script())


def test_exact_dedup_detecta_guardado():
    store = FakeStore()
    d = ExactDedup(store)
    c = make_candidate("v1", 600_000, 40_000)
    assert d.is_duplicate(c) is False
    store.upsert_referente(_ref("v1"))
    assert d.is_duplicate(c) is True


def test_upsert_inserta_una_vez_y_luego_actualiza():
    store = FakeStore()
    assert store.upsert_referente(_ref("v1", "primero")) is True   # insert
    assert store.upsert_referente(_ref("v1", "segundo")) is False  # update
    assert len(store.rows) == 1
    assert store.rows[("youtube", "v1")]["summary"] == "segundo"


def test_cosine_identico_es_uno():
    assert cosine([1.0, 2.0], [1.0, 2.0]) == pytest.approx(1.0)


def test_cosine_distinto_longitud_es_cero():
    assert cosine([1.0], [1.0, 2.0]) == 0.0


def test_embed_dedup_marca_near_duplicado():
    store = FakeStore()
    emb = FakeEmbedder()
    store.upsert_referente(_ref("v1", "rutina de pierna en el gimnasio"))
    d = EmbedDedup(store, emb, threshold=0.99)
    # mismo texto exacto -> coseno 1.0 -> near-dup aunque el id sea otro
    c = make_candidate("v2", 600_000, 40_000, title="rutina de pierna en el gimnasio")
    assert d.is_duplicate(c) is True


def test_embed_dedup_texto_distinto_no_es_duplicado():
    store = FakeStore()
    emb = FakeEmbedder()
    store.upsert_referente(_ref("v1", "rutina de pierna"))
    d = EmbedDedup(store, emb, threshold=0.999)
    c = make_candidate("v2", 600_000, 40_000, title="zzzzzzz qwerty")
    assert d.is_duplicate(c) is False
