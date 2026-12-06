"""Pasos con IA (Gemini): juez de nicho, análisis de video, guionista y juez de guion.

Todos reciben un `client` con la interfaz de GeminiClient (o un mock).
Todos degradan con elegancia: ante un fallo del modelo devuelven un
resultado seguro en vez de romper la corrida.
"""
from __future__ import annotations

import json
import logging
import re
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
        # Un fallo del modelo se propaga: el pipeline lo cuenta como error y no
        # guarda el video (se reintenta en la próxima corrida).
        data = _load_json(self.client.generate_text(self.model, prompt, json_mode=True))
        if "adaptable" not in data:
            raise ValueError("juez de nicho sin respuesta válida")
        return bool(data["adaptable"]), str(data.get("razon", ""))


TIPOS_VISUALES = ("animacion_3d", "animacion_2d", "persona_a_camara", "b_roll",
                  "grabacion_de_pantalla", "mixto", "otro")
TIPOS_AUDIO = ("voz_en_off", "voz_a_camara", "dialogo", "solo_musica", "sin_voz", "asmr", "otro")

FORMATO_SCHEMA = (
    '  "formato": {\n'
    f'    "tipo_visual": "uno de {"|".join(TIPOS_VISUALES)}",\n'
    '    "hay_persona_hablando": true|false,  // ¿alguien habla EN pantalla (a cámara o en diálogo)? Una voz en off NO cuenta\n'
    f'    "audio": "uno de {"|".join(TIPOS_AUDIO)}",\n'
    '    "musica": {"tipo": "género o ninguna", "ritmo": "lento|medio|rápido"},\n'
    '    "ritmo_de_cortes": 0,  // cortes aproximados cada 10 segundos\n'
    '    "estilo_texto_pantalla": "subtítulos palabra a palabra, títulos grandes, ninguno...",\n'
    '    "elementos_visuales_clave": ["flechas", "cámara lenta", "pantalla dividida", "contador 1-5", "X roja / check verde"...],\n'
    '    "descripcion": "una frase: cómo se VE y cómo se OYE el video"\n'
    "  },\n"
)


def _norm(v) -> str:
    return str(v or "").strip().lower()


class GeminiVideoAnalyzer:
    """Pasa la URL de YouTube a Gemini y extrae la estructura y el FORMATO del video."""

    def __init__(self, client, model: str) -> None:
        self.client = client
        self.model = model

    def analyze(self, c: Candidate) -> VideoAnalysis:
        prompt = (
            "Analiza este video corto (YouTube Short): mira los cuadros Y escucha el audio. "
            "Separa siempre lo que se VE de lo que se OYE. Devuelve SOLO JSON con esta forma:\n"
            "{\n"
            '  "summary": "de qué trata (2-3 frases, español)",\n'
            '  "transcript": "transcripción de lo que se dice, si no hay voz cadena vacía",\n'
            '  "hook": "el gancho de los primeros 3 segundos",\n'
            + FORMATO_SCHEMA +
            '  "beats": [{"timestamp": "0:00", "duracion_seg": 3, "lo_que_se_ve": "imagen exacta en pantalla", '
            '"lo_que_se_oye": "voz/música/efecto", "texto_en_pantalla": "overlay o vacío"}],\n'
            '  "on_screen_text": ["textos que aparecen en pantalla"],\n'
            '  "cta": "llamado a la acción final",\n'
            '  "why_it_worked": ["razón 1", "razón 2", "razón 3"]  // incluye lo VISUAL, no solo lo que se dice\n'
            "}"
        )
        raw = self.client.generate_from_youtube(self.model, c.url, prompt, json_mode=True)
        data = _load_json(raw)
        if not str(data.get("summary", "")).strip():
            raise ValueError(f"análisis vacío para {c.video_id}")
        formato = data.get("formato") if isinstance(data.get("formato"), dict) else {}
        return VideoAnalysis(
            summary=str(data.get("summary", "")),
            transcript=str(data.get("transcript", "")),
            hook=str(data.get("hook", "")),
            beats=list(data.get("beats", []) or []),
            on_screen_text=list(data.get("on_screen_text", []) or []),
            cta=str(data.get("cta", "")),
            why_it_worked=list(data.get("why_it_worked", []) or []),
            formato=formato,
        )


