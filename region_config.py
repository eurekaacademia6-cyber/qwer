from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CaptureRegion:
    left: int = 0
    top: int = 0
    width: int = 1900
    height: int = 850

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    def as_dict(self):
        return {
            "left": int(self.left),
            "top": int(self.top),
            "width": int(self.width),
            "height": int(self.height),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            left=int(data.get("left", 0)),
            top=int(data.get("top", 0)),
            width=int(data.get("width", 1900)),
            height=int(data.get("height", 850)),
        )


def region_path() -> Path:
    folder = (
        Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        / "QuotexVisionAI"
        / "runtime"
    )
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "capture_region.json"


def save_region(region: CaptureRegion):
    path = region_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(region.as_dict(), indent=2),
        encoding="utf-8",
    )
    tmp.replace(path)


def load_region(default=None):
    if default is None:
        default = CaptureRegion()

    path = region_path()

    try:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )
        return CaptureRegion.from_dict(data)
    except Exception:
        save_region(default)
        return default
