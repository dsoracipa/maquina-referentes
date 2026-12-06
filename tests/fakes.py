"""Dobles de prueba (in-memory) para correr el pipeline sin APIs reales."""
from __future__ import annotations

from typing import Optional

from app.models import Candidate, VideoAnalysis, Script, Referente, RunStats


class FakeStore:
    """Store en memoria que respeta UNIQUE(platform, video_id) y upsert."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], dict] = {}
        self.runs: list[RunStats] = []
        self.state: dict[str, str] = {}
        self._run_seq = 0

    def ensure_schema(self) -> None:
        pass

    def start_run(self, stats: RunStats) -> int:
        self._run_seq += 1
        stats.run_id = self._run_seq
        self.runs.append(stats)
        return stats.run_id

    def finish_run(self, stats: RunStats) -> None:
        stats.finish()

    def exists(self, platform: str, video_id: str) -> bool:
        return (platform, video_id) in self.rows

    def upsert_referente(self, ref: Referente) -> bool:
        key = (ref.candidate.platform, ref.candidate.video_id)
        inserted = key not in self.rows
        self.rows[key] = ref.db_row()
        return inserted

    def metric_rows(self, only=None, missing=False) -> list[dict]:
        return [{"video_id": k[1], "channel_id": v["channel_id"], "published_at": v["published_at"],
                 "views": v["views"], "likes": v["likes"]} for k, v in self.rows.items()
                if not only or k[1] in only]

    def update_metrics(self, rows: list[dict]) -> int:
        for r in rows:
            self.rows[("youtube", r["video_id"])].update(r)
        return len(rows)

    def all_summaries(self) -> list[tuple[str, str]]:
        return [(k[1], v.get("summary", "")) for k, v in self.rows.items()]

    def winning_channels(self) -> list[str]:
        return sorted({v["channel_id"] for v in self.rows.values() if v.get("channel_id")})

    def get_state(self, key: str) -> Optional[str]:
        v = self.state.get(key)
        return v if v else None

    def set_state(self, key: str, value: str) -> None:
        self.state[key] = value


class FakeSource:
    def __init__(self, candidates: list[Candidate]) -> None:
        self.candidates = candidates

    def fetch(self, run_stats: RunStats) -> list[Candidate]:
        run_stats.candidates += len(self.candidates)
        return list(self.candidates)


class FakeAnalyzer:
    def analyze(self, c: Candidate) -> VideoAnalysis:
        return VideoAnalysis(
            summary=f"resumen de {c.title}",
            hook="gancho",
            beats=[{"timestamp": "0:00", "description": "intro"}],
            cta="suscríbete",
            why_it_worked=["a", "b", "c"],
        )


class FakeNicheJudge:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok

    def is_adaptable(self, c: Candidate, analysis) -> tuple[bool, str]:
        return self.ok, "ok" if self.ok else "fuera de nicho"


class FakeScriptWriter:
    def write(self, c: Candidate, analysis, feedback: str = "") -> Script:
        return Script(hook="gancho gym", cta="ven al gimnasio", duracion_estimada_seg=45)


class FakeScriptJudge:
    """Puntúa bajo la primera vez por video, alto después (prueba la reescritura)."""

    def __init__(self, first_low: bool = False) -> None:
        self.first_low = first_low
        self._seen: dict[str, int] = {}

    def score(self, c: Candidate, analysis, script) -> tuple[int, str]:
        n = self._seen.get(c.video_id, 0)
        self._seen[c.video_id] = n + 1
        if self.first_low and n == 0:
            return 3, "flojo"
        return 9, "bien"


class FakeEmbedder:
    """Embedding trivial basado en el conjunto de caracteres (determinista)."""

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * 27
        for ch in text.lower():
            if "a" <= ch <= "z":
                vec[ord(ch) - 97] += 1.0
            else:
                vec[26] += 1.0
        return vec


def make_candidate(video_id: str, views, likes, *, duration=30, channel="UC1",
                   title=None) -> Candidate:
    return Candidate(
        platform="youtube",
        video_id=video_id,
        url=f"https://www.youtube.com/watch?v={video_id}",
        title=title or f"video {video_id}",
        channel_id=channel,
        channel_title=f"canal {channel}",
        published_at="2026-01-01T00:00:00Z",
        duration_seconds=duration,
        views=views,
        likes=likes,
    )
