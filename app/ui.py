"""Ayudas puras del dashboard: formato de números y fechas, HTML escapado, chips,
filtros, orden, KPIs y el guion como texto. Sin Streamlit, para poder probarlas.

Todo texto que viene de la base (títulos, cuentas, resúmenes) pasa por `esc` antes de
entrar a un bloque HTML.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterable, Optional

BOGOTA = timezone(timedelta(hours=-5))  # sin horario de verano
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
SIN_DATO = "(sin dato)"
VACIO = "—"

SORTS: dict[str, str] = {
    "Vistas": "views", "Likes": "likes", "x canal (formato vs audiencia)": "x_canal",
    "Vistas por día": "views_per_day", "Más recientes (publicación)": "published_at",
    "Más nuevos en la base": "created_at",
}

# Color de cada familia de chips: (fondo, texto). Texto oscuro sobre fondo claro: contraste > 7:1.
CHIP_COLORS = {
    "formato": ("#dbeafe", "#1e3a8a"), "gancho": ("#fef3c7", "#78350f"), "tono": ("#fce7f3", "#831843"),
    "tema": ("#dcfce7", "#14532d"), "estructura": ("#ede9fe", "#4c1d95"), "cta": ("#e0f2fe", "#0c4a6e"),
    "zona": ("#ffedd5", "#7c2d12"), "elemento": ("#f1f5f9", "#1e293b"), "grupo": ("#e2e8f0", "#0f172a"),
}


def esc(v: Any) -> str:
    return html.escape("" if v is None else str(v), quote=True)


# ---------- números y fechas ----------
def fmt_num(n: Any) -> str:
    """1_384_125 -> '1.4M'; 50_800 -> '50.8K'; 950 -> '950'. None -> '—'."""
    if n is None or isinstance(n, bool):
        return VACIO
    try:
        x = float(n)
    except (TypeError, ValueError):
        return VACIO
    if x != x:  # NaN
        return VACIO
    sign, x = ("-" if x < 0 else ""), abs(x)
    if x < 1000:
        return f"{sign}{x:.0f}"
    for div, suf in ((1e3, "K"), (1e6, "M"), (1e9, "B")):
        v = round(x / div, 1)
        if v >= 1000 and suf != "B":   # 999_960 -> '1M', no '1000K'
            continue
        return f"{sign}{v:.1f}".removesuffix(".0") + suf
    return f"{sign}{x:.0f}"

def fmt_pct(x: Any, digits: int = 1) -> str:
    try:
        return VACIO if x is None or x != x else f"{float(x) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return VACIO


def fmt_x(x: Any) -> str:
    """Veces: 3.66 -> '3.7×'; 118.5 -> '119×'."""
    try:
        if x is None or x != x:
            return VACIO
        x = float(x)
    except (TypeError, ValueError):
        return VACIO
    return f"{x:.1f}×" if x < 100 else f"{x:.0f}×"


def _dt(v: Any) -> Optional[datetime]:
    """Fecha con zona, o None si no hay dato válido (None, NaN, NaT, texto vacío o basura).

    pd.NaT es una subclase de datetime que no soporta astimezone/replace, y NaN != NaN.
    """
    if v is None or v != v:
        return None
    if isinstance(v, datetime):
        dt = v
    else:
        try:
            dt = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    try:
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _bogota(v: Any) -> Optional[datetime]:
    dt = _dt(v)
    if dt is None:
        return None
    try:
        return dt.astimezone(BOGOTA)
    except (ValueError, OverflowError, OSError):
        return None


def fmt_date(v: Any, vacio: str = VACIO) -> str:
    """'05 may 2025' (hora de Bogotá)."""
    dt = _bogota(v)
    if dt is None:
        return vacio
    return f"{dt.day:02d} {MESES[dt.month - 1]} {dt.year}"


def fmt_datetime(v: Any, vacio: str = VACIO) -> str:
    """'05 may 2025 14:30' (hora de Bogotá). Sin dato válido devuelve `vacio`."""
    dt = _bogota(v)
    if dt is None:
        return vacio
    return f"{dt.day:02d} {MESES[dt.month - 1]} {dt.year} {dt:%H:%M}"


def fmt_secs(s: Any) -> str:
    try:
        return f"{int(round(float(s)))} s"
    except (TypeError, ValueError):
        return VACIO


# ---------- video ----------
_ID_RE = re.compile(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{6,})")


def video_id_from_url(url: Any) -> str:
    m = _ID_RE.search(str(url or ""))
    return m.group(1) if m else ""


def thumb_url(video_id: str) -> str:
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg" if video_id else ""


def as_dict(v: Any) -> dict:
    if isinstance(v, dict):
        return v
    if isinstance(v, str) and v.strip():
        try:
            d = json.loads(v)
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}
    return {}


def prepare_row(r: dict) -> dict:
    """Fila lista para el dashboard: JSON ya convertido y campos derivados."""
    out = dict(r)
    out["_a"], out["_s"] = as_dict(r.get("analysis")), as_dict(r.get("script"))
    out["_vid"] = r.get("video_id") or video_id_from_url(r.get("url"))
    return out


def trait(r: dict, campo: str) -> str:
    """Valor de un rasgo/formato para filtrar; sin dato -> SIN_DATO."""
    a = r.get("_a") or {}
    for obj in ("rasgos", "formato"):
        v = as_dict(a.get(obj)).get(campo)
        if isinstance(v, str) and v:
            return v
    return SIN_DATO


FILTROS = {  # clave del filtro -> (campo, etiqueta)
    "gancho": ("tipo_gancho", "Gancho"), "visual": ("tipo_visual", "Formato visual"), "audio": ("audio", "Audio"),
    "tono": ("tono", "Tono"), "tema": ("tema", "Tema"),
}


def option_values(rows: Iterable[dict], campo: str) -> list[str]:
    """Valores presentes, de más a menos frecuentes (para las listas del filtro)."""
    cnt: dict[str, int] = {}
    for r in rows:
        v = trait(r, campo)
        cnt[v] = cnt.get(v, 0) + 1
    return [k for k, _ in sorted(cnt.items(), key=lambda kv: (kv[0] == SIN_DATO, -kv[1], kv[0]))]


def norm(s: Any) -> str:
    t = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t).strip()


def _haystack(r: dict) -> str:
    a = r.get("_a") or {}
    return norm(" ".join(str(x or "") for x in (r.get("title"), r.get("account"), r.get("summary"),
                                                 r.get("transcript"), a.get("hook"))))


def filter_rows(rows: list[dict], *, selected: Optional[dict[str, Iterable[str]]] = None,
                views_range: Optional[tuple[int, int]] = None, run_ids: Iterable[int] = (),
                query: str = "") -> list[dict]:
    """Filtros del sidebar. Una lista vacía significa 'todos'. La búsqueda ignora acentos y mayúsculas
    y exige todas las palabras."""
    selected = selected or {}
    runs = set(run_ids)
    words = norm(query).split()
    out = []
    for r in rows:
        if any(vals and trait(r, FILTROS[k][0]) not in set(vals) for k, vals in selected.items()):
            continue
        if views_range is not None:
            v = r.get("views")
            if v is None or not (views_range[0] <= v <= views_range[1]):
                continue
        if runs and r.get("run_id") not in runs:
            continue
        if words:
            hay = _haystack(r)
            if not all(w in hay for w in words):
                continue
        out.append(r)
    return out


def sort_rows(rows: list[dict], key: str) -> list[dict]:
    """Orden descendente por la clave; los que no tienen el dato van al final (en su orden)."""
    def num(v):
        return v.timestamp() if isinstance(v, datetime) else float(v)

    con = [r for r in rows if r.get(key) is not None]
    sin = [r for r in rows if r.get(key) is None]
    return sorted(con, key=lambda r: num(r[key]), reverse=True) + sin

def kpis(refs: list[dict], runs: list[dict], duplicates_in_db: int) -> dict[str, Any]:
    views = [r["views"] for r in refs if r.get("views") is not None]
    likes = [r["likes"] for r in refs if r.get("likes") is not None]
    last = max((r["started_at"] for r in runs if r.get("started_at")), default=None)
    return {
        "referentes": len(refs), "corridas": len(runs), "ultima_corrida": last,
        "duplicados_en_db": duplicates_in_db,
        "duplicados_saltados": sum(r.get("duplicates_skipped") or 0 for r in runs),
        "min_views": min(views) if views else None, "min_likes": min(likes) if likes else None,
    }


# ---------- HTML ----------
def chip(texto: str, familia: str = "elemento") -> str:
    bg, fg = CHIP_COLORS.get(familia, CHIP_COLORS["elemento"])
    return f'<span class="rm-chip" style="background:{bg};color:{fg}">{esc(str(texto).replace("_", " "))}</span>'


def chips_html(analysis: dict, grupo: str = "") -> str:
    """Formato y rasgos del original como chips de colores."""
    a = as_dict(analysis)
    f, r = as_dict(a.get("formato")), as_dict(a.get("rasgos"))
    parts: list[str] = []

    def add(src: dict, campo: str, familia: str, prefijo: str = ""):
        v = src.get(campo)
        if isinstance(v, str) and v:
            parts.append(chip(f"{prefijo}{v}", familia))

    add(f, "tipo_visual", "formato"); add(f, "audio", "formato")
    if f.get("hay_persona_hablando") is True:
        parts.append(chip("habla a cámara", "formato"))
    elif f.get("hay_persona_hablando") is False:
        parts.append(chip("nadie habla", "formato"))
    add(f, "ritmo_cortes", "formato", "cortes ")
    add(r, "tipo_gancho", "gancho", "gancho: "); add(r, "estructura", "estructura")
    add(r, "tono", "tono"); add(r, "tema", "tema"); add(r, "tipo_cta", "cta", "CTA: "); add(r, "zona_corporal", "zona")
    for e in f.get("elementos_visuales_clave") or []:
        if isinstance(e, str) and e != "otro":
            parts.append(chip(e, "elemento"))
    if grupo:
        parts.append(chip(f"grupo: {grupo}", "grupo"))
    return '<div class="rm-chips">' + "".join(parts) + "</div>" if parts else ""


def beat_timeline_html(beats: list, *, tiempo_key: str) -> str:
    """Línea de tiempo de beats: tiempo/numero, qué se ve, qué se oye, texto en pantalla, duración."""
    items = []
    for i, b in enumerate(beats or [], 1):
        if not isinstance(b, dict):
            continue
        etiqueta = b.get(tiempo_key) or f"Beat {i}"
        if tiempo_key == "beat" and isinstance(etiqueta, str) and etiqueta.startswith("beat_"):
            etiqueta = f"Beat {etiqueta[5:]}"
        dur = f'<span class="rm-dur">{esc(fmt_secs(b["duracion_seg"]))}</span>' if b.get("duracion_seg") is not None else ""
        rows = "".join(
            f'<div class="rm-bl"><b>{lbl}</b> {esc(b.get(k))}</div>'
            for k, lbl in (("lo_que_se_ve", "Se ve:"), ("lo_que_se_oye", "Se oye:"), ("texto_en_pantalla", "En pantalla:"))
            if b.get(k))
        items.append(f'<li><div class="rm-bh"><span class="rm-bt">{esc(etiqueta)}</span>{dur}</div>{rows}</li>')
    return f'<ol class="rm-timeline">{"".join(items)}</ol>' if items else ""


def script_markdown(r: dict) -> str:
    """El guion como texto para copiar o descargar (.md)."""
    s = r.get("_s") or as_dict(r.get("script"))
    lines = [f"# Guion — {r.get('title') or ''}".strip(),
             f"_Referente: {r.get('url') or ''} (@{r.get('account') or ''})_", ""]
    if s.get("hook"):
        lines += ["## Gancho", str(s["hook"]), ""]
    desarrollo = s.get("desarrollo") or []
    if desarrollo:
        lines.append("## Desarrollo")
        for i, b in enumerate(desarrollo, 1):
            if not isinstance(b, dict):
                continue
            dur = f" ({fmt_secs(b['duracion_seg'])})" if b.get("duracion_seg") is not None else ""
            lines.append(f"{i}.{dur}")
            for k, lbl in (("lo_que_se_ve", "Se ve"), ("lo_que_se_oye", "Se oye"), ("texto_en_pantalla", "En pantalla")):
                if b.get(k):
                    lines.append(f"   - {lbl}: {b[k]}")
        lines.append("")
    if s.get("cta"):
        lines += ["## CTA", str(s["cta"]), ""]
    ad = as_dict(s.get("adaptacion_formato"))
    if ad:
        lines += ["## Adaptación de formato",
                  f"- Se mantiene: {ad.get('se_mantiene', '')}", f"- Cambia: {ad.get('cambia', '')}",
                  f"- Por qué: {ad.get('por_que', '')}", ""]
    if s.get("notas"):
        lines += ["## Notas", str(s["notas"]), ""]
    if s.get("duracion_estimada_seg") is not None:
        lines.append(f"Duración estimada: {fmt_secs(s['duracion_estimada_seg'])}")
    return "\n".join(lines).rstrip() + "\n"


def safe_filename(title: Any, video_id: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", norm(title)).strip("-")[:40] or "guion"
    return f"guion-{base}-{video_id}.md"
