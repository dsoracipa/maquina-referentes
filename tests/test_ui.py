"""Ayudas del dashboard (app/ui.py): formato, HTML escapado, filtros, orden, KPIs, guion como texto."""
from datetime import datetime, timezone

import pytest

from app import ui
from app.store import SCHEMA_SQL
from pathlib import Path


@pytest.mark.parametrize("n,esperado", [
    (None, "—"), (0, "0"), (950, "950"), (1000, "1K"), (50_800, "50.8K"), (31_956, "32K"),
    (999_960, "1M"), (1_384_125, "1.4M"), (108_780_239, "108.8M"), (2_000_000, "2M"),
    (1.2e9, "1.2B"), (-5, "-5"), ("x", "—"), (float("nan"), "—"), (True, "—"),
])
def test_fmt_num(n, esperado):
    assert ui.fmt_num(n) == esperado


def test_fmt_pct_x_secs():
    assert ui.fmt_pct(0.0362) == "3.6%" and ui.fmt_pct(None) == "—" and ui.fmt_pct(0.0123, 2) == "1.23%"
    assert ui.fmt_x(3.66) == "3.7×" and ui.fmt_x(118.4) == "118×" and ui.fmt_x(None) == "—" and ui.fmt_x("a") == "—"
    assert ui.fmt_secs(32.4) == "32 s" and ui.fmt_secs(None) == "—"


def test_fechas_en_hora_de_bogota():
    assert ui.fmt_date("2025-05-01T23:25:01Z") == "01 may 2025"
    assert ui.fmt_date("2025-05-02T02:00:00Z") == "01 may 2025"            # 21:00 en Bogotá, un día antes
    assert ui.fmt_datetime(datetime(2026, 12, 6, 6, 19, tzinfo=timezone.utc)) == "06 dic 2026 01:19"
    assert ui.fmt_date(None) == ui.fmt_date("basura") == "—"
    assert ui.fmt_date(datetime(2025, 5, 1, 12)) == "01 may 2025"        # sin zona = UTC


def test_video_id_y_miniatura():
    assert ui.video_id_from_url("https://www.youtube.com/watch?v=9cw-U6JOb2k") == "9cw-U6JOb2k"
    assert ui.video_id_from_url("https://youtu.be/abcDEF123") == "abcDEF123"
    assert ui.video_id_from_url(None) == "" and ui.thumb_url("") == ""
    assert ui.thumb_url("abc") == "https://i.ytimg.com/vi/abc/hqdefault.jpg"


def test_esc_neutraliza_html():
    assert ui.esc('<script>alert("x")</script>') == "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    assert ui.esc(None) == ""
    assert "<script>" not in ui.chip("<script>", "tono")


def fila(i, views=1_000_000, gancho="pov", visual="persona_a_camara", run=1, title=None, **kw):
    return ui.prepare_row({
        "video_id": f"v{i}", "url": f"https://www.youtube.com/watch?v=v{i}", "title": title or f"Titulo {i}",
        "account": "cuenta", "views": views, "likes": views // 20, "run_id": run, "summary": "resumen",
        "transcript": "hola mundo", "published_at": datetime(2025, 1, i + 1, tzinfo=timezone.utc),
        "analysis": {"hook": "un gancho", "rasgos": {"tipo_gancho": gancho, "tono": "humor"},
                     "formato": {"tipo_visual": visual, "audio": "voz_en_off"}}, **kw})


def test_prepare_row_acepta_json_en_texto_y_nulos():
    r = ui.prepare_row({"url": "https://youtu.be/abcDEF123", "analysis": '{"a": 1}', "script": None})
    assert r["_a"] == {"a": 1} and r["_s"] == {} and r["_vid"] == "abcDEF123"
    assert ui.prepare_row({"analysis": "[1]", "script": "{rota"})["_a"] == {}


def test_filtros_combinados_y_vacios_significan_todos():
    rows = [fila(1, gancho="pov", views=5_000_000), fila(2, gancho="humor", views=900_000, run=2),
            fila(3, gancho="pov", visual="animacion_3d", views=2_000_000, run=2)]
    ids = lambda rs: [r["_vid"] for r in rs]  # noqa: E731
    assert ids(ui.filter_rows(rows)) == ["v1", "v2", "v3"]
    assert ids(ui.filter_rows(rows, selected={"gancho": []})) == ["v1", "v2", "v3"]
    assert ids(ui.filter_rows(rows, selected={"gancho": ["pov"]})) == ["v1", "v3"]
    assert ids(ui.filter_rows(rows, selected={"gancho": ["pov"], "visual": ["animacion_3d"]})) == ["v3"]
    assert ids(ui.filter_rows(rows, views_range=(1_000_000, 3_000_000))) == ["v3"]
    assert ids(ui.filter_rows(rows, run_ids=[2])) == ["v2", "v3"]
    assert ids(ui.filter_rows(rows, selected={"gancho": ["reto"]})) == []


def test_busqueda_sin_acentos_ni_mayusculas_y_todas_las_palabras():
    rows = [fila(1, title="Rutina de PIERNA en el gimnasio"), fila(2, title="Dieta para volumen")]
    assert [r["_vid"] for r in ui.filter_rows(rows, query="pierna gimnasio")] == ["v1"]
    assert [r["_vid"] for r in ui.filter_rows(rows, query="  VOLUMEN ")] == ["v2"]
    assert ui.filter_rows(rows, query="pierna volumen") == []
    assert [r["_vid"] for r in ui.filter_rows(rows, query="hola")] == ["v1", "v2"]     # transcripción
    assert len(ui.filter_rows(rows, query="")) == 2


