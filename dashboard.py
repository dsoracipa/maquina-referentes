"""Dashboard Streamlit: referentes, sus números, estructura original vs guion,
historial de corridas y botón "Correr ahora".

Despliegue en Streamlit Community Cloud:
  - Main file path: dashboard.py
  - Secretos: pega el .env como TOML en Settings -> Secrets (GEMINI_API_KEY, etc.)
Lee secretos de st.secrets y, como respaldo, de variables de entorno.
"""
from __future__ import annotations

import json
import os

import streamlit as st

# Volcar st.secrets a os.environ para que Config.from_env los vea
for k in ("GEMINI_API_KEY", "YOUTUBE_API_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "SUPABASE_DB_URL", "GEMINI_NICHE_MODEL",
          "GEMINI_VIDEO_MODEL", "GEMINI_SCRIPT_MODEL", "GEMINI_JUDGE_MODEL",
          "NICHE", "NICHE_CITY", "MAX_RESULTS_PER_RUN",
          "USE_SCRIPT_JUDGE", "USE_EMBED_DEDUP", "USE_QUERY_PLANNER"):
    try:
        if k in st.secrets:
            os.environ[k] = str(st.secrets[k])
    except Exception:
        pass

from app.config import Config  # noqa: E402

st.set_page_config(page_title="Máquina de referentes — GIMNASIOS", layout="wide")
st.title("🏋️ Máquina de referentes virales — Gimnasios (YouTube Shorts)")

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


def fetch_referentes(store):
    with store._conn.cursor() as cur:
        cur.execute(
            """SELECT url, account, published_at, views, likes, title,
                      summary, analysis, script, created_at, platform
               FROM referentes ORDER BY created_at DESC"""
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def fetch_runs(store):
    with store._conn.cursor() as cur:
        cur.execute(
            """SELECT run_id, started_at, finished_at, candidates, passed_viral,
                      passed_niche, new_saved, duplicates_skipped, errors
               FROM runs ORDER BY run_id DESC LIMIT 50"""
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def _txt(v) -> str:
    """Valor de formato legible en una celda (dict/list -> texto)."""
    if isinstance(v, dict):
        return ", ".join(f"{k}: {x}" for k, x in v.items())
    if isinstance(v, list):
        return ", ".join(map(str, v))
    return "" if v is None else str(v)


store = get_store()

# ---- Acciones ----
col_a, col_b = st.columns([1, 4])
with col_a:
    if st.button("▶️ Correr ahora", type="primary"):
        with st.spinner("Corriendo el pipeline… (puede tardar unos minutos)"):
            from app.factory import build_pipeline
            pipe, s2 = build_pipeline(cfg)
            try:
                stats = pipe.run()
            finally:
                s2.close()
        st.success(
            f"Corrida {stats.run_id}: {stats.new_saved} nuevos, "
            f"{stats.duplicates_skipped} duplicados saltados, {stats.errors} errores."
        )

refs = fetch_referentes(store)
runs = fetch_runs(store)

# ---- Métricas ----
m1, m2, m3 = st.columns(3)
m1.metric("Referentes guardados", len(refs))
m2.metric("Corridas", len(runs))
m3.metric(
    "Flags idea-5 activos",
    ", ".join(
        f for f, on in [
            ("script_judge", cfg.use_script_judge),
            ("embed_dedup", cfg.use_embed_dedup),
            ("query_planner", cfg.use_query_planner),
        ] if on
    ) or "ninguno",
)

st.subheader("Referentes")
if not refs:
    st.info("Aún no hay referentes. Pulsa «Correr ahora».")
for r in refs:
    with st.expander(f"{r['title']}  ·  {r['views'] or 0:,} vistas · {r['likes'] or 0:,} likes · @{r['account']}"):
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Cuenta:** {r['account']}  \n**Fecha:** {r['published_at']}  \n[Ver en YouTube]({r['url']})")
            vid = r["url"].split("v=")[-1]
            st.video(f"https://www.youtube.com/watch?v={vid}")
            st.markdown("**Resumen**")
            st.write(r["summary"])
            analysis = r["analysis"] if isinstance(r["analysis"], dict) else json.loads(r["analysis"] or "{}")
            st.markdown("**Estructura original**")
            st.json(analysis, expanded=False)
        with right:
            script = r["script"] if isinstance(r["script"], dict) else json.loads(r["script"] or "{}")
            fo, fg = analysis.get("formato") or {}, script.get("formato") or {}
            if fo:
                st.markdown("**Formato: original → guion**")
                st.table([
                    {"": k, "original": _txt(fo.get(k)), "guion": _txt(fg.get(k))}
                    for k in ("tipo_visual", "hay_persona_hablando", "audio")
                ] + [{"": k, "original": _txt(fo.get(k)), "guion": ""}
                     for k in ("ritmo_cortes", "cortes_por_10s", "musica_ritmo", "musica_tipo",
                               "estilo_texto_pantalla", "elementos_visuales_clave")])
            rasgos = analysis.get("rasgos") or {}
            if rasgos:
                st.markdown("**Rasgos del original**")
                st.table([{"rasgo": k, "valor": _txt(v)} for k, v in rasgos.items()])
            adapt = script.get("adaptacion_formato") or {}
            if adapt:
                st.markdown(
                    "**Adaptación de formato**  \n"
                    f"- Se mantiene: {adapt.get('se_mantiene', '')}  \n"
                    f"- Cambia: {adapt.get('cambia', '')}  \n"
                    f"- Por qué: {adapt.get('por_que', '')}"
                )
            st.markdown("**Guion para el gimnasio (Bogotá)**")
            st.json(script, expanded=True)

st.subheader("Historial de corridas")
if runs:
    st.dataframe(runs, width="stretch")
else:
    st.info("Sin corridas todavía.")
