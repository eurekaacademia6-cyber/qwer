from __future__ import annotations

import json
import os
import socket
import threading
import time
import traceback

from agent_brain import LiveTradingVisionAgent
from agent_config import AgentConfig
from analysis.engine import AnalysisEngine
from audit import SessionAudit
from region_capture import RegionCapture
from region_config import CaptureRegion, load_region
from timing import CandleClock
from vision.chart_lock import ChartLock
from vision.detector import CandleDetector, DetectorConfig
from vision.models import Candle
from vision.tracker import CandleTracker


def log_error(text: str):
    try:
        folder = (
            os.path.expanduser("~")
            + "\\AppData\\Local\\QuotexVisionAI\\logs"
        )
        os.makedirs(
            folder,
            exist_ok=True,
        )

        with open(
            os.path.join(
                folder,
                "worker.log",
            ),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write(
                "\n"
                + "=" * 72
                + "\n"
                + time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                + "\n"
                + text
                + "\n"
            )
    except Exception:
        pass


def connect_worker(
    host,
    port,
):
    last_error = None

    for _ in range(60):
        try:
            sock = socket.create_connection(
                (
                    host,
                    port,
                ),
                timeout=1.2,
            )
            sock.settimeout(
                0.5
            )
            return sock
        except OSError as exc:
            last_error = exc
            time.sleep(
                0.1
            )

    raise ConnectionError(
        f"Unable to connect to GUI: {last_error}"
    )


class Sender:
    def __init__(
        self,
        sock,
    ):
        self.sock = sock
        self.stop_event = (
            threading.Event()
        )
        self.lock = (
            threading.Lock()
        )

    def send(
        self,
        payload,
        priority=False,
    ):
        del priority

        if self.stop_event.is_set():
            return False

        try:
            raw = (
                json.dumps(
                    payload,
                    separators=(
                        ",",
                        ":",
                    ),
                )
                + "\n"
            ).encode(
                "utf-8"
            )

            with self.lock:
                self.sock.sendall(
                    raw
                )

            return True

        except Exception:
            self.stop_event.set()
            return False

    def close(self):
        self.stop_event.set()

        try:
            self.sock.shutdown(
                socket.SHUT_RDWR
            )
        except Exception:
            pass

        try:
            self.sock.close()
        except Exception:
            pass


def candle_dict(
    candle,
):
    return {
        "track_id": int(
            candle.track_id
        ),
        "track_age": int(
            candle.track_age
        ),
        "track_state": str(
            candle.track_state
        ),
        "is_current": bool(
            candle.is_current
        ),
        "confidence": float(
            candle.confidence
        ),
        "bullish": bool(
            candle.bullish
        ),
        "body_left": float(
            candle.body_left
        ),
        "body_right": float(
            candle.body_right
        ),
        "body_top": float(
            candle.body_top
        ),
        "body_bottom": float(
            candle.body_bottom
        ),
        "high": float(
            candle.high
        ),
        "low": float(
            candle.low
        ),
        "open_px": float(
            candle.open_px
        ),
        "close_px": float(
            candle.close_px
        ),
        "body_size_px": float(
            candle.body_size_px
        ),
        "upper_wick_px": float(
            candle.upper_wick_px
        ),
        "lower_wick_px": float(
            candle.lower_wick_px
        ),
        "close_position": float(
            candle.close_position
        ),
        "last_seen_frame": int(
            candle.last_seen_frame
        ),
    }


def signal_dict(
    signal,
):
    if signal is None:
        return None

    return {
        "label": str(
            signal.label
        ),
        "up_probability": float(
            signal.up_probability
        ),
        "down_probability": float(
            signal.down_probability
        ),
        "confidence": float(
            signal.confidence
        ),
        "agreement": float(
            signal.agreement
        ),
        "horizon_seconds": int(
            signal.horizon_seconds
        ),
        "reasons": list(
            signal.reasons
        ),
        "no_trade_reasons": list(
            signal.no_trade_reasons
        ),
        "components": [
            {
                "name": str(
                    c.name
                ),
                "probability_up": float(
                    c.probability_up
                ),
                "direction": str(
                    c.direction
                ),
                "weight": float(
                    c.weight
                ),
                "available": bool(
                    c.available
                ),
                "reason": str(
                    c.reason
                ),
            }
            for c in signal.components
        ],
        "diagnostics": dict(
            signal.diagnostics
            or {}
        ),
    }


def build_runtime():
    config = AgentConfig()

    detector = CandleDetector(
        DetectorConfig(
            min_candles=(
                config.min_candles
            ),
            max_candles=(
                config.max_candles
            ),
            min_body_width_px=2,
        )
    )

    tracker = CandleTracker(
        max_match_distance=42.0,
        max_missed=3,
        history_limit=(
            config.candle_memory
        ),
    )

    engine = AnalysisEngine()

    clock = CandleClock(
        30,
        0,
    )

    chart_lock = ChartLock(
        config
    )

    agent = LiveTradingVisionAgent(
        config
    )

    return (
        detector,
        tracker,
        engine,
        clock,
        chart_lock,
        agent,
        config,
    )


def run_self_test(
    seconds=5,
):
    (
        detector,
        tracker,
        engine,
        clock,
        chart_lock,
        agent,
        config,
    ) = build_runtime()

    del detector
    del clock
    del chart_lock

    region_probe = CaptureRegion(
        left=0,
        top=0,
        width=1900,
        height=850,
    )
    assert region_probe.width == 1900
    assert region_probe.height == 850

    started = time.monotonic()
    frames = 0
    previous_ids = None

    while (
        time.monotonic()
        - started
        < seconds
    ):
        candles = []

        for i in range(
            18
        ):
            bullish = (
                i % 3 != 0
            )

            candles.append(
                Candle(
                    x_center=i * 22,
                    body_left=i * 22 - 4,
                    body_right=i * 22 + 4,
                    body_top=30,
                    body_bottom=60,
                    high=20,
                    low=70,
                    open_px=100.0 + i,
                    close_px=(
                        100.4 + i
                    ),
                    bullish=bullish,
                    body_pixels=100,
                    confidence=0.95,
                )
            )

        report = tracker.update(
            candles
        )

        # Minimal deterministic signal object for testing only.
        class DummySignal:
            label = "UP"
            up_probability = 0.70
            down_probability = 0.30
            confidence = 0.80
            agreement = 0.80
            horizon_seconds = 30
            reasons = ["SELF_TEST"]
            no_trade_reasons = []
            components = []
            diagnostics = {}

        state = (
            agent.update_context(
                chart_locked=True,
                chart_confidence=0.95,
                candles=report.candles,
                tracking_stability=(
                    max(
                        0.80,
                        report.tracking_stability,
                    )
                ),
                current_track_id=(
                    report.current_track_id
                ),
                signal=DummySignal(),
                horizon_seconds=30,
            )
        )

        ids = [
            c.track_id
            for c in report.candles
        ]

        if previous_ids is not None:
            assert ids == previous_ids

        previous_ids = ids
        frames += 1

        time.sleep(
            0.05
        )

    assert frames >= 20
    assert state.prediction in {
        "UP",
        "DOWN",
        "NO TRADE",
    }

    return 0


def run_worker(
    host,
    port,
):
    sock = connect_worker(
        host,
        port,
    )

    sender = Sender(
        sock
    )

    audit = SessionAudit()

    (
        detector,
        tracker,
        engine,
        clock,
        chart_lock,
        agent,
        config,
    ) = build_runtime()

    capture = RegionCapture()

    region = load_region(
        CaptureRegion(
            left=0,
            top=0,
            width=1900,
            height=850,
        )
    )

    frame_id = 0
    last_current_track = -1
    last_heartbeat = 0.0
    last_region_check = 0.0
    fps = float(
        config.target_fps
    )

    sender.send(
        {
            "type": "worker_ready",
            "version": config.version,
            "pid": os.getpid(),
            "fps": fps,
            "capture_width": 1900,
            "capture_height": 850,
        },
        priority=True,
    )

    try:
        while True:
            cycle = time.perf_counter()
            frame_id += 1

            if (
                time.monotonic()
                - last_heartbeat
                >= config.heartbeat_seconds
            ):
                if not sender.send(
                    {
                        "type": "heartbeat",
                        "frame_id": frame_id,
                        "fps": round(
                            fps,
                            2,
                        ),
                    },
                    priority=True,
                ):
                    return 11

                last_heartbeat = (
                    time.monotonic()
                )

            try:
                # -------------------------------------------
                # Reload the exact user-selected region.
                # -------------------------------------------
                now = time.monotonic()

                if (
                    now
                    - last_region_check
                    >= 0.5
                ):
                    region = load_region(
                        CaptureRegion(
                            left=region.left,
                            top=region.top,
                            width=1900,
                            height=850,
                        )
                    )
                    last_region_check = now

                if (
                    region.width < 320
                    or region.height < 180
                ):
                    raise RuntimeError(
                        "Capture region is too small."
                    )

                rect = (
                    region.left,
                    region.top,
                    region.right,
                    region.bottom,
                )

                # -------------------------------------------
                # Capture exact area.
                # -------------------------------------------
                capture_start = (
                    time.perf_counter()
                )

                try:
                    frame = capture.capture(
                        region
                    )
                except Exception:
                    sender.send(
                        {
                            "type": "capture_error",
                            "frame_id": frame_id,
                            "capture_region": {
                                "left": region.left,
                                "top": region.top,
                                "width": region.width,
                                "height": region.height,
                            },
                            "backend": capture.backend_status(),
                            "error": capture.last_error,
                        },
                        priority=True,
                    )

                    time.sleep(
                        1.0
                    )
                    continue

                capture_ms = (
                    time.perf_counter()
                    - capture_start
                ) * 1000.0

                # -------------------------------------------
                # Chart lock.
                # -------------------------------------------
                lock_start = (
                    time.perf_counter()
                )

                chart = chart_lock.locate(
                    frame
                )

                lock_ms = (
                    time.perf_counter()
                    - lock_start
                ) * 1000.0

                if (
                    chart.confidence
                    < config.chart_lock_confidence
                ):
                    sender.send(
                        {
                            "type": "status",
                            "status": (
                                "CHART SCANNING • "
                                f"{chart.confidence * 100:.0f}%"
                            ),
                            "frame_id": frame_id,
                            "capture_region": {
                                "left": region.left,
                                "top": region.top,
                                "width": region.width,
                                "height": region.height,
                            },
                            "chart": {
                                "locked": False,
                                "confidence": float(
                                    chart.confidence
                                ),
                                "method": (
                                    chart.method
                                ),
                                "left": chart.left,
                                "top": chart.top,
                                "right": chart.right,
                                "bottom": chart.bottom,
                                "grid_horizontal": (
                                    chart.grid_horizontal
                                ),
                                "grid_vertical": (
                                    chart.grid_vertical
                                ),
                            },
                        },
                        priority=True,
                    )

                    time.sleep(
                        0.15
                    )
                    continue

                # -------------------------------------------
                # Candle detection inside locked chart only.
                # -------------------------------------------
                detection_start = (
                    time.perf_counter()
                )

                detection = detector.detect(
                    frame,
                    chart.roi_norm,
                )

                detection_ms = (
                    time.perf_counter()
                    - detection_start
                ) * 1000.0

                # -------------------------------------------
                # Persistent tracking.
                # -------------------------------------------
                tracking_start = (
                    time.perf_counter()
                )

                tracking = tracker.update(
                    detection.candles
                )

                tracking_ms = (
                    time.perf_counter()
                    - tracking_start
                ) * 1000.0

                detection.candles = (
                    tracking.candles
                )

                detection.current_index = (
                    len(
                        detection.candles
                    )
                    - 1
                    if detection.candles
                    else -1
                )

                # -------------------------------------------
                # Analysis.
                # -------------------------------------------
                analysis_start = (
                    time.perf_counter()
                )

                signal = None

                if (
                    detection.usable
                    and len(
                        detection.candles
                    )
                    >= config.min_analysis_candles
                    and tracking.tracking_stability
                    >= config.min_tracking_stability
                    and tracking.current_track_id
                    >= 0
                    and tracking.candles[-1].track_age
                    >= config.current_candle_min_age
                ):
                    signal = engine.analyze(
                        detection.candles,
                        detection.quality,
                        timeframe_minutes=(
                            clock.timeframe_seconds
                            / 60.0
                        ),
                        volume_available=(
                            detection.volume_available
                        ),
                        higher_tf_available=(
                            detection.higher_timeframe_available
                        ),
                    )

                analysis_ms = (
                    time.perf_counter()
                    - analysis_start
                ) * 1000.0

                current_track = (
                    tracking.current_track_id
                )

                # -------------------------------------------
                # Candle close event.
                # -------------------------------------------
                candle_event = None

                if (
                    last_current_track >= 0
                    and current_track >= 0
                    and current_track
                    != last_current_track
                ):
                    closed = next(
                        (
                            c
                            for c in detection.candles
                            if c.track_id
                            == last_current_track
                        ),
                        None,
                    )

                    candle_event = {
                        "closed_track_id": (
                            last_current_track
                        )
                    }

                    if closed is not None:
                        candle_event[
                            "closed_candle"
                        ] = candle_dict(
                            closed
                        )

                        agent.candle_closed(
                            closed.track_id,
                            closed.bullish,
                        )

                        audit.record(
                            "CANDLE_CLOSED",
                            track_id=(
                                closed.track_id
                            ),
                            state="CLOSED",
                            direction=(
                                "BULL"
                                if closed.bullish
                                else "BEAR"
                            ),
                            vision_confidence=(
                                f"{closed.confidence:.4f}"
                            ),
                            tracking_age=(
                                closed.track_age
                            ),
                            tracking_stability=(
                                f"{tracking.tracking_stability:.4f}"
                            ),
                            detection_quality=(
                                f"{detection.quality:.4f}"
                            ),
                        )

                last_current_track = (
                    current_track
                )

                # -------------------------------------------
                # Agent state.
                # -------------------------------------------
                agent_state = (
                    agent.update_context(
                        chart_locked=True,
                        chart_confidence=(
                            chart.confidence
                        ),
                        candles=(
                            detection.candles
                        ),
                        tracking_stability=(
                            tracking.tracking_stability
                        ),
                        current_track_id=(
                            current_track
                        ),
                        signal=signal,
                        horizon_seconds=(
                            clock.timeframe_seconds
                        ),
                    )
                )

                # -------------------------------------------
                # Performance / adaptive FPS.
                # -------------------------------------------
                total_ms = (
                    time.perf_counter()
                    - cycle
                ) * 1000.0

                if total_ms > 230:
                    fps = max(
                        config.min_fps,
                        fps - 0.5,
                    )
                elif total_ms < 110:
                    fps = min(
                        config.max_fps,
                        fps + 0.25,
                    )

                payload = {
                    "type": "frame",
                    "version": (
                        config.version
                    ),
                    "frame_id": frame_id,
                    "window_rect": list(
                        rect
                    ),
                    "capture_region": {
                        "left": region.left,
                        "top": region.top,
                        "width": region.width,
                        "height": region.height,
                        "right": region.right,
                        "bottom": region.bottom,
                    },
                    "chart": {
                        "locked": True,
                        "confidence": float(
                            chart.confidence
                        ),
                        "method": (
                            chart.method
                        ),
                        "left": chart.left,
                        "top": chart.top,
                        "right": chart.right,
                        "bottom": chart.bottom,
                        "grid_horizontal": (
                            chart.grid_horizontal
                        ),
                        "grid_vertical": (
                            chart.grid_vertical
                        ),
                        "price_axis_x": (
                            chart.price_axis_x
                        ),
                        "time_axis_y": (
                            chart.time_axis_y
                        ),
                    },
                    "detected_count": len(
                        detection.candles
                    ),
                    "detection_quality": float(
                        detection.quality
                    ),
                    "tracking_stability": float(
                        tracking.tracking_stability
                    ),
                    "stable_tracks": int(
                        tracking.stable_tracks
                    ),
                    "new_tracks": int(
                        tracking.new_tracks
                    ),
                    "recovered_tracks": int(
                        tracking.recovered_tracks
                    ),
                    "current_track_id": int(
                        tracking.current_track_id
                    ),
                    "candles": [
                        candle_dict(
                            c
                        )
                        for c
                        in detection.candles
                    ],
                    "signal": signal_dict(
                        signal
                    ),
                    "agent": {
                        "status": (
                            agent_state.status
                        ),
                        "prediction": (
                            agent_state.prediction
                        ),
                        "up_probability": (
                            agent_state.up_probability
                        ),
                        "down_probability": (
                            agent_state.down_probability
                        ),
                        "confidence": (
                            agent_state.confidence
                        ),
                        "agreement": (
                            agent_state.agreement
                        ),
                        "signal_churn": (
                            agent_state.signal_churn
                        ),
                        "recent_accuracy": (
                            agent_state.recent_accuracy
                        ),
                    },
                    "clock": {
                        "start": (
                            clock.formatted()[0]
                        ),
                        "end": (
                            clock.formatted()[1]
                        ),
                        "remaining": (
                            clock.formatted()[2]
                        ),
                    },
                    "health": {
                        "capture_backend": (
                            capture.backend_status()
                        ),
                        "capture_ms": round(
                            capture_ms,
                            1,
                        ),
                        "chart_lock_ms": round(
                            lock_ms,
                            1,
                        ),
                        "detect_ms": round(
                            detection_ms,
                            1,
                        ),
                        "track_ms": round(
                            tracking_ms,
                            1,
                        ),
                        "analysis_ms": round(
                            analysis_ms,
                            1,
                        ),
                        "total_ms": round(
                            total_ms,
                            1,
                        ),
                        "effective_fps": round(
                            fps,
                            2,
                        ),
                    },
                    "candle_event": (
                        candle_event
                    ),
                }

                sender.send(
                    payload
                )

                elapsed = (
                    time.perf_counter()
                    - cycle
                )

                time.sleep(
                    max(
                        0.02,
                        1.0 / fps
                        - elapsed,
                    )
                )

            except (
                BrokenPipeError,
                ConnectionResetError,
                ConnectionAbortedError,
            ):
                return 12

            except Exception:
                log_error(
                    traceback.format_exc()
                )

                sender.send(
                    {
                        "type": "frame_error",
                        "frame_id": frame_id,
                        "error": traceback.format_exc(),
                    },
                    priority=True,
                )

                time.sleep(
                    0.35
                )

    finally:
        sender.close()


if __name__ == "__main__":
    raise SystemExit(
        run_self_test()
    )