# shortcut: detecta "persona hablando a cámara" por frases en español; si el
# modelo usa otra redacción se escapa (el juez de guion es la segunda red).
_A_CAMARA_RE = re.compile(
    r"(habl\w*|dic\w*|explic\w*|cuent\w*|voz)\s+(\w+\s+){0,3}?(a|hacia|frente a)\s+(la\s+)?c[aá]mara",
    re.IGNORECASE,
)


def inventa_persona_hablando(analysis: VideoAnalysis, script: Script) -> bool:
    """True si el original NO tiene a nadie hablando en pantalla y el guion lo inventa."""
    if analysis.formato.get("hay_persona_hablando") is not False:
        return False  # el original sí tiene persona hablando, o no sabemos (análisis viejo)
    if script.formato.get("hay_persona_hablando") is True:
        return True
    textos = [script.notas] + [
        f"{b.get('lo_que_se_ve', '')} {b.get('toma', '')} {b.get('lo_que_se_oye', '')}"
        for b in script.desarrollo if isinstance(b, dict)
    ]
    for t in textos:
        for m in _A_CAMARA_RE.finditer(t or ""):
            antes = t[: m.start()].lower().split()[-2:]
            if not {"no", "nadie", "sin", "ni", "nunca"} & set(antes):
                return True
    return False


# Tipos visuales que un gimnasio con celular y apps gratis no puede producir.
NO_FACTIBLES = ("animacion_3d",)


def formato_no_factible(script: Script) -> bool:
    return _norm(script.formato.get("tipo_visual")) in NO_FACTIBLES


def cambia_formato_sin_explicar(analysis: VideoAnalysis, script: Script) -> bool:
    """True si el guion usa otro tipo visual o de audio y no lo justifica en adaptacion_formato."""
    orig, nuevo = analysis.formato, script.formato
    if not orig:
        return False  # análisis viejo sin formato: no hay con qué comparar
    cambia = any(
        _norm(orig.get(k)) and _norm(nuevo.get(k)) != _norm(orig.get(k))
        for k in ("tipo_visual", "audio")
    )
    if not cambia:
        return False
    a = script.adaptacion_formato or {}
    explicado = _norm(a.get("por_que")) and _norm(a.get("cambia")) not in ("", "nada", "ninguno")
    return not explicado


