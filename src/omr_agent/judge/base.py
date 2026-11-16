"""Judge interface (C3). A judge scores a candidate transcription WITHOUT access to the reference.

score > 0 means "evidence of error"; larger = more evidence. checks holds the per-check raw counts so each
check can be validated separately (E1) and turned into reward components (C1).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class JudgeReport:
    score: float
    checks: dict[str, float]
    details: dict[str, list[str]] = field(default_factory=dict)
    artifacts: dict = field(default_factory=dict)   # e.g. parsed ScoreView, reused by metrics

    @property
    def passed(self) -> bool:
        return self.score == 0


class Judge(Protocol):
    name: str

    def judge(self, abc: str, image=None, state=None) -> JudgeReport: ...
