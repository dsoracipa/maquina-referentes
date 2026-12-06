"""Orquestador del pipeline.

Orden por video:
  Source.fetch -> ViralFilter (código) -> Dedup -> VideoAnalyzer ->
  NicheJudge -> ScriptWriter -> [ScriptJudge idea-5] -> Store.upsert

Garantías:
  - El filtro viral es puro código (nunca IA).
  - Un fallo en un video NO mata la corrida (try/except por video).
  - Cap de resultados por corrida.
  - Todos los contadores quedan en la tabla `runs`.
"""
from __future__ import annotations

import logging
from typing import Callable

from .interfaces import (
    Source, ViralFilter, Dedup, NicheJudge, VideoAnalyzer,
    ScriptWriter, ScriptJudge, Store,
)
from .gemini_client import GeminiQuotaExhausted
from .models import Referente, RunStats, Script

log = logging.getLogger(__name__)


class Pipeline:
    def __init__(
        self,
        *,
        source: Source,
        viral_filter: ViralFilter,
        dedup: Dedup,
        video_analyzer: VideoAnalyzer,
        niche_judge: NicheJudge,
        script_writer: ScriptWriter,
        store: Store,
        script_judge: ScriptJudge | None = None,   # idea-5
        max_results: int = 12,
        script_judge_min_score: int = 7,
        metrics_refresher: Callable[[], int] | None = None,   # refresca vistas/likes/métricas guardadas
    ) -> None:
        self.source = source
        self.viral_filter = viral_filter
        self.dedup = dedup
        self.video_analyzer = video_analyzer
        self.niche_judge = niche_judge
        self.script_writer = script_writer
        self.store = store
        self.script_judge = script_judge
        self.max_results = max_results
        self.script_judge_min_score = script_judge_min_score
        self.metrics_refresher = metrics_refresher

    def run(self) -> RunStats:
        stats = RunStats()
        self.store.start_run(stats)
        try:
            candidates = self.source.fetch(stats)
            log.info("corrida %s: %d candidatos", stats.run_id, len(candidates))

            for cand in candidates:
                if stats.new_saved >= self.max_results:
                    break
                try:
                    self._process_one(cand, stats)
                except GeminiQuotaExhausted as e:
                    log.warning("corto la corrida: %s", e)
                    stats.errors += 1
                    stats.notes = str(e)
                    break
                except Exception as e:  # noqa: BLE001 — aislar fallo por video
                    log.exception("fallo procesando %s: %s", cand.video_id, e)
                    stats.errors += 1
        finally:
            self._refresh_metrics()
            self.store.finish_run(stats)
        return stats

    def _refresh_metrics(self) -> None:
        """Estadísticas al día de TODO lo guardado, en cada corrida. Nunca rompe la corrida."""
        if self.metrics_refresher is None:
            return
        try:
            n = self.metrics_refresher()
            log.info("métricas refrescadas en %d referentes", n)
        except Exception as e:  # noqa: BLE001
            log.warning("no pude refrescar métricas: %s", e)

    def _process_one(self, cand, stats: RunStats) -> None:
        # 1) Filtro viral (código puro)
        if not self.viral_filter.passes(cand):
            return
        stats.passed_viral += 1

        # 2) Dedup
        if self.dedup.is_duplicate(cand):
            stats.duplicates_skipped += 1
            return

        # 3) Análisis de video
        analysis = self.video_analyzer.analyze(cand)

        # 4) Juez de nicho
        ok, reason = self.niche_judge.is_adaptable(cand, analysis)
        if not ok:
            return
        stats.passed_niche += 1

        # 5-6) Guion + juez de guion
        script = self.write_script(cand, analysis)

        # 7) Guardar (upsert)
        ref = Referente(candidate=cand, analysis=analysis, script=script,
                        niche_ok=True, niche_reason=reason, run_id=stats.run_id)
        inserted = self.store.upsert_referente(ref)
        if inserted:
            stats.new_saved += 1
        else:
            stats.duplicates_skipped += 1

    def write_script(self, cand, analysis) -> Script:
        """Guion y, con el juez (idea-5), una reescritura si puntúa bajo."""
        script = self.script_writer.write(cand, analysis)
        if self.script_judge is not None:
            score, comment = self.script_judge.score(cand, analysis, script)
            if score < self.script_judge_min_score:
                try:
                    rewritten = self.script_writer.write(cand, analysis, feedback=comment)
                    new_score, _ = self.script_judge.score(cand, analysis, rewritten)
                    if new_score >= score:
                        script = rewritten  # conserva el mejor; ante empate, el reescrito
                except Exception as e:  # noqa: BLE001
                    log.warning("reescritura falló, conservo original: %s", e)
        return script
