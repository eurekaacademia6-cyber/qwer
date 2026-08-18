from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtNetwork import QHostAddress, QTcpServer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from agent_config import AgentConfig
from region_config import CaptureRegion, load_region, save_region
from ui.capture_frame import CaptureFrame
from ui.live_preview import LivePreview


APP_QSS = """
QWidget {
    background: #070b12;
    color: #f6f8fb;
    font-family: "Segoe UI";
}

QMainWindow {
    background: #070b12;
}

QFrame#glassCard, QGroupBox#glassCard {
    background: rgba(255,255,255,0.055);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 22px;
}

QLabel#title {
    font-size: 30px;
    font-weight: 800;
    color: #ffffff;
}

QLabel#subtitle {
    font-size: 13px;
    color: rgba(255,255,255,0.60);
}

QLabel#sectionTitle {
    font-size: 12px;
    font-weight: 700;
    color: rgba(255,255,255,0.72);
    letter-spacing: 1px;
}

QLabel#value {
    font-size: 18px;
    font-weight: 700;
}

QLabel#smallValue {
    font-size: 12px;
    color: rgba(255,255,255,0.70);
}

QPushButton {
    border: 1px solid rgba(255,255,255,0.15);
    border-radius: 14px;
    padding: 11px 16px;
    background: rgba(255,255,255,0.07);
    color: #ffffff;
    font-weight: 700;
}

QPushButton:hover {
    background: rgba(255,255,255,0.13);
}

QPushButton#primary {
    background: rgba(0, 190, 255, 0.22);
    border: 1px solid rgba(0, 210, 255, 0.42);
}

QPushButton#success {
    background: rgba(50, 220, 135, 0.19);
    border: 1px solid rgba(50, 220, 135, 0.38);
}

QPushButton#danger {
    background: rgba(255, 80, 100, 0.18);
    border: 1px solid rgba(255, 80, 100, 0.36);
}

QSpinBox, QLineEdit {
    min-height: 38px;
    padding: 0 10px;
    border-radius: 11px;
    border: 1px solid rgba(255,255,255,0.12);
    background: rgba(255,255,255,0.05);
    color: white;
}

QTableWidget {
    background: rgba(255,255,255,0.03);
    border: none;
    border-radius: 14px;
    gridline-color: rgba(255,255,255,0.06);
}

QHeaderView::section {
    background: rgba(255,255,255,0.06);
    color: rgba(255,255,255,0.68);
    border: none;
    padding: 7px;
    font-weight: 700;
}

QScrollBar:vertical {
    width: 10px;
    background: transparent;
}
QScrollBar::handle:vertical {
    background: rgba(255,255,255,0.15);
    border-radius: 5px;
}
"""


