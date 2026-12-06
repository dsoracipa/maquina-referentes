"""Prueba qué modelos Gemini aceptan una URL de YouTube (no imprime secretos).

Uso:  python -m scripts.model_probe gemini-3.5-flash-lite gemini-3.5-flash
"""
import sys
import time

from app.config import Config
from app.gemini_client import GeminiClient

URL = "https://www.youtube.com/watch?v=bJ5kKD4rAbU"


def main() -> int:
    cfg = Config.from_env()
    g = GeminiClient(cfg.gemini_api_key)
    for model in sys.argv[1:]:
        t = time.time()
        try:
            out = g.generate_from_youtube(model, URL, "Resume este video en una frase.")
            print(f"OK   {model} ({time.time()-t:.1f}s): {out[:120]!r}")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {model}: {str(e)[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