class GeminiScriptWriter:
    """Escribe un guion de 30-60s para el negocio del nicho, fiel al original."""

    def __init__(self, client, model: str, niche: str = "gimnasios", city: str = "Bogotá",
                 with_video: bool = True) -> None:
        self.client = client
        self.model = model
        self.niche = niche
        self.city = city
        self.with_video = with_video  # True: el guionista también mira el video original

    def _prompt(self, analysis: VideoAnalysis, feedback: str) -> str:
        sin_persona = analysis.formato.get("hay_persona_hablando") is False
        tipo = _norm(analysis.formato.get("tipo_visual"))
        no_factible = (f"EL ORIGINAL ES {tipo}: tu formato.tipo_visual NO puede ser {tipo}; elige la versión "
                       "posible más cercana y explícala en adaptacion_formato.\n") if tipo in NO_FACTIBLES else ""
        return (
            f"Eres guionista para un {self.niche} en {self.city}. Escribe un guion NUEVO de 30 a 60 "
            "segundos para ese negocio que copie este video viral en ESTRUCTURA y en FORMATO: "
            "lo que la gente VE es lo que da los likes, no solo lo que se dice.\n\n"
            "REGLAS:\n"
            "0. Palabras NUEVAS, con la voz del gimnasio: no copies la transcripción ni los textos en pantalla "
            f"del original. El CTA invita a ese {self.niche} en {self.city}, nunca a un canal de YouTube.\n"
            "1. Mantén el formato visual y de audio del original (tipo_visual, audio, música, ritmo de cortes, "
            "estilo de texto en pantalla, elementos visuales clave) y el mismo número de puntos y beats.\n"
            f"2. El {self.niche} tiene: celular, entrenadores y socios reales, su sede, y apps gratis de edición "
            "(CapCut) y de animación sencilla. NO tiene animador 3D ni estudio, así que una animación 3D NO se "
            "puede hacer tal cual. Si el original no se puede hacer con eso, propone la versión posible más "
            "cercana (animación 2D sencilla en una app gratis grabada de pantalla, o un entrenador real con "
            "flechas y cámara lenta encima y SOLO voz en off), pon en formato.tipo_visual el tipo que de verdad "
            "se va a grabar, y dilo en adaptacion_formato: qué se mantiene, qué cambia y por qué. 'cambia' es "
            "'nada' solo si el guion se graba exactamente con el mismo tipo visual y audio.\n"
            + no_factible
            + "3. NUNCA inventes a alguien hablando a cámara si en el original nadie habla en pantalla."
            + (" EN ESTE ORIGINAL NADIE HABLA EN PANTALLA: hay_persona_hablando debe ser false y la voz, "
               "si la hay, va en off.\n" if sin_persona else "\n")
            + "4. Cada beat separa lo_que_se_ve de lo_que_se_oye, con texto_en_pantalla y duracion_seg.\n"
            "5. 'notas' salen del formato del original (música, cortes, estilo de texto, elementos visuales), "
            "no consejos genéricos de grabación.\n"
            "En español, listo para grabar.\n\n"
            f"ANÁLISIS COMPLETO DEL ORIGINAL:\n{json.dumps(analysis.to_dict(), ensure_ascii=False)}\n\n"
            + (f"UN EDITOR REVISÓ TU VERSIÓN ANTERIOR. CORRIGE ESTO:\n{feedback}\n\n" if feedback else "")
            + "Devuelve SOLO JSON:\n"
            "{\n"
            '  "formato": {"tipo_visual": "...", "hay_persona_hablando": true|false, "audio": "..."},  '
            "// mismos valores posibles que el original\n"
            '  "adaptacion_formato": {"se_mantiene": "...", "cambia": "nada | qué cambia", "por_que": "..."},\n'
            '  "hook": "primeros 3s",\n'
            '  "desarrollo": [{"beat": "nombre", "duracion_seg": 5, "lo_que_se_ve": "imagen exacta", '
            '"lo_que_se_oye": "voz en off / voz a cámara / música / efecto", "texto_en_pantalla": "overlay"}],\n'
            '  "cta": "cierre con llamado a la acción",\n'
            '  "duracion_estimada_seg": 45,\n'
            '  "notas": "indicaciones de producción sacadas del formato original"\n'
            "}"
        )

    def _generate(self, c: Candidate, prompt: str) -> str:
        if self.with_video and c.url:
            return self.client.generate_from_youtube(self.model, c.url, prompt, json_mode=True)
        return self.client.generate_text(self.model, prompt, json_mode=True)

    def write(self, c: Candidate, analysis: VideoAnalysis, feedback: str = "") -> Script:
        for intento in range(2):
            data = _load_json(self._generate(c, self._prompt(analysis, feedback)))
            script = Script(
                hook=str(data.get("hook", "")),
                desarrollo=list(data.get("desarrollo", []) or []),
                cta=str(data.get("cta", "")),
                duracion_estimada_seg=data.get("duracion_estimada_seg"),
                notas=str(data.get("notas", "")),
                formato=data.get("formato") if isinstance(data.get("formato"), dict) else {},
                adaptacion_formato=(data.get("adaptacion_formato")
                                    if isinstance(data.get("adaptacion_formato"), dict) else {}),
            )
            if not script.hook.strip() or not script.desarrollo or not script.cta.strip():
                raise ValueError(f"guion incompleto para {c.video_id}")
            inventa = inventa_persona_hablando(analysis, script)
            no_factible = formato_no_factible(script)
            if not inventa and not no_factible:
                return script
            if not inventa and intento == 1:
                return script  # sigue en 3D tras reintentar: lo guarda; el juez lo puntúa bajo
            log.warning("guion de %s: inventa_persona=%s no_factible=%s (intento %d)",
                        c.video_id, inventa, no_factible, intento + 1)
            notas = []
            if inventa:
                notas.append("En el original NADIE habla en pantalla. Quita a cualquier persona hablando a "
                             "cámara: usa voz en off sobre lo que se ve, y hay_persona_hablando=false.")
            if no_factible:
                notas.append("Un gimnasio no puede producir animación 3D: cambia formato.tipo_visual a la "
                             "versión posible más cercana y explícalo en adaptacion_formato.")
            feedback = "\n".join(([feedback] if feedback else []) + notas)
        raise ValueError(f"guion de {c.video_id} inventa persona hablando a cámara")


