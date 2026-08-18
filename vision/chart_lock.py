from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from agent_config import AgentConfig


@dataclass
class ChartRegion:
    left: int
    top: int
    right: int
    bottom: int
    confidence: float
    method: str
    grid_horizontal: int
    grid_vertical: int
    price_axis_x: Optional[int]
    time_axis_y: Optional[int]

    @property
    def width(self):
        return max(
            1,
            self.right - self.left,
        )

    @property
    def height(self):
        return max(
            1,
            self.bottom - self.top,
        )

    @property
    def roi_norm(self):
        return (
            self.left,
            self.top,
            self.right,
            self.bottom,
        )


class ChartLock:
    def __init__(
        self,
        config: AgentConfig | None = None,
    ):
        self.config = (
            config or AgentConfig()
        )
        self.last = None
        self.lock_age = 0

    def _scale_baseline(
        self,
        width,
        height,
    ):
        sx = (
            width
            / self.config.target_width
        )
        sy = (
            height
            / self.config.target_height
        )

        return ChartRegion(
            left=int(
                self.config.baseline_chart_left
                * sx
            ),
            top=int(
                self.config.baseline_chart_top
                * sy
            ),
            right=int(
                self.config.baseline_chart_right
                * sx
            ),
            bottom=int(
                self.config.baseline_chart_bottom
                * sy
            ),
            confidence=0.52,
            method="SCALED_BASELINE",
            grid_horizontal=0,
            grid_vertical=0,
            price_axis_x=None,
            time_axis_y=None,
        )

    def locate(
        self,
        frame_bgr,
    ):
        h, w = frame_bgr.shape[:2]

        baseline = self._scale_baseline(
            w,
            h,
        )

        # Work mostly inside the baseline chart area.
        left0 = max(
            0,
            baseline.left - int(w * 0.06),
        )
        top0 = max(
            0,
            baseline.top - int(h * 0.05),
        )
        right0 = min(
            w,
            baseline.right + int(w * 0.04),
        )
        bottom0 = min(
            h,
            baseline.bottom,
        )

        crop = frame_bgr[
            top0:bottom0,
            left0:right0,
        ]

        gray = cv2.cvtColor(
            crop,
            cv2.COLOR_BGR2GRAY,
        )
        gray = cv2.GaussianBlur(
            gray,
            (5, 5),
            0,
        )

        edge = cv2.Canny(
            gray,
            35,
            110,
        )

        h_profile = (
            edge.mean(axis=1)
        )
        v_profile = (
            edge.mean(axis=0)
        )

        h_threshold = (
            np.percentile(
                h_profile,
                84,
            )
            if h_profile.size
            else 0
        )
        v_threshold = (
            np.percentile(
                v_profile,
                84,
            )
            if v_profile.size
            else 0
        )

        h_idx = np.where(
            h_profile
            >= h_threshold
        )[0]
        v_idx = np.where(
            v_profile
            >= v_threshold
        )[0]

        h_count = len(
            self._cluster(
                h_idx
            )
        )
        v_count = len(
            self._cluster(
                v_idx
            )
        )

        # Price rail tends to be a strong vertical line on the right.
        search = v_profile[
            int(
                len(v_profile) * 0.78
            ):
        ]

        price_axis = None
        if search.size:
            i = int(
                np.argmax(search)
            )
            strength = float(
                search[i]
            )
            if strength >= 5.0:
                price_axis = (
                    left0
                    + int(
                        len(v_profile)
                        * 0.78
                    )
                    + i
                )

        left = baseline.left
        top = baseline.top
        right = baseline.right
        bottom = baseline.bottom

        # Mild geometry adjustment from detected rails.
        if v_count >= 4:
            x_candidates = [
                left0 + int(x)
                for x in self._cluster(
                    v_idx
                )
            ]
            interior = [
                x for x in x_candidates
                if left0 + 40 <= x <= right0 - 80
            ]
            if interior:
                left = int(
                    np.percentile(
                        interior,
                        5,
                    )
                )
                right_candidate = int(
                    np.percentile(
                        interior,
                        92,
                    )
                )
                right = max(
                    right,
                    right_candidate,
                )

        if h_count >= 4:
            y_candidates = [
                top0 + int(y)
                for y in self._cluster(
                    h_idx
                )
            ]
            interior = [
                y for y in y_candidates
                if top0 + 40 <= y <= bottom0 - 20
            ]
            if interior:
                top = min(
                    top,
                    int(
                        np.percentile(
                            interior,
                            5,
                        )
                    ),
                )
                bottom = max(
                    bottom,
                    int(
                        np.percentile(
                            interior,
                            92,
                        )
                    ),
                )

        left = max(
            0,
            min(
                left,
                w - 200,
            ),
        )
        top = max(
            0,
            min(
                top,
                h - 150,
            ),
        )
        right = max(
            left + 400,
            min(
                right,
                w,
            ),
        )
        bottom = max(
            top + 250,
            min(
                bottom,
                h,
            ),
        )

        line_score = min(
            1.0,
            0.55
            * min(
                1.0,
                h_count / 8.0,
            )
            + 0.35
            * min(
                1.0,
                v_count / 8.0,
            )
            + (
                0.10
                if price_axis is not None
                else 0.0
            ),
        )

        confidence = min(
            0.98,
            0.52
            + 0.42 * line_score,
        )

        result = ChartRegion(
            left=int(left),
            top=int(top),
            right=int(right),
            bottom=int(bottom),
            confidence=float(
                confidence
            ),
            method=(
                "QUOTEX_GRID"
                if line_score >= 0.45
                else "SCALED_BASELINE"
            ),
            grid_horizontal=h_count,
            grid_vertical=v_count,
            price_axis_x=price_axis,
            time_axis_y=bottom,
        )

        # Hysteresis prevents the ROI from jumping around between frames.
        if (
            self.last is not None
            and self.lock_age >= 2
        ):
            movement = max(
                abs(
                    result.left
                    - self.last.left
                ),
                abs(
                    result.top
                    - self.last.top
                ),
                abs(
                    result.right
                    - self.last.right
                ),
                abs(
                    result.bottom
                    - self.last.bottom
                ),
            )

            if movement > 100:
                result = ChartRegion(
                    left=self.last.left,
                    top=self.last.top,
                    right=self.last.right,
                    bottom=self.last.bottom,
                    confidence=min(
                        result.confidence,
                        self.last.confidence,
                    ),
                    method="STABLE_LOCK",
                    grid_horizontal=h_count,
                    grid_vertical=v_count,
                    price_axis_x=(
                        price_axis
                        or self.last.price_axis_x
                    ),
                    time_axis_y=bottom,
                )

        self.last = result

        if (
            result.confidence
            >= self.config.chart_lock_confidence
        ):
            self.lock_age += 1
        else:
            self.lock_age = max(
                0,
                self.lock_age - 1,
            )

        return result

    @staticmethod
    def _cluster(
        values,
        gap=4,
    ):
        values = [
            int(x)
            for x in values
        ]

        if not values:
            return []

        groups = [
            [values[0]]
        ]

        for value in values[1:]:
            if (
                value
                - groups[-1][-1]
                <= gap
            ):
                groups[-1].append(
                    value
                )
            else:
                groups.append(
                    [value]
                )

        return [
            int(
                np.mean(
                    group
                )
            )
            for group in groups
        ]
