"""Dashboard Streamlit: referentes virales de gimnasio, patrones, corridas y cómo funciona.

Pestañas: Referentes | Patrones | Corridas | Cómo funciona.
Despliegue en Streamlit Community Cloud:
  - Main file path: dashboard.py
  - Secretos: pega el .env como TOML en Settings -> Secrets (GEMINI_API_KEY, etc.)
Lee secretos de st.secrets y, como respaldo, de variables de entorno.
"""
from __future__ import annotations

import os

import streamlit as st

# Volcar st.secrets a os.environ para que Config.from_env los vea
for k in ("GEMINI_API_KEY", "YOUTUBE_API_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "SUPABASE_DB_URL", "GEMINI_NICHE_MODEL",
          "GEMINI_VIDEO_MODEL", "GEMINI_SCRIPT_MODEL", "GEMINI_JUDGE_MODEL",
          "NICHE", "NICHE_CITY", "MAX_RESULTS_PER_RUN", "LATAM_PAGES_PER_RUN",
          "USE_SCRIPT_JUDGE", "USE_EMBED_DEDUP", "USE_QUERY_PLANNER"):
    try:
        if k in st.secrets:
            os.environ[k] = str(st.secrets[k])
    except Exception:
        pass

from app import patterns as pt  # noqa: E402
from app import ui  # noqa: E402
from app.config import Config  # noqa: E402

st.set_page_config(page_title="Máquina de referentes — Gimnasios", page_icon="🏋️", layout="wide",
                   initial_sidebar_state="auto")

