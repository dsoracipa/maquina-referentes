"""Pestaña Corridas del dashboard con una corrida sin finished_at (NaT en pandas). Sin servidor: AppTest."""
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app import ui

DASH = str(Path(__file__).resolve().parent.parent / "dashboard.py")
T0 = datetime(2026, 12, 6, 6, 19, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 6, 6, 25, tzinfo=timezone.utc)


class _Cur:
    def __init__(self, runs):
        self.runs, self.rows, self.description = runs, [], []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        def tabla(cols, filas):
            self.description = [(c,) for c in cols]
            self.rows = filas
        if "FROM runs" in sql:
            cols = ["run_id", "started_at", "finished_at", "candidates", "passed_viral", "passed_niche",
                    "new_saved", "duplicates_skipped", "errors", "notes"]
            tabla(cols, [tuple(r.get(c) for c in cols) for r in self.runs])
        elif "count(*) AS n" in sql:
            tabla(["n"], [(0,)])
        else:  # referentes, clusters: vacíos
            tabla(["video_id"], [])

    def fetchall(self):
        return self.rows


def _app(monkeypatch, runs):
    import streamlit as st
    import app.store as store

    class FakeStore:
        def __init__(self, url):
            self._conn = type("C", (), {"cursor": lambda s: _Cur(runs)})()

        def ensure_schema(self):
            pass

    monkeypatch.setattr(store, "PostgresStore", FakeStore)
    for k in ("GEMINI_API_KEY", "YOUTUBE_API_KEY", "SUPABASE_DB_URL"):
        monkeypatch.setenv(k, "x")
    st.cache_data.clear()
    st.cache_resource.clear()
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(DASH, default_timeout=60).run()


def _fila(i, fin, **kw):
    return {"run_id": i, "started_at": T0, "finished_at": fin, "candidates": 5, "passed_viral": 3,
            "passed_niche": 2, "new_saved": 2, "duplicates_skipped": 1, "errors": 0, "notes": None, **kw}


def test_corridas_con_una_corrida_sin_finished_at(monkeypatch):
    at = _app(monkeypatch, [_fila(2, None, candidates=None, new_saved=None), _fila(1, T1)])
    assert not at.exception, at.exception
    df = [d.value for d in at.dataframe if "Fin" in d.value.columns][0]
    fin = dict(zip(df["Corrida"], df["Fin"]))
    assert fin[2] == "en curso" and fin[1] == "06 dic 2026 01:25"


def test_corridas_todas_sin_finished_at_ni_contadores(monkeypatch):
    runs = [_fila(i, None, candidates=None, passed_viral=None, passed_niche=None, new_saved=None,
                  duplicates_skipped=None, errors=None) for i in (1, 2)]
    at = _app(monkeypatch, runs)
    assert not at.exception, at.exception


@pytest.mark.parametrize("v", [None, float("nan"), "", "   ", "nat", "NaT", "basura"])
def test_fmt_datetime_sin_dato(v):
    assert ui.fmt_datetime(v) == ui.VACIO
    assert ui.fmt_datetime(v, vacio="en curso") == "en curso"
    assert ui.fmt_date(v) == ui.VACIO


def test_fmt_datetime_nat_de_pandas():
    pd = pytest.importorskip("pandas")
    assert ui.fmt_datetime(pd.NaT) == ui.VACIO
    assert ui.fmt_date(pd.NaT) == ui.VACIO
    # mismo camino que el dashboard: columna datetime con un hueco -> Series.map
    s = pd.Series([T0, None])
    assert list(s.map(ui.fmt_datetime)) == ["06 dic 2026 01:19", ui.VACIO]


def test_fmt_datetime_timestamp_con_y_sin_zona():
    pd = pytest.importorskip("pandas")
    assert ui.fmt_datetime(pd.Timestamp("2026-12-06T06:19:00Z")) == "06 dic 2026 01:19"
    assert ui.fmt_datetime(pd.Timestamp("2026-12-06T06:19:00")) == "06 dic 2026 01:19"      # sin zona = UTC
    assert ui.fmt_datetime(pd.Timestamp("2026-12-06T01:19:00-05:00")) == "06 dic 2026 01:19"
    assert re.fullmatch(r"\d\d \w{3} \d{4} \d\d:\d\d", ui.fmt_datetime("2026-12-06 06:19:00+00:00"))
