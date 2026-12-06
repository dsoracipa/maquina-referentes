"""Pasos con IA (Gemini): juez de nicho, análisis de video, guionista y juez de guion.

Todos reciben un `client` con la interfaz de GeminiClient (o un mock).
Todos degradan con elegancia: ante un fallo del modelo devuelven un
resultado seguro en vez de romper la corrida.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from .models import Candidate, VideoAnalysis, Script

log = logging.getLogger(__name__)


def _extract_json(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start = text.find(open_c)
        end = text.rfind(close_c)
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]
    return text


def _load_json(text: str) -> dict:
    try:
        return json.loads(_extract_json(text))
    except Exception:
        return {}


class GeminiNicheJudge:
    """Decide si el referente es adaptable a un negocio del nicho."""

    def __init__(self, client, model: str, niche: str = "gimnasios", city: str = "Bogotá") -> None:
        self.client = client
        self.model = model
        self.niche = niche
        self.city = city

    def is_adaptable(self, c: Candidate, analysis: Optional[VideoAnalysis]) -> tuple[bool, str]:
        contexto = f"Título: {c.title}\n"
        if analysis and analysis.summary:
            contexto += f"Resumen: {analysis.summary}\n"
        prompt = (
            f"Eres editor de contenido de una cadena de {self.niche} en {self.city}. "
            "Decide si este video viral se puede ADAPTAR como referente para promocionar "
            f"un negocio del nicho ({self.niche}).\n\n"
            f"{contexto}\n"
            'Responde SOLO JSON: {"adaptable": true|false, "razon": "una frase"}'
        )
        try:
            data = _load_json(self.client.generate_text(self.model, prompt, json_mode=True))
            ok = bool(data.get("adaptable", False))
            return ok, str(data.get("razon", ""))
        except Exception as e:  # noqa: BLE001
            log.warning("niche judge falló: %s", e)
            # Fallo del juez: no descartamos por un error técnico.
            return True, f"juez no disponible ({e})"


class GeminiVideoAnalyzer:
    """Pasa la URL de YouTube a Gemini y extrae la estructura del video."""

    def __init__(self, client, model: str) -> None:
        self.client = client
        self.model = model

    def analyze(self, c: Candidate) -> VideoAnalysis:
        prompt = (
            "Analiza este video corto (YouTube Short) y devuelve SOLO JSON con esta forma:\n"
            "{\n"
            '  "summary": "de qué trata (2-3 frases, español)",\n'
            '  "transcript": "transcripción si es posible, si no cadena vacía",\n'
            '  "hook": "el gancho de los primeros 3 segundos",\n'
            '  "beats": [{"timestamp": "0:00", "description": "qué pasa"}],\n'
            '  "on_screen_text": ["textos que aparecen en pantalla"],\n'
            '  "cta": "llamado a la acción final",\n'
            '  "why_it_worked": ["razón 1", "razón 2", "razón 3"]\n'
            "}"
        )
        try:
            raw = self.client.generate_from_youtube(self.model, c.url, prompt, json_mode=True)
            data = _load_json(raw)
            return VideoAnalysis(
                summary=str(data.get("summary", "")),
                transcript=str(data.get("transcript", "")),
                hook=str(data.get("hook", "")),
                beats=list(data.get("beats", []) or []),
                on_screen_text=list(data.get("on_screen_text", []) or []),
                cta=str(data.get("cta", "")),
                why_it_worked=list(data.get("why_it_worked", []) or []),
            )
        except Exception as e:  # noqa: BLE001
            log.warning("video analyzer falló para %s: %s", c.video_id, e)
            return VideoAnalysis(summary=f"(análisis no disponible: {e})")


class GeminiScriptWriter:
    """Escribe un guion de 30-60s para el negocio del nicho, fiel al original."""

    def __init__(self, client, model: str, niche: str = "gimnasios", city: str = "Bogotá") -> None:
        self.client = client
        self.model = model
        self.niche = niche
        self.city = city

    def write(self, c: Candidate, analysis: VideoAnalysis) -> Script:
        base = {
            "hook": analysis.hook,
            "beats": analysis.beats,
            "on_screen_text": analysis.on_screen_text,
            "cta": analysis.cta,
            "summary": analysis.summary,
        }
        prompt = (
            f"Eres guionista para un {self.niche} en {self.city}. Toma la estructura de este "
            "video viral y escribe un guion NUEVO de 30 a 60 segundos para ese negocio, "
            "siguiendo el mismo esqueleto beat por beat (gancho, desarrollo, CTA), con tomas "
            "y texto en pantalla. En español, listo para grabar.\n\n"
            f"ESTRUCTURA ORIGINAL:\n{json.dumps(base, ensure_ascii=False)}\n\n"
            "Devuelve SOLO JSON:\n"
            "{\n"
            '  "hook": "primeros 3s",\n'
            '  "desarrollo": [{"beat": "nombre", "texto": "lo que se dice", "toma": "plano/encuadre", "texto_en_pantalla": "overlay"}],\n'
            '  "cta": "cierre con llamado a la acción",\n'
            '  "duracion_estimada_seg": 45,\n'
            '  "notas": "indicaciones de grabación"\n'
            "}"
        )
        try:
            data = _load_json(self.client.generate_text(self.model, prompt, json_mode=True))
            return Script(
                hook=str(data.get("hook", "")),
                desarrollo=list(data.get("desarrollo", []) or []),
                cta=str(data.get("cta", "")),
                duracion_estimada_seg=data.get("duracion_estimada_seg"),
                notas=str(data.get("notas", "")),
            )
        except Exception as e:  # noqa: BLE001
            log.warning("script writer falló para %s: %s", c.video_id, e)
            return Script(hook="", notas=f"(guion no disponible: {e})")


class GeminiScriptJudge:
    """Idea-5: puntúa el guion 0-10 y da comentario para reescritura."""

    def __init__(self, client, model: str) -> None:
        self.client = client
        self.model = model

    def score(self, c: Candidate, analysis: VideoAnalysis, script: Script) -> tuple[int, str]:
        prompt = (
            "Evalúa este guion de gimnasio para grabar un Short. Puntúa 0-10 según: "
            "claridad, fidelidad al referente, utilidad para el nicho y gancho.\n\n"
            f"REFERENTE: {json.dumps({'hook': analysis.hook, 'summary': analysis.summary}, ensure_ascii=False)}\n"
            f"GUION: {json.dumps(script.to_dict(), ensure_ascii=False)}\n\n"
            'Devuelve SOLO JSON: {"score": 0-10, "comentario": "qué mejorar"}'
        )
        try:
            data = _load_json(self.client.generate_text(self.model, prompt, json_mode=True))
            return int(data.get("score", 0)), str(data.get("comentario", ""))
        except Exception as e:  # noqa: BLE001
            log.warning("script judge falló: %s", e)
            return 10, f"juez no disponible ({e})"  # no bloquea: conserva el guion original
