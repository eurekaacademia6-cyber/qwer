from __future__ import annotations

from collections import deque
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import time


@dataclass
class DecisionRecord:
    timestamp: float
    candle_track_id: int
    label: str
    up_probability: float
    down_probability: float
    confidence: float
    agreement: float
    horizon_seconds: int
    reasons: list
    status: str = "OPEN"
    actual_direction: str = ""
    correct: str = ""


class AgentMemory:
    def __init__(
        self,
        candle_limit=60,
        decision_limit=30,
        outcome_limit=200,
    ):
        self.candles = deque(maxlen=candle_limit)
        self.decisions = deque(maxlen=decision_limit)
        self.outcomes = deque(maxlen=outcome_limit)

    def remember_candles(self, candles):
        self.candles.clear()
        self.candles.extend(candles)

    def remember_decision(self, record: DecisionRecord):
        self.decisions.append(record)

    def close_decision(
        self,
        track_id: int,
        actual_direction: str,
    ):
        actual = actual_direction.upper()
        for record in reversed(self.decisions):
            if (
                record.status == "OPEN"
                and record.candle_track_id == track_id
            ):
                record.status = "CLOSED"
                record.actual_direction = actual
                predicted = record.label.upper()

                if predicted in {"UP", "DOWN"}:
                    record.correct = (
                        "HIT"
                        if predicted == actual
                        else "MISS"
                    )
                    self.outcomes.append(record.correct)

                return record
        return None

    def signal_churn(self):
        labels = [
            r.label
            for r in list(self.decisions)[-8:]
            if r.label in {"UP", "DOWN", "NO TRADE"}
        ]

        if len(labels) < 3:
            return 0.0

        changes = sum(
            1
            for a, b in zip(labels, labels[1:])
            if a != b
        )
        return changes / max(1, len(labels) - 1)

    def recent_accuracy(self):
        vals = [
            x for x in self.outcomes
            if x in {"HIT", "MISS"}
        ]
        if not vals:
            return None
        return sum(x == "HIT" for x in vals) / len(vals)

    def snapshot(self):
        return {
            "candles": list(self.candles),
            "decisions": [
                asdict(x)
                for x in self.decisions
            ],
            "outcomes": list(self.outcomes),
            "recent_accuracy": self.recent_accuracy(),
            "signal_churn": self.signal_churn(),
        }

    def save(self):
        folder = (
            Path.home()
            / "AppData"
            / "Local"
            / "QuotexVisionAI"
            / "agent_memory"
        )
        folder.mkdir(
            parents=True,
            exist_ok=True,
        )

        stamp = time.strftime(
            "%Y%m%d-%H%M%S"
        )
        path = folder / f"agent-{stamp}.json"

        try:
            path.write_text(
                json.dumps(
                    self.snapshot(),
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass
