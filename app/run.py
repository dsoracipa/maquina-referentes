"""CLI:  python -m app.run

Corre el pipeline una vez. Si faltan secretos, sale con código 2 y los lista
(sin imprimir ningún valor).
"""
from __future__ import annotations

import json
import logging
import sys

from .config import Config
from .factory import build_pipeline


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = Config.from_env()
    missing = cfg.missing_secrets()
    if missing:
        print(f"Faltan secretos: {', '.join(missing)}", file=sys.stderr)
        return 2

    pipeline, store = build_pipeline(cfg)
    try:
        stats = pipeline.run()
    finally:
        store.close()

    summary = {
        "run_id": stats.run_id,
        "candidates": stats.candidates,
        "passed_viral": stats.passed_viral,
        "passed_niche": stats.passed_niche,
        "new_saved": stats.new_saved,
        "duplicates_skipped": stats.duplicates_skipped,
        "errors": stats.errors,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
