from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget


if sys.platform == "win32":
    user32 = ctypes.windll.user32

    GWL_EXSTYLE = -20
    WS_EX_LAYERED = 0x00080000
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_TOOLWINDOW = 0x00000080
    WDA_EXCLUDEFROMCAPTURE = 0x00000011


class CaptureFrame(QWidget):
    DEFAULT_WIDTH = 1900
    DEFAULT_HEIGHT = 850
    MIN_WIDTH = 320
    MIN_HEIGHT = 180

    def __init__(
        self,
        width=DEFAULT_WIDTH,
        height=DEFAULT_HEIGHT,
    ):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool,
        )

        self.set_region_size(
            width,
            height,
        )

        self.setAttribute(
            Qt.WA_TranslucentBackground,
            True,
        )
        self.setAttribute(
            Qt.WA_ShowWithoutActivating,
            True,
        )

        self.locked = False
        self.dragging = False
        self.drag_offset = QPoint()

        self.candles = []
        self.agent = {}
        self.chart = {}
        self.last_frame = 0
        self.capture_message = "CAPTURE FRAME"

        self._apply_windows_capture_exclusion(
            True
        )
        self._set_click_through(
            False
        )

    def set_region_size(
        self,
        width,
        height,
    ):
        width = max(
            self.MIN_WIDTH,
            int(width),
        )
        height = max(
            self.MIN_HEIGHT,
            int(height),
        )

        self.setFixedSize(
            width,
            height,
        )

        self.update()

    def _apply_windows_capture_exclusion(
        self,
        enabled,
    ):
        if sys.platform != "win32":
            return

        try:
            user32.SetWindowDisplayAffinity(
                int(self.winId()),
                WDA_EXCLUDEFROMCAPTURE
                if enabled
                else 0,
            )
        except Exception:
            pass

    def _set_click_through(
        self,
        enabled,
    ):
        if sys.platform != "win32":
            return

        try:
            hwnd = int(self.winId())

            style = user32.GetWindowLongW(
                hwnd,
                GWL_EXSTYLE,
            )

            style |= (
                WS_EX_LAYERED
                | WS_EX_TOOLWINDOW
            )

            if enabled:
                style |= WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT

            user32.SetWindowLongW(
                hwnd,
                GWL_EXSTYLE,
                style,
            )
        except Exception:
            pass

    def set_locked(
        self,
        locked,
    ):
        self.locked = bool(
            locked
        )

        self._set_click_through(
            self.locked
        )

        self.capture_message = (
            f"LIVE • CLICK-THROUGH • {self.width()}×{self.height()}"
            if self.locked
            else "PLACEMENT MODE • DRAG FRAME • 1900×850"
        )

        self.update()

    def set_tracking(
        self,
        candles,
        agent,
        chart,
        frame_id,
    ):
        self.candles = list(
            candles or []
        )
        self.agent = dict(
            agent or {}
        )
        self.chart = dict(
            chart or {}
        )
        self.last_frame = int(
            frame_id or 0
        )
        self.update()

    def mousePressEvent(
        self,
        event,
    ):
        if self.locked:
            event.ignore()
            return

        if (
            event.button()
            == Qt.LeftButton
        ):
            self.dragging = True
            self.drag_offset = (
                event.globalPosition()
                .toPoint()
                - self.frameGeometry().topLeft()
            )
            event.accept()
            return

        super().mousePressEvent(
            event
        )

    def mouseMoveEvent(
        self,
        event,
    ):
        if (
            self.dragging
            and not self.locked
        ):
            self.move(
                event.globalPosition()
                .toPoint()
                - self.drag_offset
            )
            event.accept()
            return

        super().mouseMoveEvent(
            event
        )

    def mouseReleaseEvent(
        self,
        event,
    ):
        if (
            event.button()
            == Qt.LeftButton
        ):
            self.dragging = False
            event.accept()
            return

        super().mouseReleaseEvent(
            event
        )

    def paintEvent(
        self,
        _event,
    ):
        painter = QPainter(
            self
        )

        painter.setRenderHint(
            QPainter.Antialiasing
        )

        # -----------------------------------------------------
        # Capture boundary.
        # -----------------------------------------------------
        border_color = (
            QColor(
                0,
                220,
                255,
                220,
            )
            if not self.locked
            else QColor(
                0,
                255,
                120,
                210,
            )
        )

        painter.setPen(
            QPen(
                border_color,
                3,
            )
        )
        painter.setBrush(
            Qt.NoBrush
        )

        painter.drawRect(
            2,
            2,
            self.width() - 4,
            self.height() - 4,
        )

        # -----------------------------------------------------
        # Candle boxes.
        # -----------------------------------------------------
        for candle in self.candles:
            try:
                left = int(
                    candle.get(
                        "body_left",
                        0,
                    )
                )
                right = int(
                    candle.get(
                        "body_right",
                        left + 2,
                    )
                )
                top = int(
                    candle.get(
                        "high",
                        candle.get(
                            "body_top",
                            0,
                        ),
                    )
                )
                bottom = int(
                    candle.get(
                        "low",
                        candle.get(
                            "body_bottom",
                            top + 3,
                        ),
                    )
                )

                width = max(
                    3,
                    right - left + 1,
                )
                height = max(
                    6,
                    bottom - top + 1,
                )

                current = bool(
                    candle.get(
                        "is_current",
                        False,
                    )
                )

                confidence = (
                    float(
                        candle.get(
                            "confidence",
                            0,
                        )
                    )
                    * 100.0
                )

                if current:
                    color = QColor(
                        255,
                        210,
                        0,
                        235,
                    )
                    line_width = 4
                elif candle.get(
                    "bullish",
                    False,
                ):
                    color = QColor(
                        0,
                        255,
                        120,
                        220,
                    )
                    line_width = 2
                else:
                    color = QColor(
                        255,
                        90,
                        90,
                        220,
                    )
                    line_width = 2

                painter.setPen(
                    QPen(
                        color,
                        line_width,
                    )
                )
                painter.setBrush(
                    Qt.NoBrush
                )

                painter.drawRect(
                    left,
                    top,
                    width,
                    height,
                )

                track = int(
                    candle.get(
                        "track_id",
                        -1,
                    )
                )

                label = (
                    f"T{track:03d} "
                    f"{confidence:.0f}%"
                )

                painter.setFont(
                    QFont(
                        "Segoe UI",
                        9,
                        QFont.Bold,
                    )
                )
                painter.setPen(
                    QColor(
                        255,
                        255,
                        255,
                        245,
                    )
                )
                painter.drawText(
                    left,
                    max(
                        12,
                        top - 3,
                    ),
                    label,
                )

            except Exception:
                continue

        # -----------------------------------------------------
        # Top-left status.
        # -----------------------------------------------------
        painter.setPen(
            Qt.NoPen
        )
        painter.setBrush(
            QColor(
                5,
                15,
                25,
                200,
            )
        )
        painter.drawRoundedRect(
            18,
            12,
            560,
            44,
            8,
            8,
        )

        painter.setPen(
            QColor(
                255,
                255,
                255,
                245,
            )
        )

        painter.setFont(
            QFont(
                "Segoe UI",
                10,
                QFont.Bold,
            )
        )

        lock_text = (
            "LOCKED"
            if self.chart.get(
                "locked",
                False,
            )
            else "SCANNING"
        )

        status = (
            f"{self.capture_message}  |  "
            f"CHART {lock_text}  |  "
            f"FRAME {self.last_frame}"
        )

        painter.drawText(
            30,
            40,
            status,
        )

        # -----------------------------------------------------
        # Agent status top-right.
        # -----------------------------------------------------
        prediction = str(
            self.agent.get(
                "prediction",
                "WAITING",
            )
        )

        confidence = (
            float(
                self.agent.get(
                    "confidence",
                    0,
                )
            )
            * 100.0
        )

        painter.setPen(
            QColor(
                255,
                220,
                60,
                250,
            )
        )

        painter.setFont(
            QFont(
                "Segoe UI",
                14,
                QFont.Bold,
            )
        )

        painter.drawText(
            max(
                700,
                self.width() - 650,
            ),
            42,
            (
                f"NEXT: {prediction}   "
                f"CONF {confidence:.0f}%"
            ),
        )
