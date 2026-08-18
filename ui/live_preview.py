from __future__ import annotations

import time
import traceback

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPen, QColor, QFont
from PySide6.QtWidgets import QLabel

from region_capture import RegionCapture
from region_config import CaptureRegion


class LivePreview(QLabel):
    """
    Visible proof that the exact 1900x850 desktop region is being captured.

    This is deliberately independent of the analysis worker. A worker fault
    must not result in a blank/unknown capture area in the GUI.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumHeight(430)
        self.setAlignment(
            Qt.AlignCenter
        )
        self.setStyleSheet(
            "background:#08141f;"
            "color:white;"
        )

        self.capture = RegionCapture()
        self.region = CaptureRegion(
            width=1900,
            height=850,
        )

        self.running = False
        self.last_frame = None
        self.last_error = ""
        self.frames = 0
        self.last_frame_time = 0.0
        self.fps = 0.0

        self.candles = []
        self.agent = {}
        self.status = "PREVIEW STOPPED"

        self.timer = QTimer(
            self
        )
        self.timer.timeout.connect(
            self._tick
        )
        self.timer.setInterval(
            200
        )

    def set_region(
        self,
        region: CaptureRegion,
    ):
        self.region = region

    def start(
        self,
    ):
        self.running = True
        self.status = (
            "LIVE CAPTURE • 1900×850"
        )
        self.timer.start()

    def stop(
        self,
    ):
        self.running = False
        self.timer.stop()
        self.status = "PREVIEW STOPPED"
        self.update()

    def set_analysis(
        self,
        candles,
        agent,
    ):
        self.candles = list(
            candles or []
        )
        self.agent = dict(
            agent or {}
        )
        self.update()

    def _tick(self):
        if not self.running:
            return

        started = time.perf_counter()

        try:
            frame = self.capture.capture(
                self.region
            )

            self.last_frame = frame
            self.last_error = ""

            now = time.monotonic()

            if self.last_frame_time:
                dt = (
                    now
                    - self.last_frame_time
                )

                if dt > 0:
                    instant = 1.0 / dt

                    self.fps = (
                        instant
                        if self.fps <= 0
                        else (
                            0.75
                            * self.fps
                            + 0.25
                            * instant
                        )
                    )

            self.last_frame_time = now
            self.frames += 1
            self.status = (
                "LIVE • "
                f"{self.region.width}×{self.region.height} • "
                f"{self.fps:.1f} FPS"
            )

        except Exception:
            self.last_error = (
                traceback.format_exc()
            )

            self.status = (
                "CAPTURE ERROR • "
                + self.capture.backend_status()
                .get(
                    "backend",
                    "UNKNOWN",
                )
            )

        self.update()

    def paintEvent(
        self,
        event,
    ):
        painter = QPainter(
            self
        )
        painter.setRenderHint(
            QPainter.SmoothPixmapTransform
        )

        rect = self.rect()

        if self.last_frame is not None:
            h, w = (
                self.last_frame.shape[:2]
            )

            qimg = QImage(
                self.last_frame.data,
                w,
                h,
                self.last_frame.strides[0],
                QImage.Format_BGR888,
            )

            scaled = qimg.scaled(
                rect.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )

            x = (
                rect.width()
                - scaled.width()
            ) // 2

            y = (
                rect.height()
                - scaled.height()
            ) // 2

            painter.drawImage(
                x,
                y,
                scaled,
            )

            # Overlay analysis boxes using the same scale.
            sx = (
                scaled.width()
                / max(
                    1,
                    self.region.width,
                )
            )
            sy = (
                scaled.height()
                / max(
                    1,
                    self.region.height,
                )
            )

            ox = x
            oy = y

            for candle in self.candles:
                try:
                    left = (
                        int(
                            candle.get(
                                "body_left",
                                0,
                            )
                        )
                        * sx
                        + ox
                    )

                    right = (
                        int(
                            candle.get(
                                "body_right",
                                0,
                            )
                        )
                        * sx
                        + ox
                    )

                    top = (
                        int(
                            candle.get(
                                "high",
                                0,
                            )
                        )
                        * sy
                        + oy
                    )

                    bottom = (
                        int(
                            candle.get(
                                "low",
                                0,
                            )
                        )
                        * sy
                        + oy
                    )

                    current = bool(
                        candle.get(
                            "is_current",
                            False,
                        )
                    )

                    color = (
                        QColor(
                            255,
                            215,
                            0,
                            245,
                        )
                        if current
                        else (
                            QColor(
                                0,
                                255,
                                120,
                                220,
                            )
                            if candle.get(
                                "bullish",
                                False,
                            )
                            else QColor(
                                255,
                                80,
                                80,
                                220,
                            )
                        )
                    )

                    painter.setPen(
                        QPen(
                            color,
                            2 if not current else 3,
                        )
                    )

                    painter.setBrush(
                        Qt.NoBrush
                    )

                    painter.drawRect(
                        int(left),
                        int(top),
                        max(
                            3,
                            int(
                                right
                                - left
                                + 1
                            ),
                        ),
                        max(
                            5,
                            int(
                                bottom
                                - top
                                + 1
                            ),
                        ),
                    )

                    track = int(
                        candle.get(
                            "track_id",
                            -1,
                        )
                    )

                    painter.setFont(
                        QFont(
                            "Segoe UI",
                            8,
                            QFont.Bold,
                        )
                    )

                    painter.setPen(
                        QColor(
                            255,
                            255,
                            255,
                            240,
                        )
                    )

                    painter.drawText(
                        int(left),
                        max(
                            12,
                            int(top) - 2,
                        ),
                        (
                            f"T{track:03d} "
                            f"{float(candle.get('confidence',0))*100:.0f}%"
                        ),
                    )

                except Exception:
                    continue

        else:
            painter.fillRect(
                rect,
                QColor(
                    8,
                    20,
                    31,
                ),
            )

            painter.setPen(
                QColor(
                    255,
                    255,
                    255,
                )
            )

            painter.setFont(
                QFont(
                    "Segoe UI",
                    18,
                    QFont.Bold,
                )
            )

            painter.drawText(
                rect,
                Qt.AlignCenter,
                (
                    "LIVE FEED WAITING\n\n"
                    "Click START PREVIEW"
                ),
            )

        # Status banner.
        painter.setPen(
            Qt.NoPen
        )
        painter.setBrush(
            QColor(
                0,
                0,
                0,
                165,
            )
        )

        painter.drawRect(
            0,
            0,
            rect.width(),
            38,
        )

        painter.setPen(
            QColor(
                255,
                255,
                255,
            )
        )

        painter.setFont(
            QFont(
                "Segoe UI",
                10,
                QFont.Bold,
            )
        )

        painter.drawText(
            12,
            25,
            self.status,
        )

        agent_text = str(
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

        painter.drawText(
            max(
                400,
                rect.width() - 420,
            ),
            25,
            (
                f"NEXT: {agent_text}   "
                f"CONF {confidence:.0f}%"
            ),
        )

        if self.last_error:
            painter.setPen(
                QColor(
                    255,
                    100,
                    100,
                )
            )
            painter.setFont(
                QFont(
                    "Segoe UI",
                    9,
                )
            )

            painter.drawText(
                12,
                rect.height() - 18,
                "CAPTURE ERROR — "
                + self.last_error
                .splitlines()[-1][:150],
            )
