"""Filtro de viralidad: casos borde (exacto 500k/30k, None)."""
import pytest

from app.viral_filter import ThresholdViralFilter
from tests.fakes import make_candidate

f = ThresholdViralFilter(500_000, 30_000)


def test_exactamente_en_el_umbral_pasa():
    assert f.passes(make_candidate("a", 500_000, 30_000)) is True


def test_uno_abajo_en_vistas_rechaza():
    assert f.passes(make_candidate("a", 499_999, 30_000)) is False


def test_uno_abajo_en_likes_rechaza():
    assert f.passes(make_candidate("a", 500_000, 29_999)) is False


def test_ambos_altos_pasa():
    assert f.passes(make_candidate("a", 2_000_000, 120_000)) is True


def test_vistas_none_rechaza():
    assert f.passes(make_candidate("a", None, 30_000)) is False


def test_likes_none_rechaza():
    assert f.passes(make_candidate("a", 500_000, None)) is False


def test_ambos_none_rechaza():
    assert f.passes(make_candidate("a", None, None)) is False


def test_cero_rechaza():
    assert f.passes(make_candidate("a", 0, 0)) is False


def test_umbral_configurable():
    f2 = ThresholdViralFilter(100, 10)
    assert f2.passes(make_candidate("a", 100, 10)) is True
    assert f2.passes(make_candidate("a", 99, 10)) is False
