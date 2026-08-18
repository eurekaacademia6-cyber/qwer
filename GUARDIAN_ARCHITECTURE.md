# 6.3 Guardian architecture

The GUI no longer directly owns the fragile analysis worker.

Runtime:

GUI
  ↓
Guardian process
  ↓
Worker child
  ↓
1900×850 capture + chart lock + candle tracking + analysis

The Guardian remains alive when the worker child exits. It respawns the
worker with backoff.

Windows Job Object is used where available so the worker child does not
remain orphaned when the Guardian is intentionally closed.

The GUI only restarts the Guardian if the Guardian itself dies. A temporary
worker-child disconnect therefore does not create a GUI restart loop.

This makes the system crash-resilient rather than pretending that native
Windows capture/vision libraries can never fail.
