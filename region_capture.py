from __future__ import annotations

import traceback

import numpy as np

from region_config import CaptureRegion


class RegionCapture:
    """
    Robust Windows desktop-region capture.

    Backend order:
      1. Pillow ImageGrab
      2. MSS

    The backend is initialized lazily. A capture/backend failure never
    escapes as an initialization exception; the next capture attempt can
    switch to the alternate backend.
    """

    def __init__(self):
        self.backend_name = "UNINITIALIZED"
        self.backend = None
        self.last_error = ""
        self.backend_failures = 0

    def _load_pillow(self):
        from PIL import ImageGrab

        self.backend = ImageGrab
        self.backend_name = "PILLOW"

    def _load_mss(self):
        import mss

        self.backend = mss.mss()
        self.backend_name = "MSS"

    def _ensure_backend(self):
        if self.backend is not None:
            return

        errors = []

        try:
            self._load_pillow()
            return
        except Exception:
            errors.append(
                "PILLOW:\n"
                + traceback.format_exc()
            )

        try:
            self._load_mss()
            return
        except Exception:
            errors.append(
                "MSS:\n"
                + traceback.format_exc()
            )

        self.last_error = (
            "\n\n".join(errors)
        )

        raise RuntimeError(
            "No usable screen-capture backend is available.\n"
            + self.last_error
        )

    def _switch_backend(self):
        old = self.backend_name

        try:
            if old == "MSS" and self.backend is not None:
                self.backend.close()
        except Exception:
            pass

        self.backend = None
        self.backend_name = "UNINITIALIZED"

        if old == "PILLOW":
            try:
                self._load_mss()
                return
            except Exception:
                pass
        else:
            try:
                self._load_pillow()
                return
            except Exception:
                pass

        self.backend = None
        self.backend_name = "FAILED"

    def capture(
        self,
        region: CaptureRegion,
    ):
        if (
            region.width <= 0
            or region.height <= 0
        ):
            raise ValueError(
                "Capture region dimensions must be positive."
            )

        self._ensure_backend()

        try:
            if self.backend_name == "PILLOW":
                image = self.backend.grab(
                    bbox=(
                        int(region.left),
                        int(region.top),
                        int(region.right),
                        int(region.bottom),
                    ),
                    all_screens=True,
                )

                frame = np.asarray(
                    image.convert(
                        "RGB"
                    )
                )[:, :, ::-1].copy()

            elif self.backend_name == "MSS":
                shot = self.backend.grab(
                    {
                        "left": int(region.left),
                        "top": int(region.top),
                        "width": int(region.width),
                        "height": int(region.height),
                    }
                )

                frame = (
                    np.asarray(
                        shot
                    )[:, :, :3][:, :, ::-1]
                    .copy()
                )

            else:
                raise RuntimeError(
                    "Capture backend is not ready."
                )

            if (
                frame.shape[1]
                != region.width
                or frame.shape[0]
                != region.height
            ):
                raise RuntimeError(
                    "Captured frame size does not match "
                    f"1900x850 region. "
                    f"Got {frame.shape[1]}x{frame.shape[0]}."
                )

            self.backend_failures = 0

            return frame

        except Exception:
            self.backend_failures += 1
            self.last_error = (
                traceback.format_exc()
            )

            # Make the next attempt use the alternate backend.
            self._switch_backend()

            raise

    def backend_status(self):
        return {
            "backend": self.backend_name,
            "failures": int(
                self.backend_failures
            ),
            "last_error": self.last_error,
        }
