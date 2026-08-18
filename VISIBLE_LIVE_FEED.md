# 7.2 Visible Live Feed

The previous build had a transparent capture frame but did not show the
captured video inside the main application window. That made it look like
"nothing was happening" even when the GUI was alive.

7.2 adds an independent visible live-preview panel.

The preview:
- captures exactly 1900x850;
- is independent of the analysis worker;
- displays the live Quotex pixels;
- shows capture FPS and backend errors;
- receives analysis candle boxes and agent state when the worker provides them.

This makes it possible to verify the feed before relying on analysis.
