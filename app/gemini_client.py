"""Cliente Gemini (google-genai) con reintentos y backoff para rate limits.

Expone métodos simples para que el resto del código no dependa de la forma
exacta del SDK, y para poder mockearlo en tests:
  - generate_text(model, prompt) -> str
  - generate_from_youtube(model, url, prompt) -> str
  - embed(text) -> list[float]
"""
from __future__ import annotations

import logging
import re

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

log = logging.getLogger(__name__)


class GeminiRateLimit(Exception):
    pass


class GeminiQuotaExhausted(Exception):
    """Cuota diaria agotada: reintentar no sirve; la corrida debe parar."""


_RETRY_DELAY_RE = re.compile(r"retrydelay'?\"?:\s*'?\"?(\d+)s")


def _retry_delay_seconds(exc: Exception) -> int | None:
    m = _RETRY_DELAY_RE.search(str(exc).lower())
    return int(m.group(1)) if m else None


def _is_rate_limit(exc: Exception) -> bool:
    msg = str(exc).lower()
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (429, 500, 503):
        return True
    # Ojo: "rate" sola coincide con "generativelanguage" de la URL; usa frases exactas.
    return any(s in msg for s in ("429", "resource_exhausted", "rate limit", "quota", "503", "unavailable", "overloaded"))


class GeminiClient:
    def __init__(self, api_key: str, embed_model: str = "gemini-embedding-001") -> None:
        # Import diferido: el SDK no hace falta para los tests con mocks.
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        self._genai = genai
        self._types = types
        self.client = genai.Client(api_key=api_key)
        self.embed_model = embed_model

    def _retrying(self, fn):
        return retry(
            reraise=True,
            stop=stop_after_attempt(5),
            wait=wait_exponential(multiplier=2, min=2, max=60),
            retry=retry_if_exception_type((GeminiRateLimit,)),
        )(fn)

    def _call(self, fn):
        def wrapped():
            try:
                return fn()
            except Exception as e:  # noqa: BLE001
                if _is_rate_limit(e):
                    delay = _retry_delay_seconds(e)
                    if delay is not None and delay > 120:
                        # Cuota diaria: esperar horas no tiene sentido en una corrida.
                        raise GeminiQuotaExhausted(f"cuota diaria agotada (reintento en {delay}s)") from e
                    log.warning("Gemini rate-limit, reintentando: %s", str(e)[:200])
                    raise GeminiRateLimit(str(e)) from e
                raise

        return self._retrying(wrapped)()

    def generate_text(self, model: str, prompt: str, *, json_mode: bool = False) -> str:
        types = self._types
        cfg = types.GenerateContentConfig(response_mime_type="application/json") if json_mode else None

        def fn():
            resp = self.client.models.generate_content(model=model, contents=prompt, config=cfg)
            return resp.text or ""

        return self._call(fn)

    def generate_from_youtube(self, model: str, url: str, prompt: str, *, json_mode: bool = False) -> str:
        types = self._types
        cfg = types.GenerateContentConfig(response_mime_type="application/json") if json_mode else None

        def fn():
            contents = types.Content(
                parts=[
                    types.Part(file_data=types.FileData(file_uri=url)),
                    types.Part(text=prompt),
                ]
            )
            resp = self.client.models.generate_content(model=model, contents=contents, config=cfg)
            return resp.text or ""

        return self._call(fn)

    def embed(self, text: str) -> list[float]:
        def fn():
            resp = self.client.models.embed_content(model=self.embed_model, contents=text)
            emb = resp.embeddings[0]
            return list(getattr(emb, "values", emb))

        return self._call(fn)