class GeminiScriptJudge:
    """Idea-5: puntúa el guion 0-10 y da comentario para reescritura."""

    def __init__(self, client, model: str) -> None:
        self.client = client
        self.model = model

    MAX_SI_CAMBIA_FORMATO = 3  # tope de puntaje si cambia el formato sin explicarlo

    def score(self, c: Candidate, analysis: VideoAnalysis, script: Script) -> tuple[int, str]:
        referente = {
            "hook": analysis.hook,
            "summary": analysis.summary,
            "formato": analysis.formato,
            "why_it_worked": analysis.why_it_worked,
        }
        prompt = (
            "Evalúa este guion de gimnasio para grabar un Short. Puntúa 0-10 según: "
            "claridad, fidelidad al referente, FIDELIDAD DE FORMATO (mismo tipo visual, audio, música, "
            "ritmo y elementos visuales que el original; lo que se VE es lo que dio los likes), "
            "utilidad para el nicho (palabras nuevas, no copiadas del original; CTA al gimnasio; que un "
            "gimnasio con celular y apps gratis lo pueda grabar) y gancho. Si el guion cambia el formato sin explicarlo en "
            f"adaptacion_formato, o pone a alguien hablando a cámara cuando en el original nadie habla, "
            f"el puntaje es como máximo {self.MAX_SI_CAMBIA_FORMATO}.\n\n"
            f"REFERENTE: {json.dumps(referente, ensure_ascii=False)}\n"
            f"GUION: {json.dumps(script.to_dict(), ensure_ascii=False)}\n\n"
            'Devuelve SOLO JSON: {"score": 0-10, "comentario": "qué mejorar"}'
        )
        try:
            data = _load_json(self.client.generate_text(self.model, prompt, json_mode=True))
            score, comment = int(data.get("score", 0)), str(data.get("comentario", ""))
        except Exception as e:  # noqa: BLE001
            log.warning("script judge falló: %s", e)
            score, comment = 10, f"juez no disponible ({e})"  # no bloquea: conserva el guion original
        # Regla en código: el modelo puede pasarla por alto.
        if inventa_persona_hablando(analysis, script) or cambia_formato_sin_explicar(analysis, script):
            score = min(score, self.MAX_SI_CAMBIA_FORMATO)
            comment = (f"Fidelidad de formato: el original es {analysis.formato.get('tipo_visual')} con audio "
                       f"{analysis.formato.get('audio')}; mantenlo o explica en adaptacion_formato qué cambia "
                       f"y por qué. {comment}").strip()
        if formato_no_factible(script):
            score = min(score, self.MAX_SI_CAMBIA_FORMATO)
            comment = ("Un gimnasio no puede producir animación 3D: propone la versión posible más cercana "
                       "(animación 2D en app gratis o entrenador real con flechas y voz en off), pon ese "
                       f"tipo_visual y explícalo en adaptacion_formato. {comment}").strip()
        return score, comment