CSS = """
<style>
:root{--rm-ink:#0f172a;--rm-muted:#475569;--rm-line:#e2e8f0;--rm-soft:#f8fafc;--rm-accent:#dc2626}
.block-container{padding-top:2.2rem;padding-bottom:3rem;max-width:1400px}
.rm-title-main{font-size:1.9rem;font-weight:800;color:var(--rm-ink);margin:0;line-height:1.2}
.rm-sub{color:var(--rm-muted);font-size:.95rem;margin:.15rem 0 1rem}
.rm-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:.7rem;margin:.2rem 0 1.1rem}
.rm-kpi{background:#fff;border:1px solid var(--rm-line);border-radius:12px;padding:.7rem .9rem}
.rm-kpi .l{font-size:.74rem;color:var(--rm-muted);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
.rm-kpi .v{font-size:1.4rem;font-weight:800;color:var(--rm-ink);line-height:1.25}
.rm-kpi .s{font-size:.78rem;color:var(--rm-muted)}
.rm-kpi.ok .v{color:#15803d}
.rm-card{display:flex;gap:1rem;align-items:flex-start}
.rm-thumb{width:150px;height:104px;object-fit:cover;border-radius:10px;flex:none;background:#0f172a}
.rm-body{flex:1;min-width:0}
.rm-title{font-size:1.08rem;font-weight:700;color:var(--rm-ink);line-height:1.3;margin:0 0 .2rem}
.rm-meta{font-size:.86rem;color:var(--rm-muted);margin-bottom:.5rem}
.rm-plat{display:inline-block;padding:.05rem .5rem;border-radius:6px;font-size:.74rem;font-weight:700;
  background:#fee2e2;color:#991b1b;margin-right:.35rem}
.rm-stats{display:flex;flex-wrap:wrap;gap:.45rem}
.rm-stat{background:var(--rm-soft);border:1px solid var(--rm-line);border-radius:8px;padding:.25rem .6rem;
  font-size:.8rem;color:var(--rm-muted);line-height:1.25}
.rm-stat b{display:block;font-size:1.05rem;color:var(--rm-ink)}
.rm-chips{display:flex;flex-wrap:wrap;gap:.3rem;margin:.35rem 0 .6rem}
.rm-chip{border:1px solid rgba(15,23,42,.12);padding:.12rem .55rem;border-radius:999px;font-size:.78rem;font-weight:600;white-space:nowrap}
.rm-h{font-size:.78rem;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--rm-muted);margin:.9rem 0 .3rem}
.rm-panel-t{font-size:1.1rem;font-weight:800;color:var(--rm-ink);margin:0 0 .3rem;padding-bottom:.3rem;
  border-bottom:3px solid var(--rm-accent)}
.rm-panel-t.alt{border-bottom-color:#2563eb}
.rm-text{color:var(--rm-ink);font-size:.93rem;line-height:1.5}
.rm-scroll{max-height:150px;overflow-y:auto;padding:.5rem .7rem;background:var(--rm-soft);border:1px solid var(--rm-line);
  border-radius:8px;color:var(--rm-ink);font-size:.88rem;line-height:1.45}
.rm-timeline{list-style:none;margin:.2rem 0;padding:0 0 0 1rem;border-left:3px solid var(--rm-line)}
.rm-timeline li{position:relative;margin:0 0 .7rem;padding-left:.7rem}
.rm-timeline li:before{content:"";position:absolute;left:-1.42rem;top:.3rem;width:.7rem;height:.7rem;border-radius:50%;
  background:var(--rm-accent);border:2px solid #fff}
.rm-timeline.alt li:before{background:#2563eb}
.rm-bh{display:flex;gap:.5rem;align-items:center;margin-bottom:.1rem}
.rm-bt{font-weight:800;color:var(--rm-ink);font-size:.9rem}
.rm-dur{background:#e2e8f0;color:#0f172a;border-radius:6px;padding:0 .4rem;font-size:.75rem;font-weight:700}
.rm-bl{font-size:.88rem;color:var(--rm-ink);line-height:1.4}
.rm-bl b{color:var(--rm-muted);font-weight:700}
.rm-adapt{background:#fef9c3;border:1px solid #facc15;border-left:6px solid #eab308;border-radius:8px;
  padding:.6rem .8rem;color:#422006;font-size:.9rem;line-height:1.45;margin:.4rem 0}
.rm-adapt b{color:#713f12}
.rm-hook{background:#fff1f2;border-left:5px solid var(--rm-accent);border-radius:6px;padding:.5rem .75rem;color:var(--rm-ink);
  font-size:.95rem;font-weight:600;margin:.2rem 0 .4rem}
.rm-cta{background:#eff6ff;border-left:5px solid #2563eb;border-radius:6px;padding:.5rem .75rem;color:var(--rm-ink);font-size:.93rem}
.rm-note{background:#fffbeb;border:1px solid #fcd34d;border-radius:10px;padding:.7rem .9rem;color:#78350f;font-size:.9rem;
  line-height:1.45;margin:.2rem 0 1rem}
.rm-find{background:#fff;border:1px solid var(--rm-line);border-left:6px solid #16a34a;border-radius:10px;
  padding:.65rem .9rem;margin:.45rem 0}
.rm-find .t{font-weight:800;color:var(--rm-ink);font-size:.95rem}
.rm-find .x{color:var(--rm-ink);font-size:.93rem;line-height:1.45}
.rm-ok{display:inline-block;background:#dcfce7;color:#14532d;border-radius:6px;padding:0 .45rem;font-size:.72rem;font-weight:800;
  margin-left:.4rem;vertical-align:middle}
.rm-group{background:#fff;border:1px solid var(--rm-line);border-radius:12px;padding:.7rem .9rem;margin:.5rem 0}
.rm-group .n{font-weight:800;color:var(--rm-ink);font-size:1rem}
.rm-group .m{color:var(--rm-muted);font-size:.84rem}
.rm-empty{text-align:center;padding:2rem 1rem;color:var(--rm-muted);border:2px dashed var(--rm-line);border-radius:12px}
@media (max-width:700px){
  .rm-card{flex-direction:column}
  .rm-thumb{width:100%;height:150px}
  .rm-title-main{font-size:1.45rem}
  .rm-kpi .v{font-size:1.3rem}
  .block-container{padding-left:1rem;padding-right:1rem;padding-top:3.6rem}
}
</style>
"""
st.html(CSS)

cfg = Config.from_env()
missing = cfg.missing_secrets()
if missing:
    st.error(
        "Faltan secretos para conectar a la base de datos y las APIs: "
        + ", ".join(missing)
        + ". Configúralos en Settings → Secrets (Streamlit Cloud) o en el .env local."
    )
    st.stop()


@st.cache_resource
def get_store():
    from app.store import PostgresStore
    s = PostgresStore(cfg.supabase_db_url)
    s.ensure_schema()
    return s


def _query(sql: str, params=None) -> list[dict]:
    """SELECT como lista de dicts. Si la conexión se cayó (inactividad), reconecta una vez."""
    for intento in (1, 2):
        try:
            with get_store()._conn.cursor() as cur:
                cur.execute(sql, params)
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, r)) for r in cur.fetchall()]
        except Exception:
            if intento == 2:
                raise
            get_store.clear()


