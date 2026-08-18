from __future__ import annotations
import importlib

MODULES = [
    "runtime_config",
    "agent_config",
    "agent_memory",
    "agent_brain",
    "audit",
    "region_config",
    "region_capture",
    "capture",
    "timing",
    "analysis.indicators",
    "analysis.patterns",
    "analysis.engine",
    "vision.models",
    "vision.detector",
    "vision.tracker",
    "vision.chart_lock",
    "ui.capture_frame",
    "ui.overlay",
    "ui.main_window",
    "worker_runtime",
    "worker_entry",
    "supervisor_entry",
]

for module in MODULES:
    importlib.import_module(module)
    print("IMPORT OK:", module)

print("ALL PROJECT MODULES IMPORT OK")
