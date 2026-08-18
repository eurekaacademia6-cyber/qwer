# Quotex Vision AI 6.0 — Live AI Agent

## Target screen

The intended Quotex viewing surface is 1900 x 850.

The application treats this as a calibration baseline and scales the chart
geometry if the actual captured window is different.

## Agent behavior

The agent continuously:

1. Locates/locks the chart.
2. Captures the live chart.
3. Detects candle candidates only inside the locked chart.
4. Rejects implausible candle geometry.
5. Assigns persistent candle Track IDs.
6. Maintains current-candle state.
7. Runs the existing multi-layer analysis engine.
8. Applies agent-level reliability gates.
9. Remembers recent decisions.
10. Records candle outcomes when the current candle closes.
11. Continuously updates the GUI.

## Agent states

`BOOT`
`SCANNING`
`NO TRADE`
`SIGNAL`

A `NO TRADE` decision is intentionally valid and should be preferred over
forcing an unreliable prediction.

## Important distinction

The agent is a screen-reading system. It does not receive Quotex's internal
OHLC stream. Price and candle values are visual reconstructions from pixels.

The displayed confidence is an internal score, not a guarantee of real-world
probability. Historical outcome memory is provided so actual hit/miss
performance can be measured.