@st.cache_data(ttl=60, show_spinner=False)
def fetch_referentes() -> list[dict]:
    return _query(
        """SELECT video_id, url, account, published_at, views, likes, title, summary, transcript, analysis, script,
                  created_at, platform, run_id, comment_count, channel_subs, like_rate, comment_rate,
                  views_per_day, x_canal, cluster_id, duration_seconds
           FROM referentes ORDER BY created_at DESC""")


@st.cache_data(ttl=60, show_spinner=False)
def fetch_runs() -> list[dict]:
    return _query(
        """SELECT run_id, started_at, finished_at, candidates, passed_viral, passed_niche,
                  new_saved, duplicates_skipped, errors, notes
           FROM runs ORDER BY run_id DESC LIMIT 50""")


@st.cache_data(ttl=60, show_spinner=False)
def fetch_clusters() -> list[dict]:
    return _query("SELECT cluster_id, name, size, detail FROM clusters ORDER BY cluster_id")


@st.cache_data(ttl=60, show_spinner=False)
def count_duplicates() -> int:
    return _query("""SELECT count(*) AS n FROM (SELECT 1 FROM referentes GROUP BY platform, video_id
                     HAVING count(*) > 1) t""")[0]["n"]


try:
    refs = [ui.prepare_row(r) for r in fetch_referentes()]
    runs = fetch_runs()
    try:
        clusters = fetch_clusters()
    except Exception:  # la tabla de grupos puede no existir todavía: la página sigue sin ellos
        clusters = []
    dups = count_duplicates()
except Exception:
    st.error("No pude leer la base de datos. Puede ser un corte momentáneo de Supabase.")
    if st.button("Reintentar"):
        st.cache_data.clear()
        st.rerun()
    st.stop()

cluster_name = {c["cluster_id"]: c["name"] for c in clusters}
k = ui.kpis(refs, runs, dups)


# ---------- piezas ----------
def kpi_card(label: str, value: str, sub: str = "", ok: bool = False) -> str:
    return (f'<div class="rm-kpi{" ok" if ok else ""}"><div class="l">{ui.esc(label)}</div>'
            f'<div class="v">{ui.esc(value)}</div><div class="s">{ui.esc(sub)}</div></div>')


def table_h(n: int) -> int:
    """Alto de una tabla para que se vean todas sus filas (35 px por fila + encabezado)."""
    return 35 * (n + 1) + 3


def kpi_row(cards: list[str]) -> None:
    st.html(f'<div class="rm-kpis">{"".join(cards)}</div>')


def stat(valor: str, etiqueta: str) -> str:
    return f'<div class="rm-stat"><b>{ui.esc(valor)}</b>{ui.esc(etiqueta)}</div>'


def card_header(r: dict) -> str:
    thumb = ui.thumb_url(r["_vid"])
    img = (f'<img class="rm-thumb" src="{ui.esc(thumb)}" alt="Miniatura de {ui.esc(r.get("title"))}" loading="lazy">'
           if thumb else "")
    plat = r.get("platform") or "youtube"
    plat = "YouTube" if plat.lower() == "youtube" else plat.capitalize()
    stats = "".join([
        stat(ui.fmt_num(r.get("views")), "vistas"), stat(ui.fmt_num(r.get("likes")), "likes"),
        stat(ui.fmt_pct(r.get("like_rate")), "like rate"), stat(ui.fmt_x(r.get("x_canal")), "x canal"),
        stat(ui.fmt_num(r.get("views_per_day")), "vistas/día"),
    ])
    return (f'<div class="rm-card">{img}<div class="rm-body">'
            f'<div class="rm-title">{ui.esc(r.get("title") or "(sin título)")}</div>'
            f'<div class="rm-meta"><span class="rm-plat">▶ {ui.esc(plat)}</span>@{ui.esc(r.get("account"))} · '
            f'{ui.fmt_date(r.get("published_at"))} · {ui.fmt_secs(r.get("duration_seconds"))}</div>'
            f'<div class="rm-stats">{stats}</div></div></div>')


