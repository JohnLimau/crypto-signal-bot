"""Research-only RSI momentum and confirmed price/RSI divergence.

Uses ONLY Binance candles with a closing timestamp strictly before now_ms.
A pivot is known only after two further candles have CLOSED. None of these
heuristics is a probability, prediction, or independent trading strategy.
"""
from dataclasses import dataclass
from math import isfinite

from indicators import rsi


@dataclass(frozen=True)
class MomentumSnapshot:
    rsi_delta_3m: float | None = None
    rsi_direction: str = "UNKNOWN"
    divergence: str = "UNKNOWN"
    divergence_age_bars: int | None = None
    divergence_pivot_ms: int | None = None


def confirmed_divergence(highs: list[float], lows: list[float],
                         rsis: list[float | None], *,
                         pivot_radius: int = 2,
                         lookback: int = 45,
                         recent_bars: int = 12,
                         min_price_change_pct: float = 0.12,
                         min_rsi_change: float = 3.0) -> tuple[str, int | None, int | None]:
    """Find regular divergence between consecutive *confirmed* price pivots.

    Compare RSI values at the SAME price pivot timestamps, not arbitrarily
    independently located indicator extrema. Output: kind, age, pivot index.
    Only pivots with 'pivot_radius' closed bars to their right qualify.
    """
    n = len(highs)
    if len(lows) != n or len(rsis) != n or n < 2 * pivot_radius + 8:
        return "UNKNOWN", None, None
    first = max(0, n - lookback)
    peaks, troughs = [], []
    for i in range(max(pivot_radius, first), n - pivot_radius):
        if rsis[i] is None or not isfinite(rsis[i]):
            continue
        left, right = i - pivot_radius, i + pivot_radius + 1
        if all(highs[i] > highs[j] for j in range(left, right) if j != i):
            peaks.append(i)
        if all(lows[i] < lows[j] for j in range(left, right) if j != i):
            troughs.append(i)
    candidates = []
    for positions, kind in ((troughs, "BULLISH"), (peaks, "BEARISH")):
        for prior, newer in zip(positions, positions[1:]):
            gap = newer - prior
            age = n - 1 - newer
            if not 4 <= gap <= 32 or age > recent_bars:
                continue
            if kind == "BULLISH":
                price_change = (lows[newer] / lows[prior] - 1) * 100
                rsi_change = rsis[newer] - rsis[prior]
                matched = (price_change <= -min_price_change_pct
                           and rsi_change >= min_rsi_change)
            else:
                price_change = (highs[newer] / highs[prior] - 1) * 100
                rsi_change = rsis[newer] - rsis[prior]
                matched = (price_change >= min_price_change_pct
                           and rsi_change <= -min_rsi_change)
            if matched:
                candidates.append((newer, kind, age))
    if not candidates:
        return "NONE", None, None
    newest, kind, age = max(candidates, key=lambda x: x[0])
    return kind, age, newest


def momentum_metrics(rows: list, now_ms: int) -> MomentumSnapshot:
    closed = [row for row in rows if int(row[6]) < now_ms]
    # Match RSI-14's stable historical warm-up and require three closed
    # observations for the 3-minute delta.
    if len(closed) < 40:
        return MomentumSnapshot()
    closes = [float(row[4]) for row in closed]
    highs = [float(row[2]) for row in closed]
    lows = [float(row[3]) for row in closed]
    if any(not all(isfinite(v) and v > 0 for v in trio)
           or trio[1] < trio[0] or trio[2] > trio[0]
           for trio in zip(closes, highs, lows)):
        return MomentumSnapshot()
    rsi_values: list[float | None] = [
        None if i < 28 else rsi(closes[:i + 1])
        for i in range(len(closes))
    ]
    change = rsi_values[-1] - rsi_values[-4]
    direction = "RISING" if change >= 2 else "FALLING" if change <= -2 else "FLAT"
    kind, age, pivot = confirmed_divergence(highs, lows, rsi_values)
    return MomentumSnapshot(
        rsi_delta_3m=round(change, 4),
        rsi_direction=direction,
        divergence=kind,
        divergence_age_bars=age,
        divergence_pivot_ms=int(closed[pivot][6]) if pivot is not None else None,
    )


def assess_context(side: str, tech) -> dict:
    """Categorize research context; DOES NOT approve, reject or rank trades."""
    if side not in ("BUY", "SELL"):
        raise ValueError("Invalid signal side")
    desired = "UP" if side == "BUY" else "DOWN"
    opposite_divergence = "BEARISH" if side == "BUY" else "BULLISH"
    supporting_divergence = "BULLISH" if side == "BUY" else "BEARISH"
    trend5, trend15 = tech.trend_5m, tech.trend_15m
    delta = tech.rsi_delta_3m
    div = tech.rsi_divergence
    trend_agrees = trend5 == desired and trend15 == desired
    momentum_agrees = delta is not None and (delta >= 2 if side == "BUY" else delta <= -2)
    momentum_opposes = delta is not None and (delta <= -2 if side == "BUY" else delta >= 2)
    if div == opposite_divergence:
        label = "DIVERGENCE_CAUTION"
        explanation = "Recently confirmed RSI divergence opposes this signal direction."
    elif div == supporting_divergence:
        label = "REVERSAL_WATCH"
        explanation = "RSI and price show a recent reversal-pattern disagreement, not a confirmed reversal."
    elif trend_agrees and momentum_agrees:
        label = "TREND_ALIGNED"
        explanation = "Both higher timeframe EMA trends and recent RSI momentum agree with this direction."
    elif trend5 not in ("UP", "DOWN") or trend15 not in ("UP", "DOWN") or delta is None:
        label = "INSUFFICIENT_CONTEXT"
        explanation = "One or more timeframe or RSI momentum inputs are unavailable."
    elif (trend5 != desired and trend15 != desired) or momentum_opposes:
        label = "COUNTER_TREND"
        explanation = "Higher timeframe direction or RSI momentum conflicts with this signal."
    else:
        label = "MIXED"
        explanation = "Momentum and timeframe indicators do not offer full agreement."
    return {
        "label": label, "explanation": explanation,
        "rsi_3m_change": delta, "rsi_direction": tech.rsi_direction,
        "divergence": div, "divergence_age_bars": tech.rsi_divergence_age_bars,
        "divergence_pivot_ms": tech.rsi_divergence_pivot_ms,
        "trend_5m": trend5, "trend_15m": trend15,
        "trend_agreement": trend_agrees, "momentum_agreement": momentum_agrees,
        "research_only": True,
    }
