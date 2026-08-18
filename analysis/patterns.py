from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PatternResult:
    name: str
    direction: str
    strength: float
    description: str


def _body(c):
    return max(1e-9, c.body_size_px)


def _range(c):
    return max(1e-9, c.range_px)


def _bull(c):
    return c.close_px > c.open_px


def _bear(c):
    return c.close_px < c.open_px


def _doji(c):
    return _body(c) <= 0.18 * _range(c)


def detect_patterns(candles):
    if not candles:
        return []

    c = candles[-1]
    out = []
    body = _body(c)
    rng = _range(c)

    if _doji(c):
        out.append(PatternResult(
            "DOJI", "NEUTRAL", 0.72,
            "Small real body / indecision",
        ))

    if (
        c.lower_wick_px >= body * 2.0
        and c.upper_wick_px <= body * 0.8
        and c.close_position >= 0.60
    ):
        out.append(PatternResult(
            "HAMMER", "BULL", 0.82,
            "Long lower rejection",
        ))

    if (
        c.upper_wick_px >= body * 2.0
        and c.lower_wick_px <= body * 0.8
        and c.close_position <= 0.40
    ):
        out.append(PatternResult(
            "SHOOTING STAR", "BEAR", 0.82,
            "Long upper rejection",
        ))

    if len(candles) >= 2:
        p = candles[-2]
        pbody = _body(p)

        if (
            _bear(p)
            and _bull(c)
            and c.open_px <= p.close_px
            and c.close_px >= p.open_px
            and body >= pbody * 1.05
        ):
            out.append(PatternResult(
                "BULLISH ENGULFING", "BULL", 0.92,
                "Current bullish body engulfs previous",
            ))

        if (
            _bull(p)
            and _bear(c)
            and c.open_px >= p.close_px
            and c.close_px <= p.open_px
            and body >= pbody * 1.05
        ):
            out.append(PatternResult(
                "BEARISH ENGULFING", "BEAR", 0.92,
                "Current bearish body engulfs previous",
            ))

        if (
            body < pbody * 0.65
            and min(c.open_px, c.close_px)
                > min(p.open_px, p.close_px)
            and max(c.open_px, c.close_px)
                < max(p.open_px, p.close_px)
        ):
            out.append(PatternResult(
                "HARAMI",
                "BULL" if _bull(p) else "BEAR",
                0.70,
                "Current body contained by previous",
            ))

        if (
            _bear(p)
            and _bull(c)
            and c.open_px < p.close_px
            and c.close_px > (
                p.open_px + p.close_px
            ) / 2.0
            and c.close_px < p.open_px
        ):
            out.append(PatternResult(
                "PIERCING LINE", "BULL", 0.78,
                "Bullish recovery through prior midpoint",
            ))

        if (
            _bull(p)
            and _bear(c)
            and c.open_px > p.close_px
            and c.close_px < (
                p.open_px + p.close_px
            ) / 2.0
            and c.close_px > p.open_px
        ):
            out.append(PatternResult(
                "DARK CLOUD COVER", "BEAR", 0.78,
                "Bearish recovery through prior midpoint",
            ))

    if len(candles) >= 3:
        a, b, c3 = candles[-3:]

        if (
            _bear(a)
            and _body(b) <= 0.45 * _range(b)
            and _bull(c3)
            and c3.close_px > (
                a.open_px + a.close_px
            ) / 2.0
        ):
            out.append(PatternResult(
                "MORNING STAR", "BULL", 0.88,
                "Three-candle bullish reversal",
            ))

        if (
            _bull(a)
            and _body(b) <= 0.45 * _range(b)
            and _bear(c3)
            and c3.close_px < (
                a.open_px + a.close_px
            ) / 2.0
        ):
            out.append(PatternResult(
                "EVENING STAR", "BEAR", 0.88,
                "Three-candle bearish reversal",
            ))

    return out


def pattern_score(candles):
    patterns = detect_patterns(
        candles
    )

    if not patterns:
        return 0.0, []

    bull = sum(
        p.strength
        for p in patterns
        if p.direction == "BULL"
    )

    bear = sum(
        p.strength
        for p in patterns
        if p.direction == "BEAR"
    )

    return (
        max(
            -1.0,
            min(
                1.0,
                bull - bear,
            ),
        ),
        patterns,
    )