def render_original(r: dict) -> None:
    a = r["_a"]
    st.html('<div class="rm-panel-t">Original</div>')
    st.html(ui.chips_html(a, cluster_name.get(r.get("cluster_id"), "")))
    if r.get("summary"):
        st.html(f'<div class="rm-h">De qué trata</div><div class="rm-text">{ui.esc(r["summary"])}</div>')
    if r.get("transcript"):
        st.html(f'<div class="rm-h">Transcripción</div><div class="rm-scroll">{ui.esc(r["transcript"])}</div>')
    else:
        st.html('<div class="rm-h">Transcripción</div><div class="rm-text">Sin voz que transcribir.</div>')
    if a.get("hook"):
        st.html(f'<div class="rm-h">Gancho</div><div class="rm-hook">{ui.esc(a["hook"])}</div>')
    tl = ui.beat_timeline_html(a.get("beats"), tiempo_key="timestamp")
    if tl:
        st.html(f'<div class="rm-h">Beats con tiempo</div>{tl}')
    why = [w for w in (a.get("why_it_worked") or []) if w]
    if why:
        items = "".join(f"<li>{ui.esc(w)}</li>" for w in why)
        st.html(f'<div class="rm-h">Por qué funcionó</div><ul class="rm-text">{items}</ul>')
    mets = [("Comentarios", ui.fmt_num(r.get("comment_count"))), ("Comment rate", ui.fmt_pct(r.get("comment_rate"), 2)),
            ("Suscriptores del canal", ui.fmt_num(r.get("channel_subs")))]
    st.html('<div class="rm-h">Números extra</div><div class="rm-stats">'
            + "".join(stat(v, l) for l, v in mets) + "</div>")


def render_script(r: dict) -> None:
    s = r["_s"]
    st.html('<div class="rm-panel-t alt">Tu guion</div>')
    if not s:
        st.info("Este referente todavía no tiene guion.")
        return
    if s.get("hook"):
        st.html(f'<div class="rm-h">Gancho</div><div class="rm-hook">{ui.esc(s["hook"])}</div>')
    tl = ui.beat_timeline_html(s.get("desarrollo"), tiempo_key="beat").replace("rm-timeline", "rm-timeline alt")
    if tl:
        dur = s.get("duracion_estimada_seg")
        st.html(f'<div class="rm-h">Línea de tiempo{f" · {ui.fmt_secs(dur)}" if dur else ""}</div>{tl}')
    if s.get("cta"):
        st.html(f'<div class="rm-h">CTA</div><div class="rm-cta">{ui.esc(s["cta"])}</div>')
    ad = ui.as_dict(s.get("adaptacion_formato"))
    if ad:
        st.html('<div class="rm-h">Adaptación de formato</div><div class="rm-adapt">'
                f'<b>Se mantiene:</b> {ui.esc(ad.get("se_mantiene"))}<br>'
                f'<b>Cambia:</b> {ui.esc(ad.get("cambia"))}<br><b>Por qué:</b> {ui.esc(ad.get("por_que"))}</div>')
    if s.get("notas"):
        st.html(f'<div class="rm-h">Notas</div><div class="rm-text">{ui.esc(s["notas"])}</div>')


def render_card(r: dict) -> None:
    with st.container(border=True):
        st.html(card_header(r))
        c1, c2, c3, _ = st.columns([1, 1.5, 1.2, 3])
        if r.get("url"):
            c1.link_button("Ver video ↗", r["url"])
        md = ui.script_markdown(r)
        if r["_s"]:
            c2.download_button("Descargar guion (.md)", md, file_name=ui.safe_filename(r.get("title"), r["_vid"]),
                               mime="text/markdown", key=f"dl_{r['_vid']}")
            with c3.popover("Copiar guion"):
                st.caption("Usa el ícono de copiar de la esquina del recuadro.")
                st.code(md, language="markdown", wrap_lines=True)
        with st.expander("Ver original y guion"):
            left, right = st.columns(2, gap="large")
            with left:
                render_original(r)
            with right:
                render_script(r)


# ---------- encabezado ----------
st.html('<p class="rm-title-main">🏋️ Máquina de referentes virales · Gimnasios</p>'
        '<p class="rm-sub">Shorts de YouTube que pasaron el filtro viral, con su análisis y un guion listo para un gimnasio en Bogotá.</p>')

