from __future__ import annotations

from dataclasses import dataclass

from agent_config import AgentConfig
from agent_memory import AgentMemory, DecisionRecord


@dataclass
class AgentState:
    status: str = "BOOT"
    chart_locked: bool = False
    chart_confidence: float = 0.0
    candle_count: int = 0
    tracking_stability: float = 0.0
    current_track_id: int = -1
    current_age: int = 0
    current_direction: str = ""
    prediction: str = "WAITING"
    up_probability: float = 0.5
    down_probability: float = 0.5
    confidence: float = 0.0
    agreement: float = 0.0
    horizon_seconds: int = 30
    signal_churn: float = 0.0
    recent_accuracy: float | None = None


class LiveTradingVisionAgent:
    def __init__(
        self,
        config: AgentConfig | None = None,
    ):
        self.config = (
            config or AgentConfig()
        )
        self.memory = AgentMemory(
            candle_limit=self.config.candle_memory,
            decision_limit=self.config.decision_memory,
            outcome_limit=self.config.outcome_memory,
        )
        self.state = AgentState()

    def update_context(
        self,
        *,
        chart_locked: bool,
        chart_confidence: float,
        candles: list,
        tracking_stability: float,
        current_track_id: int,
        signal,
        horizon_seconds: int,
    ):
        self.memory.remember_candles(
            candles
        )

        current = next(
            (
                c for c in candles
                if int(getattr(c, "track_id", -1))
                == int(current_track_id)
            ),
            None,
        )

        self.state.chart_locked = (
            bool(chart_locked)
        )
        self.state.chart_confidence = (
            float(chart_confidence)
        )
        self.state.candle_count = (
            len(candles)
        )
        self.state.tracking_stability = (
            float(tracking_stability)
        )
        self.state.current_track_id = (
            int(current_track_id)
        )
        self.state.current_age = (
            int(
                getattr(
                    current,
                    "track_age",
                    0,
                )
            )
            if current is not None
            else 0
        )
        self.state.current_direction = (
            "UP"
            if (
                current is not None
                and current.bullish
            )
            else (
                "DOWN"
                if current is not None
                else ""
            )
        )
        self.state.horizon_seconds = (
            int(horizon_seconds)
        )

        if signal is None:
            self.state.status = (
                "SCANNING"
            )
            self.state.prediction = (
                "NO TRADE"
            )
            self.state.up_probability = 0.5
            self.state.down_probability = 0.5
            self.state.confidence = 0.0
            self.state.agreement = 0.0
            self.state.signal_churn = (
                self.memory.signal_churn()
            )
            self.state.recent_accuracy = (
                self.memory.recent_accuracy()
            )
            return self.state

        self.state.signal_churn = (
            self.memory.signal_churn()
        )
        self.state.recent_accuracy = (
            self.memory.recent_accuracy()
        )

        self.state.up_probability = (
            float(signal.up_probability)
        )
        self.state.down_probability = (
            float(signal.down_probability)
        )
        self.state.confidence = (
            float(signal.confidence)
        )
        self.state.agreement = (
            float(signal.agreement)
        )

        # Agent-level safety gates.
        gates = []

        if not chart_locked:
            gates.append(
                "CHART_NOT_LOCKED"
            )

        if (
            chart_confidence
            < self.config.chart_lock_confidence
        ):
            gates.append(
                "LOW_CHART_CONFIDENCE"
            )

        if (
            len(candles)
            < self.config.min_analysis_candles
        ):
            gates.append(
                "INSUFFICIENT_CANDLE_HISTORY"
            )

        if (
            tracking_stability
            < self.config.min_tracking_stability
        ):
            gates.append(
                "TRACKING_NOT_STABLE"
            )

        if (
            current is None
            or self.state.current_age
            < self.config.current_candle_min_age
        ):
            gates.append(
                "CURRENT_CANDLE_NOT_STABLE"
            )

        if (
            self.state.confidence
            < self.config.min_signal_confidence
        ):
            gates.append(
                "LOW_SIGNAL_CONFIDENCE"
            )

        if (
            self.state.agreement
            < self.config.min_signal_agreement
        ):
            gates.append(
                "LOW_LAYER_AGREEMENT"
            )

        if (
            self.state.signal_churn
            > self.config.max_signal_churn
        ):
            gates.append(
                "SIGNAL_CHURN_TOO_HIGH"
            )

        if gates:
            self.state.status = (
                "NO TRADE"
            )
            self.state.prediction = (
                "NO TRADE"
            )
        else:
            self.state.status = (
                "SIGNAL"
            )
            self.state.prediction = (
                str(signal.label)
                .upper()
            )

        reasons = list(
            getattr(
                signal,
                "reasons",
                [],
            )
        )
        if gates:
            reasons.extend(
                f"AGENT GATE: {g}"
                for g in gates
            )

        record = DecisionRecord(
            timestamp=__import__(
                "time"
            ).time(),
            candle_track_id=int(
                current_track_id
            ),
            label=self.state.prediction,
            up_probability=(
                self.state.up_probability
            ),
            down_probability=(
                self.state.down_probability
            ),
            confidence=self.state.confidence,
            agreement=self.state.agreement,
            horizon_seconds=(
                int(horizon_seconds)
            ),
            reasons=reasons,
        )

        # Avoid recording the same state repeatedly every frame.
        last = (
            self.memory.decisions[-1]
            if self.memory.decisions
            else None
        )

        if (
            last is None
            or (
                last.candle_track_id
                != record.candle_track_id
            )
            or (
                last.label
                != record.label
            )
            or abs(
                last.confidence
                - record.confidence
            )
            > 0.03
        ):
            self.memory.remember_decision(
                record
            )

        return self.state

    def candle_closed(
        self,
        track_id: int,
        bullish: bool,
    ):
        actual = (
            "UP"
            if bullish
            else "DOWN"
        )

        return self.memory.close_decision(
            int(track_id),
            actual,
        )
