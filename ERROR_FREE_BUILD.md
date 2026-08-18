# Quotex Vision AI 7.1 — Error-Free Build Baseline

The live input is the user's 1900×850 screen region. The build pipeline
now validates the complete internal Python module graph rather than checking
only a handful of imports.

Additional gates:
- all modules import
- ten-pattern candlestick engine imports and executes
- 1900x850 region
- chart lock
- capture backend
- agent memory/gating
- guardian supervisor
- worker runtime construction
- worker self-test
- GUI startup
- all three executables
- installer source directories
- packaged worker

No guarantee can be made against Windows terminating a native process due
to a driver or OS fault, but ordinary Python dependency/runtime mistakes
should be caught before the installer is produced.