kpi_row([
    kpi_card("Referentes", str(k["referentes"]), "guardados"),
    kpi_card("Corridas", str(k["corridas"]), "ejecutadas"),
    kpi_card("Última corrida", ui.fmt_date(k["ultima_corrida"]),
             (ui.fmt_datetime(k["ultima_corrida"])[-5:] + " · hora de Bogotá") if k["ultima_corrida"] else ""),
    kpi_card("Duplicados en base", str(k["duplicados_en_db"]),
             f'{k["duplicados_saltados"]} saltados al guardar', ok=k["duplicados_en_db"] == 0),
    kpi_card("Mín. vistas", ui.fmt_num(k["min_views"]), f'filtro: ≥ {ui.fmt_num(cfg.viral_min_views)}',
             ok=k["min_views"] is not None and k["min_views"] >= cfg.viral_min_views),
    kpi_card("Mín. likes", ui.fmt_num(k["min_likes"]), f'filtro: ≥ {ui.fmt_num(cfg.viral_min_likes)}',
             ok=k["min_likes"] is not None and k["min_likes"] >= cfg.viral_min_likes),
])

# ---------- filtros (sidebar) ----------
FILTER_KEYS = ["f_gancho", "f_visual", "f_audio", "f_tono", "f_tema", "f_runs", "f_q", "f_views", "f_sort", "f_n"]


def reset_filters() -> None:
    for key in FILTER_KEYS:
        st.session_state.pop(key, None)


