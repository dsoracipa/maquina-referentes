"""Lista rotatoria de queries para el nicho GIMNASIOS (ES + EN + hashtags).

- FixedQueryPlanner: la lista base, siempre disponible, sin coste.
- GeminiQueryPlanner (idea-5, flag): pide a Gemini queries nuevas a partir
  de los títulos de referentes ganadores; si falla, cae a la lista fija.
"""
from __future__ import annotations

import json
from typing import Optional

GYM_QUERIES: list[str] = [
    # Español
    "rutina gimnasio",
    "ejercicios gym principiantes",
    "transformación física gym",
    "errores en el gimnasio",
    "motivación gym",
    "tips gimnasio",
    "entrenamiento de pierna",
    "ganar masa muscular rápido",
    "dieta para volumen",
    "gimnasio antes y después",
    # Inglés
    "gym workout shorts",
    "gym motivation",
    "beginner gym mistakes",
    "fitness transformation",
    "best exercise for abs",
    "gym tips shorts",
    "how to build muscle fast",
    # Hashtags
    "#gym",
    "#gymtok",
    "#fitnessmotivation",
    "#gymmotivation",
    "#workout",
    "#gymshorts",
]


# Las queries en español (primeras de la lista): las usa la pasada extra de Latam.
ES_QUERIES: list[str] = GYM_QUERIES[:10]


class FixedQueryPlanner:
    def __init__(self, queries: Optional[list[str]] = None) -> None:
        self.base = list(queries) if queries else list(GYM_QUERIES)

    def queries(self) -> list[str]:
        return list(self.base)


class GeminiQueryPlanner:
    """Propone queries nuevas desde títulos de referentes ganadores.

    Fallback a la lista fija ante cualquier error o respuesta vacía.
    """

    def __init__(self, client, model: str, winners_titles: list[str], fallback: Optional[list[str]] = None) -> None:
        self.client = client
        self.model = model
        self.winners_titles = winners_titles
        self.fallback = fallback if fallback is not None else list(GYM_QUERIES)

    def queries(self) -> list[str]:
        if not self.winners_titles:
            return list(self.fallback)
        prompt = (
            "Eres un planificador de búsquedas para encontrar videos virales de gimnasio "
            "en YouTube Shorts. A partir de estos títulos de videos que ya fueron virales:\n"
            + "\n".join(f"- {t}" for t in self.winners_titles[:20])
            + "\n\nDevuelve SOLO un arreglo JSON de 12 cadenas de búsqueda nuevas (mezcla "
            "español, inglés y hashtags) que probablemente encuentren más virales del nicho. "
            'Formato: ["query1", "query2", ...]'
        )
        try:
            resp = self.client.generate_text(self.model, prompt)
            data = json.loads(_extract_json(resp))
            qs = [str(q).strip() for q in data if str(q).strip()]
            # Mezcla con la base para no perder cobertura
            merged = list(dict.fromkeys(qs + self.fallback))
            return merged or list(self.fallback)
        except Exception:
            return list(self.fallback)


def _extract_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1:
        return text[start : end + 1]
    return text
