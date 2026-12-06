"""Vocabulario controlado de los rasgos de un video.

Cada campo tiene valores fijos para poder comparar videos con SQL, por ejemplo:
    SELECT analysis->'rasgos'->>'tipo_gancho' AS gancho, count(*)
    FROM referentes GROUP BY 1;
Un valor que no está en la lista se guarda como "otro" y el texto original va
en "<campo>_detalle".
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

# Formato: cómo se ve y cómo se oye (analysis.formato y script.formato)
FORMATO: dict[str, tuple[str, ...]] = {
    "tipo_visual": ("animacion_3d", "animacion_2d", "persona_a_camara", "demostracion", "b_roll",
                    "grabacion_de_pantalla", "mixto", "otro"),
    "audio": ("voz_en_off", "voz_a_camara", "dialogo", "solo_musica", "sin_voz", "asmr", "otro"),
    "ritmo_cortes": ("lento", "medio", "rapido", "otro"),
    "musica_ritmo": ("ninguna", "lento", "medio", "rapido", "otro"),
    "estilo_texto_pantalla": ("ninguno", "subtitulos", "titulos_grandes", "subtitulos_y_titulos", "otro"),
}
# Lista de valores (puede tener varios)
ELEMENTOS_VISUALES = ("flechas", "camara_lenta", "pantalla_dividida", "contador", "x_y_check", "zoom",
                      "graficos_anatomicos", "antes_despues", "emojis_stickers", "efectos_de_sonido", "otro")

# Rasgos de contenido (analysis.rasgos)
RASGOS: dict[str, tuple[str, ...]] = {
    "tipo_gancho": ("pregunta", "error_comun", "lista_numerada", "antes_despues", "pov", "mito_vs_realidad",
                    "reto", "tutorial", "humor", "otro"),
    "estructura": ("lista", "historia", "demostracion", "comparacion", "otro"),
    "tipo_cta": ("seguir", "comentar", "guardar", "compartir", "visitar", "ninguno", "otro"),
    "tono": ("educativo", "motivacional", "humor", "polemico", "inspiracional", "otro"),
    "tema": ("tecnica_ejercicio", "rutina", "errores", "nutricion", "suplementos", "motivacion",
             "transformacion", "humor_gym", "estilo_de_vida", "otro"),
    "zona_corporal": ("pierna", "gluteo", "espalda", "pecho", "brazo", "hombro", "abdomen",
                      "cuerpo_completo", "ninguna", "otro"),
}


def slug(v: Any) -> str:
    """'Animación 3D' -> 'animacion_3d'."""
    s = unicodedata.normalize("NFKD", str(v or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def enum(campo: str, valor: Any, opciones: tuple[str, ...], detalle: Any = "") -> dict[str, str]:
    """Valida un valor; si no está en la lista: 'otro' + detalle con el texto original."""
    v = slug(valor)
    if v in opciones and v != "otro":
        return {campo: v}
    return {campo: "otro", f"{campo}_detalle": str(detalle or (valor if v not in ("", "otro") else ""))}


# Pedazos de texto -> elemento visual (el modelo no siempre usa el valor exacto).
_ALIAS_ELEMENTOS = {
    "flecha": "flechas", "lenta": "camara_lenta", "slow": "camara_lenta", "dividida": "pantalla_dividida",
    "split": "pantalla_dividida", "contador": "contador", "numer": "contador", "check": "x_y_check",
    "x_roja": "x_y_check", "zoom": "zoom", "anatom": "graficos_anatomicos", "diagrama": "graficos_anatomicos",
    "musculo": "graficos_anatomicos", "antes": "antes_despues", "emoji": "emojis_stickers",
    "sticker": "emojis_stickers", "sonido": "efectos_de_sonido",
}


def booleano(valor: Any) -> bool | None:
    if isinstance(valor, bool):
        return valor
    v = slug(valor)
    if v in ("true", "si", "yes", "1"):
        return True
    if v in ("false", "no", "0"):
        return False
    return None


def normalizar_formato(d: dict | None) -> dict[str, Any]:
    """Formato con valores fijos. Acepta también las claves viejas (musica={ritmo}, ritmo_de_cortes)."""
    if not isinstance(d, dict) or not d:
        return {}  # sin formato: las reglas que comparan formato no aplican
    out: dict[str, Any] = {}
    for campo in ("tipo_visual", "audio", "ritmo_cortes", "estilo_texto_pantalla"):
        out.update(enum(campo, d.get(campo), FORMATO[campo], d.get(f"{campo}_detalle")))
    musica = d.get("musica") if isinstance(d.get("musica"), dict) else {}
    out.update(enum("musica_ritmo", d.get("musica_ritmo", musica.get("ritmo")), FORMATO["musica_ritmo"]))
    out["musica_tipo"] = str(d.get("musica_tipo", musica.get("tipo", "")) or "")
    out["hay_persona_hablando"] = booleano(d.get("hay_persona_hablando"))
    try:
        out["cortes_por_10s"] = float(d.get("cortes_por_10s", d.get("ritmo_de_cortes")))
    except (TypeError, ValueError):
        out["cortes_por_10s"] = None
    elementos, otros = [], []
    for e in d.get("elementos_visuales_clave") or []:
        s = slug(e)
        hit = s if s in ELEMENTOS_VISUALES and s != "otro" else next(
            (op for k, op in _ALIAS_ELEMENTOS.items() if k in s), None)
        if hit:
            elementos.append(hit)
        else:
            otros.append(str(e))
    if otros:
        elementos.append("otro")
        out["elementos_visuales_detalle"] = ", ".join(otros)
    out["elementos_visuales_clave"] = sorted(set(elementos))
    out["descripcion"] = str(d.get("descripcion", "") or "")
    return out


def normalizar_formato_guion(d: dict | None) -> dict[str, Any]:
    """Formato del guion: solo lo que se compara con el original."""
    if not isinstance(d, dict) or not d:
        return {}
    out: dict[str, Any] = {}
    for campo in ("tipo_visual", "audio"):
        out.update(enum(campo, d.get(campo), FORMATO[campo], d.get(f"{campo}_detalle")))
    out["hay_persona_hablando"] = booleano(d.get("hay_persona_hablando"))
    return out


def normalizar_rasgos(d: dict | None) -> dict[str, Any]:
    if not isinstance(d, dict) or not d:
        return {}
    out: dict[str, Any] = {}
    for campo, opciones in RASGOS.items():
        out.update(enum(campo, d.get(campo), opciones, d.get(f"{campo}_detalle")))
    return out


def opciones_prompt(vocab: dict[str, tuple[str, ...]]) -> str:
    """Líneas del esquema JSON con los valores permitidos de cada campo."""
    return "\n".join(f'    "{k}": "uno de {"|".join(v)}",' for k, v in vocab.items())