def glass_card(title, color_rgba, parent=None):
    card = QFrame(parent)
    card.setObjectName("glassCard")
    card.setStyleSheet(
        f"""
        QFrame#glassCard {{
            background: {color_rgba};
            border: 1px solid rgba(255,255,255,0.13);
            border-radius: 22px;
        }}
        """
    )
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 14, 16, 14)
    title_label = QLabel(title.upper())
    title_label.setObjectName("sectionTitle")
    lay.addWidget(title_label)
    return card, lay


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Quotex Vision AI — Apple Glass")
        self.resize(1440, 960)
        self.setMinimumSize(1180, 780)
        self.setStyleSheet(APP_QSS)

        self.config = AgentConfig()
        self.running = False
        self.worker = None
        self.worker_socket = None
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._accept_worker)
        self.rx_buffer = b""

        self.region = load_region(
            CaptureRegion(
                left=0,
                top=0,
                width=1900,
                height=850,
            )
        )

        self.frame = CaptureFrame(
            self.region.width,
            self.region.height,
        )
        self.frame.move(
            self.region.left,
            self.region.top,
        )

        self.preview = LivePreview()
        self.last_message = time.monotonic()
        self.restart_count = 0
        self.last_frame = 0

        self._build_ui()

        self.poller = QTimer(self)
        self.poller.timeout.connect(self._sync_region)
        self.poller.start(250)

        self.watchdog = QTimer(self)
        self.watchdog.timeout.connect(self._watchdog)
        self.watchdog.start(1000)

    def _label(self, text, object_name="smallValue"):
        label = QLabel(text)
        label.setObjectName(object_name)
        return label

    def _build_ui(self):
        root = QWidget()
        main = QVBoxLayout(root)
        main.setContentsMargins(22, 18, 22, 18)
        main.setSpacing(14)

        # Header
        header = QHBoxLayout()
        left = QVBoxLayout()
        title = QLabel("QUOTEX VISION AI")
        title.setObjectName("title")
        subtitle = QLabel(
            "Live market vision • glass interface • screen-driven analysis"
        )
        subtitle.setObjectName("subtitle")
        left.addWidget(title)
        left.addWidget(subtitle)
        header.addLayout(left)
        header.addStretch()

        self.live_pill = QLabel("● READY")
        self.live_pill.setStyleSheet(
            """
            QLabel {
                padding: 9px 14px;
                border-radius: 14px;
                background: rgba(255,255,255,0.06);
                color: rgba(255,255,255,0.86);
                font-weight: 800;
            }
            """
        )
        header.addWidget(self.live_pill)
        main.addLayout(header)

        # Main live feed
        feed_card, feed_layout = glass_card(
            "Live Feed",
            "rgba(0,170,255,0.075)",
        )

        feed_controls = QHBoxLayout()
        self.show_frame_btn = QPushButton("SHOW AREA")
        self.show_frame_btn.setObjectName("primary")
        self.show_frame_btn.clicked.connect(self.show_frame)

        self.lock_btn = QPushButton("LOCK")
        self.lock_btn.clicked.connect(self.toggle_lock)

        self.start_btn = QPushButton("START LIVE")
        self.start_btn.setObjectName("success")
        self.start_btn.clicked.connect(self.start_live)

        self.stop_btn = QPushButton("STOP")
        self.stop_btn.setObjectName("danger")
        self.stop_btn.clicked.connect(self.stop_live)

        for btn in (
            self.show_frame_btn,
            self.lock_btn,
            self.start_btn,
            self.stop_btn,
        ):
            feed_controls.addWidget(btn)

        feed_controls.addStretch()
        self.feed_status = QLabel("PREVIEW STOPPED")
        self.feed_status.setObjectName("smallValue")
        feed_controls.addWidget(self.feed_status)
        feed_layout.addLayout(feed_controls)
        feed_layout.addWidget(self.preview)

        main.addWidget(feed_card, 3)

        # Current candle + decision
        top_cards = QHBoxLayout()
        top_cards.setSpacing(14)

        current_card, current_lay = glass_card(
            "Current Candle",
            "rgba(150,90,255,0.11)",
        )
        self.current_main = self._label("WAITING", "value")
        self.current_detail = self._label(
            "Track — • Direction — • Age —",
        )
        current_lay.addWidget(self.current_main)
        current_lay.addWidget(self.current_detail)
        top_cards.addWidget(current_card, 1)

        decision_card, decision_lay = glass_card(
            "AI Decision",
            "rgba(255,188,50,0.11)",
        )
        self.decision_main = self._label("NO TRADE", "value")
        self.decision_main.setStyleSheet(
            "font-size:28px;font-weight:900;color:#ffd24a;"
        )
        self.decision_detail = self._label(
            "UP 50% • DOWN 50%",
        )
        self.decision_reason = self._label(
            "Waiting for a stable chart.",
        )
        decision_lay.addWidget(self.decision_main)
        decision_lay.addWidget(self.decision_detail)
        decision_lay.addWidget(self.decision_reason)
        top_cards.addWidget(decision_card, 1)
        main.addLayout(top_cards)

        # Analytics cards: each distinct glass color
        analytics = QHBoxLayout()
        analytics.setSpacing(12)

        self.analytics_cards = {}
        palette = [
            ("Momentum", "rgba(70,120,255,0.10)"),
            ("Trend", "rgba(60,205,130,0.09)"),
            ("Volatility", "rgba(255,145,55,0.10)"),
            ("Levels", "rgba(255,80,145,0.09)"),
            ("Patterns", "rgba(150,100,255,0.10)"),
        ]

        for name, bg in palette:
            card, lay = glass_card(name, bg)
            value = self._label("—", "value")
            detail = self._label("—")
            lay.addWidget(value)
            lay.addWidget(detail)
            self.analytics_cards[name] = (value, detail)
            analytics.addWidget(card, 1)

        main.addLayout(analytics)

        # Capture controls
        control_card, control_lay = glass_card(
            "Capture Region",
            "rgba(255,255,255,0.045)",
        )
        cap_grid = QGridLayout()

        cap_grid.addWidget(self._label("X"), 0, 0)
        self.x_spin = QSpinBox()
        self.x_spin.setRange(-10000, 10000)
        self.x_spin.setValue(self.region.left)
        self.x_spin.valueChanged.connect(self._position_changed)
        cap_grid.addWidget(self.x_spin, 0, 1)

        cap_grid.addWidget(self._label("Y"), 0, 2)
        self.y_spin = QSpinBox()
        self.y_spin.setRange(-10000, 10000)
        self.y_spin.setValue(self.region.top)
        self.y_spin.valueChanged.connect(self._position_changed)
        cap_grid.addWidget(self.y_spin, 0, 3)

        cap_grid.addWidget(self._label("Width"), 0, 4)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(320, 10000)
        self.width_spin.setValue(self.region.width)
        cap_grid.addWidget(self.width_spin, 0, 5)

        cap_grid.addWidget(self._label("Height"), 0, 6)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(180, 10000)
        self.height_spin.setValue(self.region.height)
        cap_grid.addWidget(self.height_spin, 0, 7)

        self.apply_size_btn = QPushButton("APPLY SIZE")
        self.apply_size_btn.clicked.connect(self.apply_capture_size)
        cap_grid.addWidget(self.apply_size_btn, 0, 8)

        self.region_status = self._label(
            "Region: —",
        )
        cap_grid.addWidget(
            self.region_status,
            1,
            0,
            1,
            9,
        )
        control_lay.addLayout(cap_grid)
        main.addWidget(control_card)

        # Health strip
        health_card, health_lay = glass_card(
            "System Health",
            "rgba(80,185,255,0.06)",
        )
        self.health = {}
        health_grid = QGridLayout()

        for col, name in enumerate(
            [
                "Worker",
                "Capture Backend",
                "Chart",
                "Candles",
                "FPS",
                "Latency",
                "Frame",
                "Restarts",
            ]
        ):
            box = QVBoxLayout()
            label = self._label(name.upper())
            value = self._label("—", "value")
            box.addWidget(label)
            box.addWidget(value)
            cell = QWidget()
            cell.setLayout(box)
            health_grid.addWidget(cell, 0, col)
            self.health[name] = value

        health_lay.addLayout(health_grid)
        main.addWidget(health_card)

        # Candle tracker
        tracker_card, tracker_lay = glass_card(
            "Live Candle Tracker",
            "rgba(255,255,255,0.04)",
        )
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "TRACK",
                "STATE",
                "DIR",
                "VISION",
                "AGE",
                "WICK",
                "CURRENT",
            ]
        )
        tracker_lay.addWidget(self.table)
        main.addWidget(tracker_card, 2)

        self.setCentralWidget(root)

    # ---------- region ----------
    def show_frame(self):
        self.frame.move(
            self.x_spin.value(),
            self.y_spin.value(),
        )
        self.frame.show()
        self.frame.raise_()
        self._save_current_region()

    def toggle_lock(self):
        locked = not self.frame.locked
        self.frame.set_locked(locked)
        self.lock_btn.setText(
            "UNLOCK" if locked else "LOCK"
        )
        self._save_current_region()

    def apply_capture_size(self):
        width = max(
            320,
            int(self.width_spin.value()),
        )
        height = max(
            180,
            int(self.height_spin.value()),
        )

        self.frame.set_region_size(
            width,
            height,
        )

        self.region = CaptureRegion(
            left=self.frame.x(),
            top=self.frame.y(),
            width=width,
            height=height,
        )

        save_region(self.region)
        self.preview.set_region(self.region)

        self.region_status.setText(
            f"Region  {self.region.left},{self.region.top}  •  "
            f"{width} × {height}"
        )

    def _position_changed(self):
        if self.frame.locked:
            return
        self.frame.move(
            self.x_spin.value(),
            self.y_spin.value(),
        )
        self._save_current_region()

    def _sync_region(self):
        if not self.frame.isVisible():
            return
        pos = self.frame.frameGeometry().topLeft()

        self.x_spin.blockSignals(True)
        self.y_spin.blockSignals(True)
        self.width_spin.blockSignals(True)
        self.height_spin.blockSignals(True)

        self.x_spin.setValue(pos.x())
        self.y_spin.setValue(pos.y())
        self.width_spin.setValue(self.frame.width())
        self.height_spin.setValue(self.frame.height())

        self.x_spin.blockSignals(False)
        self.y_spin.blockSignals(False)
        self.width_spin.blockSignals(False)
        self.height_spin.blockSignals(False)

        self.region = CaptureRegion(
            left=pos.x(),
            top=pos.y(),
            width=self.frame.width(),
            height=self.frame.height(),
        )
        self.preview.set_region(self.region)
        self.region_status.setText(
            f"Region  {pos.x()},{pos.y()}  •  "
            f"{self.frame.width()} × {self.frame.height()}"
        )
        save_region(self.region)

    def _save_current_region(self):
        self.region = CaptureRegion(
            left=int(self.frame.x()),
            top=int(self.frame.y()),
            width=int(self.frame.width()),
            height=int(self.frame.height()),
        )
        save_region(self.region)
        self.preview.set_region(self.region)

    # ---------- preview ----------
    def start_preview(self):
        self.preview.set_region(self.region)
        self.preview.start()
        self.feed_status.setText("LIVE PREVIEW RUNNING")

    def stop_preview(self):
        self.preview.stop()
        self.feed_status.setText("PREVIEW STOPPED")

    # ---------- worker ----------
    def start_live(self):
        self.apply_capture_size()
        self.start_preview()
        self.show_frame()

        if not self.frame.locked:
            self.frame.set_locked(True)
            self.lock_btn.setText("UNLOCK")

        if self.running:
            return

        if not self.server.isListening():
            if not self.server.listen(QHostAddress.LocalHost):
                self.health["Worker"].setText("IPC ERROR")
                return

        self.running = True
        self._start_worker()

    def _worker_program(self):
        if getattr(sys, "frozen", False):
            exe = (
                Path(sys.executable).resolve().parent
                / "QuotexVisionAI-Guardian.exe"
            )
            return (
                str(exe),
                [
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(self.server.serverPort()),
                ],
            )

        return (
            sys.executable,
            [
                str(
                    Path(__file__).resolve().parent.parent
                    / "supervisor_entry.py"
                ),
                "--host",
                "127.0.0.1",
                "--port",
                str(self.server.serverPort()),
            ],
        )

    def _start_worker(self):
        if not self.running:
            return

        program, args = self._worker_program()

        if self.worker is not None:
            try:
                if self.worker.state() != QProcess.NotRunning:
                    return
            except Exception:
                pass

        self.worker = QProcess(self)
        self.worker.setProcessChannelMode(
            QProcess.SeparateChannels
        )
        self.worker.readyReadStandardError.connect(
            self._read_worker_error
        )
        self.worker.errorOccurred.connect(
            self._worker_error
        )
        self.worker.finished.connect(
            self._worker_finished
        )
        self.worker.start(program, args)

        self.health["Worker"].setText("STARTING GUARDIAN")

    def _accept_worker(self):
        while self.server.hasPendingConnections():
            self.worker_socket = (
                self.server.nextPendingConnection()
            )
            self.rx_buffer = b""
            self.worker_socket.readyRead.connect(
                self._read_socket
            )
            self.worker_socket.disconnected.connect(
                self._worker_disconnected
            )
            self.health["Worker"].setText(
                "GUARDIAN CONNECTED"
            )

    def _read_socket(self):
        if self.worker_socket is None:
            return

        self.rx_buffer += bytes(
            self.worker_socket.readAll()
        )

        while b"\n" in self.rx_buffer:
            raw, self.rx_buffer = self.rx_buffer.split(
                b"\n",
                1,
            )
            if not raw.strip():
                continue

            try:
                message = json.loads(
                    raw.decode(
                        "utf-8",
                        errors="replace",
                    )
                )
            except Exception:
                continue

            self.last_message = time.monotonic()
            self._handle_message(message)

    def _read_worker_error(self):
        if self.worker is None:
            return
        raw = bytes(
            self.worker.readAllStandardError()
        )
        if raw:
            self.health["Worker"].setText(
                "GUARDIAN ERROR"
            )

    def _worker_error(self, _error):
        self.health["Worker"].setText(
            "GUARDIAN ERROR"
        )

    def _worker_finished(self, exit_code, _exit_status):
        if self.running:
            self.health["Worker"].setText(
                f"GUARDIAN EXIT {exit_code}"
            )

    def _worker_disconnected(self):
        if self.running:
            self.health["Worker"].setText(
                "GUARDED • RECONNECTING"
            )

    def stop_live(self):
        self.preview.stop()
        self.running = False

        if self.worker is not None:
            try:
                self.worker.kill()
            except Exception:
                pass
            self.worker = None

        if self.worker_socket is not None:
            try:
                self.worker_socket.disconnectFromHost()
            except Exception:
                pass
            self.worker_socket = None

        self.health["Worker"].setText("STOPPED")
        self.feed_status.setText("LIVE PREVIEW STOPPED")

    # ---------- message / analysis ----------
    def _handle_message(self, message):
        kind = message.get("type")

        if kind == "worker_ready":
            self.health["Worker"].setText("LIVE")
            return

        if kind == "heartbeat":
            self.health["Worker"].setText("LIVE")
            return

        if kind == "status":
            chart = message.get("chart", {}) or {}
            self._update_chart(chart)
            return

        if kind == "capture_error":
            self.health["Capture Backend"].setText(
                str(
                    (
                        message.get("backend", {}) or {}
                    ).get("backend", "FAILED")
                )
            )
            return

        if kind == "frame":
            self._update_frame(message)

    def _update_chart(self, chart):
        locked = bool(chart.get("locked", False))
        self.health["Chart"].setText(
            "LOCKED" if locked else "SCANNING"
        )

    def _update_frame(self, message):
        candles = message.get("candles", []) or []
        current_id = int(
            message.get("current_track_id", -1)
        )
        current = next(
            (
                c for c in candles
                if int(c.get("track_id", -1)) == current_id
            ),
            None,
        )

        agent = message.get("agent", {}) or {}
        chart = message.get("chart", {}) or {}
        health = message.get("health", {}) or {}

        self._update_chart(chart)

        self.health["Capture Backend"].setText(
            str(
                (
                    health.get(
                        "capture_backend",
                        {},
                    )
                    or {}
                ).get(
                    "backend",
                    "—",
                )
            )
        )
        self.health["Candles"].setText(
            str(len(candles))
        )
        self.health["FPS"].setText(
            str(health.get("effective_fps", "—"))
        )
        self.health["Latency"].setText(
            f"{health.get('total_ms', '—')} ms"
        )
        self.health["Frame"].setText(
            str(message.get("frame_id", "—"))
        )
        self.health["Restarts"].setText(
            str(
                getattr(self, "restart_count", 0)
            )
        )

        if current is not None:
            direction = (
                "BULLISH"
                if current.get("bullish", False)
                else "BEARISH"
            )
            self.current_main.setText(
                f"T{current_id:03d}  •  {direction}"
            )
            self.current_detail.setText(
                "Vision "
                f"{float(current.get('confidence',0))*100:.0f}%"
                f"  •  Age {current.get('track_age',0)}"
                f"  •  Body {float(current.get('body_size_px',0)):.1f}px"
            )
        else:
            self.current_main.setText("WAITING")
            self.current_detail.setText(
                "Track — • Direction — • Age —"
            )

        prediction = str(
            agent.get("prediction", "NO TRADE")
        )
        up = float(agent.get("up_probability", 0.5))
        down = float(agent.get("down_probability", 0.5))
        conf = float(agent.get("confidence", 0.0))
        agreement = float(agent.get("agreement", 0.0))

        self.decision_main.setText(
            prediction
        )
        self.decision_main.setStyleSheet(
            (
                "font-size:28px;font-weight:900;color:#55e6a5;"
                if prediction == "UP"
                else (
                    "font-size:28px;font-weight:900;color:#ff7185;"
                    if prediction == "DOWN"
                    else
                    "font-size:28px;font-weight:900;color:#ffd24a;"
                )
            )
        )
        self.decision_detail.setText(
            f"UP {up*100:.1f}%  •  DOWN {down*100:.1f}%"
        )
        self.decision_reason.setText(
            f"Confidence {conf*100:.0f}%  •  Agreement {agreement*100:.0f}%"
        )

        signal = message.get("signal", {}) or {}
        diagnostics = signal.get(
            "diagnostics",
            {},
        ) or {}
        patterns = diagnostics.get(
            "patterns",
            [],
        ) or []

        # Momentum / Trend / Volatility / Levels / Patterns
        self.analytics_cards["Patterns"][0].setText(
            ", ".join(
                p.get("name", "")
                for p in patterns
            )
            or "NONE"
        )
        self.analytics_cards["Patterns"][1].setText(
            f"Detected {len(patterns)}"
        )

        comps = signal.get("components", []) or []
        comp = {c.get("name", ""): c for c in comps}

        self.analytics_cards["Momentum"][0].setText(
            str(
                comp.get("Momentum", {})
                .get("direction", "—")
            )
        )
        self.analytics_cards["Momentum"][1].setText(
            "RSI / MACD / Stoch / CCI"
        )

        self.analytics_cards["Trend"][0].setText(
            str(
                comp.get("Trend", {})
                .get("direction", "—")
            )
        )
        self.analytics_cards["Trend"][1].setText(
            "EMA / ADX / Ichimoku"
        )

        self.analytics_cards["Volatility"][0].setText(
            str(
                comp.get("Volatility", {})
                .get("direction", "—")
            )
        )
        self.analytics_cards["Volatility"][1].setText(
            "BB / ATR / regime"
        )

        self.analytics_cards["Levels"][0].setText(
            str(
                comp.get("Levels", {})
                .get("direction", "—")
            )
        )
        self.analytics_cards["Levels"][1].setText(
            "S/R / VWAP / Fib / Pivot"
        )

        self._update_table(candles)

        self.frame.set_tracking(
            candles,
            agent,
            chart,
            int(message.get("frame_id", 0)),
        )
        self.preview.set_analysis(
            candles,
            agent,
        )

        self.feed_status.setText(
            f"LIVE • {self.preview.fps:.1f} FPS • "
            f"{self.region.width}×{self.region.height}"
        )
        self.live_pill.setText("● LIVE")

    def _update_table(self, candles):
        self.table.setRowCount(len(candles))
        for row, candle in enumerate(candles):
            direction = (
                "BULL"
                if candle.get("bullish", False)
                else "BEAR"
            )
            wick = (
                f"{float(candle.get('upper_wick_px',0)):.0f}/"
                f"{float(candle.get('lower_wick_px',0)):.0f}"
            )
            values = [
                f"T{int(candle.get('track_id',-1)):03d}",
                str(candle.get("track_state", "")),
                direction,
                f"{float(candle.get('confidence',0))*100:.0f}%",
                str(candle.get("track_age", 0)),
                wick,
                "YES" if candle.get("is_current", False) else "",
            ]
            for col, value in enumerate(values):
                self.table.setItem(
                    row,
                    col,
                    QTableWidgetItem(value),
                )

    def _watchdog(self):
        if not self.running:
            return
        if time.monotonic() - self.last_message > 8.0:
            self.health["Worker"].setText(
                "GUARDIAN HEARTBEAT LOST"
            )

    def closeEvent(self, event):
        self.stop_live()
        try:
            self.server.close()
        except Exception:
            pass
        self.frame.hide()
        event.accept()


def launch():
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(launch())
