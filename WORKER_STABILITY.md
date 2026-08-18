# 6.2 Worker Stability

## Root cause of the repeated crash loop

Previous versions validated the analytical pipeline but did not fully validate
the live Windows capture path.

The previous worker also initialized the capture backend before entering the
protected capture loop. A backend initialization failure could therefore
terminate the process before a structured error message was sent.

The GUI then automatically restarted the dead worker, creating a repeated
`ProcessError.Crashed` loop.

## 6.2 changes

- Capture backend is lazy.
- Pillow ImageGrab is the primary Windows capture backend.
- MSS is the fallback backend.
- Capture exceptions are converted into `capture_error` messages.
- The worker retries the capture instead of terminating.
- The GUI stops after three worker failures within 60 seconds instead of
  spawning an endless restart loop.
- The GUI reports the active capture backend and capture failure count.
- The installer explicitly includes Pillow.
- CI checks the capture backend construction path.

The worker should now fail visibly and diagnostically rather than repeatedly
crash/restart.

The actual live screen can still expose OS/driver-specific capture failures,
but those failures should now be contained and reported.
