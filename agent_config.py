from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:
    version: str = "6.0-LIVE-AGENT"

    # User supplied Quotex viewing area.
    target_width: int = 1900
    target_height: int = 850

    target_fps: int = 5
    min_fps: int = 2
    max_fps: int = 7

    min_candles: int = 12
    max_candles: int = 40

    # Baseline for the supplied Quotex screenshot.
    # The chart-lock engine can adapt these after geometry detection.
    baseline_chart_left: int = 72
    baseline_chart_top: int = 145
    baseline_chart_right: int = 1745
    baseline_chart_bottom: int = 790

    chart_lock_confidence: float = 0.65
    tracking_confidence: float = 0.68
    current_candle_min_age: int = 2

    worker_timeout_seconds: float = 6.0
    heartbeat_seconds: float = 1.0

    # Agent prediction gates.
    min_analysis_candles: int = 12
    min_tracking_stability: float = 0.55
    min_signal_confidence: float = 0.62
    min_signal_agreement: float = 0.58
    max_signal_churn: float = 0.42

    # Rolling memory.
    candle_memory: int = 60
    decision_memory: int = 30
    outcome_memory: int = 200