def test_filtro_por_rasgo_con_sin_dato_y_rango_con_vistas_nulas():
    sin = ui.prepare_row({"video_id": "x", "views": None, "analysis": None, "script": None})
    assert ui.trait(sin, "tipo_gancho") == ui.SIN_DATO
    assert ui.filter_rows([sin], selected={"gancho": [ui.SIN_DATO]}) == [sin]
    assert ui.filter_rows([sin], views_range=(0, 10**9)) == []        # sin vistas no entra a un rango
    assert ui.option_values([fila(1), fila(2), fila(3, gancho="humor"), sin], "tipo_gancho") == ["pov", "humor", ui.SIN_DATO]


def test_orden_con_nulos_al_final_y_fechas():
    rows = [fila(1, views=10), fila(2, views=30), ui.prepare_row({"video_id": "n", "views": None}), fila(3, views=20)]
    assert [r["_vid"] for r in ui.sort_rows(rows, "views")] == ["v2", "v3", "v1", "n"]
    assert [r["_vid"] for r in ui.sort_rows(rows[:2], "published_at")] == ["v2", "v1"]
    assert ui.sort_rows([], "views") == []


def test_kpis_incluyendo_vacio():
    refs = [fila(1, views=805_434), fila(2, views=2_000_000)]
    runs = [{"started_at": datetime(2026, 12, 6, tzinfo=timezone.utc), "duplicates_skipped": 1},
            {"started_at": datetime(2026, 12, 7, tzinfo=timezone.utc), "duplicates_skipped": 2}]
    k = ui.kpis(refs, runs, 0)
    assert k["referentes"] == 2 and k["corridas"] == 2 and k["min_views"] == 805_434
    assert k["min_likes"] == 805_434 // 20 and k["duplicados_saltados"] == 3 and k["duplicados_en_db"] == 0
    assert k["ultima_corrida"] == datetime(2026, 12, 7, tzinfo=timezone.utc)
    vacio = ui.kpis([], [], 0)
    assert vacio["min_views"] is None and vacio["ultima_corrida"] is None


def test_chips_y_timeline_escapan_y_aceptan_datos_faltantes():
    a = {"formato": {"tipo_visual": "animacion_3d", "hay_persona_hablando": False, "elementos_visuales_clave": ["flechas", "otro"]},
         "rasgos": {"tipo_gancho": "error_comun"}}
    h = ui.chips_html(a, grupo="Grupo <b>1</b>")
    assert "animacion 3d" in h and "nadie habla" in h and "flechas" in h and "gancho: error comun" in h
    assert "otro" not in h and "<b>1</b>" not in h and "&lt;b&gt;" in h
    assert ui.chips_html({}) == "" and ui.chips_html(None) == ""
    tl = ui.beat_timeline_html([{"timestamp": "0:02", "duracion_seg": 3, "lo_que_se_ve": "<img src=x>"}, "roto"],
                               tiempo_key="timestamp")
    assert "0:02" in tl and "3 s" in tl and "<img" not in tl
    assert ui.beat_timeline_html([], tiempo_key="timestamp") == ""
    assert "Beat 1" in ui.beat_timeline_html([{"beat": "beat_1"}], tiempo_key="beat")


def test_script_markdown_completo_y_vacio():
    r = ui.prepare_row({"title": "T", "url": "u", "account": "a", "script": {
        "hook": "H", "cta": "C", "notas": "N", "duracion_estimada_seg": 7,
        "desarrollo": [{"duracion_seg": 2, "lo_que_se_ve": "ve", "lo_que_se_oye": "oye", "texto_en_pantalla": "txt"}],
        "adaptacion_formato": {"se_mantiene": "A", "cambia": "B", "por_que": "P"}}})
    md = ui.script_markdown(r)
    for s in ("# Guion — T", "## Gancho", "H", "1. (2 s)", "- Se ve: ve", "- Se oye: oye", "- En pantalla: txt",
              "## CTA", "- Se mantiene: A", "- Cambia: B", "- Por qué: P", "## Notas", "Duración estimada: 7 s"):
        assert s in md
    assert ui.script_markdown(ui.prepare_row({"title": "T", "script": None})).startswith("# Guion — T")


def test_safe_filename():
    assert ui.safe_filename("Hay 3 tipos de mujeres en el gym!", "9cw") == "guion-hay-3-tipos-de-mujeres-en-el-gym-9cw.md"
    assert ui.safe_filename("", "x") == "guion-guion-x.md"
    assert "/" not in ui.safe_filename("../../etc/passwd", "x")


def test_schema_sql_y_archivo_tienen_las_mismas_columnas_nuevas():
    archivo = (Path(__file__).resolve().parent.parent / "schema.sql").read_text(encoding="utf-8")
    import re
    for sql in (SCHEMA_SQL,):
        for col in re.findall(r"ADD COLUMN IF NOT EXISTS (\w+)", sql):
            assert col in archivo
    assert "CREATE TABLE IF NOT EXISTS clusters" in archivo and "CREATE TABLE IF NOT EXISTS clusters" in SCHEMA_SQL