selected: dict[str, list[str]] = {}
views_range = None
run_ids: list[int] = []
query = ""
sort_label = list(ui.SORTS)[0]
with st.sidebar:
    st.markdown("### Filtros")
    st.caption("Se aplican a la pestaña Referentes.")
    query = st.text_input("Buscar", key="f_q", placeholder="título, cuenta, resumen, transcripción")
    for fk, (campo, etiqueta) in ui.FILTROS.items():
        selected[fk] = st.multiselect(etiqueta, ui.option_values(refs, campo), key=f"f_{fk}",
                                      placeholder="Todos")
    vs = [r["views"] for r in refs if r.get("views") is not None]
    if vs and max(vs) > min(vs):
        lo, hi = int(min(vs) // 100_000) / 10, -(-int(max(vs)) // 100_000) / 10   # millones, 1 decimal
        a, b = st.slider("Vistas (millones)", lo, hi, (lo, hi), step=0.1, format="%.1f M", key="f_views")
        views_range = (int(a * 1e6), int(b * 1e6)) if (a, b) != (lo, hi) else None
    run_ids = st.multiselect("Corrida", sorted({r["run_id"] for r in refs if r.get("run_id") is not None}),
                             key="f_runs", placeholder="Todas", format_func=lambda i: f"Corrida {i}")
    sort_label = st.selectbox("Ordenar por", list(ui.SORTS), key="f_sort")
    st.button("Limpiar filtros", on_click=reset_filters)

tab_ref, tab_pat, tab_runs, tab_how = st.tabs(["Referentes", "Patrones", "Corridas", "Cómo funciona"])

# ---------- Referentes ----------
with tab_ref:
    if not refs:
        st.html('<div class="rm-empty"><b>Aún no hay referentes.</b><br>Ve a la pestaña «Corridas» y pulsa '
                '«Correr ahora» para buscar los primeros.</div>')
    else:
        shown = ui.sort_rows(ui.filter_rows(refs, selected=selected, views_range=views_range, run_ids=run_ids,
                                            query=query), ui.SORTS[sort_label])
        st.caption(f"Mostrando {len(shown)} de {len(refs)} referentes · orden: {sort_label}")
        if not shown:
            st.html('<div class="rm-empty"><b>Ningún referente coincide con esos filtros.</b><br>'
                    'Prueba con menos filtros o pulsa «Limpiar filtros» en la barra lateral.</div>')
        n = st.session_state.get("f_n", 10)
        for r in shown[:n]:
            render_card(r)
        if len(shown) > n:
            if st.button(f"Mostrar {min(10, len(shown) - n)} más ({len(shown) - n} restantes)"):
                st.session_state["f_n"] = n + 10
                st.rerun()

# ---------- Patrones ----------
with tab_pat:
    df = pt.build_frame(refs)
    muestra = pt.resumen_muestra(df)
    st.html(f'<div class="rm-note"><b>Muestra: {muestra["n_analizados"]} videos analizados</b> '
            f'(de {muestra["n_total"]} guardados). {ui.esc(muestra["aviso"])}</div>')
    if muestra["n_analizados"] < 2:
        st.html('<div class="rm-empty"><b>Todavía no hay suficientes videos analizados para ver patrones.</b></div>')
    else:
        st.subheader("Qué comparten los virales")
        hall = pt.top_findings(df)
        for h in hall:
            st.html(f'<div class="rm-find"><div class="t">{ui.esc(h["titulo"])}'
                    f'<span class="rm-ok">✔ respaldado por datos</span></div>'
                    f'<div class="x">{ui.esc(h["texto"])}</div></div>')
        st.caption("Los números salen de código (pandas) sobre el vocabulario fijo del análisis. "
                   "Decidir qué usar, evitar o probar es decisión tuya: aquí solo están los datos.")

        c1 = c2 = st.container()
        with c1:
            st.markdown("#### Rasgos más comunes")
            tc = pt.trait_counts(df).head(15)
            st.dataframe(
                tc.assign(Rasgo=tc["trait"].map(pt.pretty), Videos=tc["n"].astype(str) + " de " + tc["total"].astype(str),
                          Porcentaje=tc["share"] * 100)[["Rasgo", "Videos", "Porcentaje"]],
                hide_index=True, width="stretch", height=table_h(len(tc)),
                column_config={"Porcentaje": st.column_config.ProgressColumn(
                    "% de videos", min_value=0, max_value=100, format="%.0f%%")})
        with c2:
            st.markdown("#### Combinaciones que se repiten")
            st.caption("Sin los rasgos que casi todos tienen. Una fila por grupo de videos.")
            cb = pt.top_combinations(df)
            if cb.empty:
                st.info("Ninguna combinación se repite en 3 o más videos.")
            else:
                st.dataframe(
                    cb.assign(Videos=cb["n"].astype(str) + " de " + cb["total"].astype(str))
                    .rename(columns={"combo": "Combinación", "vistas_prom": "Vistas prom.", "like_rate_prom": "Like rate"})
                    [["Combinación", "Videos", "Vistas prom.", "Like rate"]],
                    hide_index=True, width="stretch", height=table_h(len(cb)),
                    column_config={"Combinación": st.column_config.TextColumn(width="large"),
                                   "Videos": st.column_config.TextColumn(width="small"),
                                   "Vistas prom.": st.column_config.NumberColumn(format="compact", width="small"),
                                   "Like rate": st.column_config.NumberColumn(format="percent", width="small")})

        st.markdown("#### Con el rasgo vs sin él (lift)")
        st.caption("Lift = promedio con el rasgo ÷ promedio sin él. «Confiable» pide al menos 3 videos con y 3 sin el rasgo.")
        lf = pt.trait_lift(df)
        if lf.empty:
            st.info("Aún no hay rasgos que distingan a unos videos de otros.")
        else:
            lf = lf.head(20)
            st.dataframe(
                lf.assign(Rasgo=lf["trait"].map(pt.pretty), Muestra=lf["n_con"].astype(str) + " con / " + lf["n_sin"].astype(str) + " sin",
                          Confiable=lf["confiable"].map({True: "✔ sí", False: "⚠ muestra chica"}))
                .rename(columns={"vistas_con": "Vistas con", "vistas_sin": "Vistas sin", "lift_vistas": "Lift vistas",
                                 "like_rate_con": "Like rate con", "like_rate_sin": "Like rate sin",
                                 "lift_like_rate": "Lift like rate"})
                [["Rasgo", "Muestra", "Vistas con", "Vistas sin", "Lift vistas", "Like rate con", "Like rate sin",
                  "Lift like rate", "Confiable"]],
                hide_index=True, width="stretch", height=table_h(len(lf)),
                column_config={"Vistas con": st.column_config.NumberColumn(format="compact"),
                               "Vistas sin": st.column_config.NumberColumn(format="compact"),
                               "Lift vistas": st.column_config.NumberColumn(format="%.1f×"),
                               "Lift like rate": st.column_config.NumberColumn(format="%.2f×"),
                               "Like rate con": st.column_config.NumberColumn(format="percent"),
                               "Like rate sin": st.column_config.NumberColumn(format="percent")})

        st.markdown("#### Duración y ritmo de cortes")
        ds = pt.duration_stats(df)
        kpi_row([
            kpi_card("Duración mediana", ui.fmt_secs(ds["duracion_mediana"]) if ds["duracion_mediana"] is not None else "—",
                     f'media {ui.fmt_secs(ds["duracion_media"])}' if ds["duracion_media"] is not None else ""),
            kpi_card("Cortes por 10 s (mediana)",
                     f'{ds["cortes_por_10s_mediana"]:.1f}' if ds["cortes_por_10s_mediana"] is not None else "—",
                     f'media {ds["cortes_por_10s_media"]:.1f} · {ds["n_cortes"]} videos' if ds["cortes_por_10s_media"] is not None else ""),
        ])

        st.markdown("#### Tipo de gancho vs vistas")
        hv = pt.hook_vs_views(df)
        if not hv.empty:
            h1, h2 = st.columns([3, 2], gap="large")
            with h1:
                st.dataframe(
                    hv.assign(Gancho=hv["gancho"].str.replace("_", " ", regex=False))
                    .rename(columns={"n": "Videos", "vistas_prom": "Vistas prom.", "vistas_mediana": "Vistas mediana",
                                     "like_rate_prom": "Like rate", "x_canal_prom": "x canal"})
                    [["Gancho", "Videos", "Vistas prom.", "Vistas mediana", "Like rate", "x canal"]],
                    hide_index=True, width="stretch", height=table_h(len(hv)),
                    column_config={"Vistas prom.": st.column_config.NumberColumn(format="compact"),
                                   "Vistas mediana": st.column_config.NumberColumn(format="compact"),
                                   "Like rate": st.column_config.NumberColumn(format="percent"),
                                   "x canal": st.column_config.NumberColumn(format="%.1f×")})
            with h2:
                st.caption("Vistas medianas por gancho (millones)")
                st.bar_chart((hv.assign(Gancho=hv["gancho"].str.replace("_", " ", regex=False)).set_index("Gancho")[["vistas_mediana"]] / 1e6)
                             .rename(columns={"vistas_mediana": "Millones de vistas (mediana)"}), horizontal=True, height=320,
                             color="#dc2626")

        st.markdown("#### Grupos de videos parecidos")
        if not clusters:
            st.info("Aún no hay grupos. Se calculan con `python -m scripts.patterns --cluster`.")
        else:
            det = clusters[0].get("detail") or {}
            sil = det.get("silhouette")
            st.caption(f"{len(clusters)} grupos (k elegido por silhouette = {sil}). Valores cerca de 0 significan grupos poco "
                       "separados: tómalos como orientación, no como categorías firmes. Los nombres los pone Gemini con los rasgos del grupo.")
            by_id = {r["_vid"]: r for r in refs}
            for c in clusters:
                d = c.get("detail") or {}
                chips = "".join(ui.chip(f"{pt.pretty(t)} ({n})", "elemento") for t, n in d.get("top_traits", [])[:5])
                miembros = [by_id[v] for v in d.get("video_ids", []) if v in by_id]
                vp = [m["views"] for m in miembros if m.get("views") is not None]
                med = f' · mediana {ui.fmt_num(sorted(vp)[len(vp) // 2])} vistas' if vp else ""
                st.html(f'<div class="rm-group"><div class="n">{ui.esc(c["name"])}</div>'
                        f'<div class="m">{c["size"]} videos{med}</div><div class="rm-chips">{chips}</div></div>')
                with st.expander(f"Ver los {c['size']} videos"):
                    for m in sorted(miembros, key=lambda m: -(m.get("views") or 0)):
                        st.markdown(f"- [{m.get('title')}]({m.get('url')}) · @{m.get('account')} · "
                                    f"{ui.fmt_num(m.get('views'))} vistas")

# ---------- Corridas ----------
with tab_runs:
    c1, c2 = st.columns([1, 3])
    with c1:
        run_clicked = st.button("▶️ Correr ahora", type="primary")
    with c2:
        st.caption("Busca videos nuevos, filtra con código (vistas y likes), analiza, escribe el guion y guarda. "
                   "Puede tardar unos minutos.")
    if run_clicked:
        try:
            with st.spinner("Corriendo el pipeline… (puede tardar unos minutos)"):
                from app.factory import build_pipeline
                pipe, s2 = build_pipeline(cfg)
                try:
                    stats = pipe.run()
                finally:
                    s2.close()
            st.cache_data.clear()
            st.success(f"Corrida {stats.run_id}: {stats.new_saved} nuevos, "
                       f"{stats.duplicates_skipped} duplicados saltados, {stats.errors} errores. "
                       "Recarga la página para ver los datos nuevos.")
        except Exception as e:  # noqa: BLE001
            st.error(f"La corrida no pudo terminar: {type(e).__name__}. Revisa las llaves y la cuota de Gemini/YouTube.")
    if not runs:
        st.html('<div class="rm-empty"><b>Sin corridas todavía.</b><br>Pulsa «Correr ahora» para hacer la primera.</div>')
    else:
        import pandas as pd
        rdf = pd.DataFrame(runs).sort_values("run_id")
        # Una corrida en marcha o caída no tiene finished_at ni contadores: NaT/NaN/None, nunca romper
        for _c in ("candidates", "passed_viral", "passed_niche", "new_saved", "duplicates_skipped", "errors"):
            rdf[_c] = pd.to_numeric(rdf[_c], errors="coerce").fillna(0).astype(int)
        st.markdown("#### Nuevos vs duplicados saltados por corrida")
        chart = rdf.assign(Corrida="Corrida " + rdf["run_id"].astype(str)).set_index("Corrida")[["new_saved", "duplicates_skipped"]] \
            .rename(columns={"new_saved": "Nuevos", "duplicates_skipped": "Duplicados saltados"})
        st.bar_chart(chart, color=["#16a34a", "#f59e0b"], height=260, stack=False)
        st.markdown("#### Historial")
        tabla = rdf.sort_values("run_id", ascending=False).assign(
            Inicio=lambda d: d["started_at"].map(ui.fmt_datetime),
            Fin=lambda d: d["finished_at"].map(lambda v: ui.fmt_datetime(v, vacio="en curso")))
        st.dataframe(
            tabla.rename(columns={"run_id": "Corrida", "candidates": "Candidatos", "passed_viral": "Pasan filtro viral",
                                  "passed_niche": "Pasan nicho", "new_saved": "Nuevos", "duplicates_skipped": "Duplicados saltados",
                                  "errors": "Errores", "notes": "Notas"})
            [["Corrida", "Inicio", "Fin", "Candidatos", "Pasan filtro viral", "Pasan nicho", "Nuevos", "Duplicados saltados",
              "Errores", "Notas"]],
            hide_index=True, width="stretch", height=table_h(len(tabla)))
        st.caption(f"Total: {int(rdf['new_saved'].sum())} nuevos y {int(rdf['duplicates_skipped'].sum())} duplicados saltados. "
                   f"Duplicados dentro de la base: {dups} (la tabla tiene UNIQUE(plataforma, video)).")

# ---------- Cómo funciona ----------
with tab_how:
    st.markdown(f"""
#### De la búsqueda al guion
1. **Buscar.** YouTube Data API: lista rotatoria de búsquedas (español, inglés, hashtags), una pasada extra con
   sesgo Latam (región + idioma español) y los canales que ya dieron un referente.
2. **Filtrar con código.** Un video pasa solo si tiene **≥ {cfg.viral_min_views:,} vistas y ≥ {cfg.viral_min_likes:,} likes**
   y dura 180 s o menos. Ninguna IA decide esto.
3. **No repetir.** `UNIQUE(plataforma, video)` en la base y un chequeo antes de gastar IA.
4. **Analizar.** Gemini mira el video: resumen, transcripción, gancho, beats con tiempo, formato y rasgos con vocabulario fijo.
5. **Guion.** Gemini escribe 30–60 s para un gimnasio en {cfg.niche_city}, fiel al formato del original, y lo explica en
   «Adaptación de formato».
6. **Guardar y medir.** Cada corrida refresca vistas, likes y las métricas de todo lo guardado.

#### Números que calcula el código
| Métrica | Qué es |
|---|---|
| like rate | likes ÷ vistas |
| comment rate | comentarios ÷ vistas |
| vistas por día | vistas ÷ días desde la publicación (mínimo 1 día) |
| x canal | vistas ÷ suscriptores del canal. Alto = un canal chico se volvió viral: pesó el **formato** |

#### Qué hace el código y qué hace la IA
- **Código:** filtro viral, duplicados, métricas, conteos, lift, combinaciones, grupos (k-means).
- **IA (Gemini):** analizar el video, escribir el guion, juzgar el guion y **ponerle nombre** a cada grupo.

#### Interruptores activos
`script_judge`: {"sí" if cfg.use_script_judge else "no"} · `embed_dedup`: {"sí" if cfg.use_embed_dedup else "no"} ·
`query_planner`: {"sí" if cfg.use_query_planner else "no"} · pasada Latam: {cfg.latam_pages_per_run} página(s) por corrida
""")
