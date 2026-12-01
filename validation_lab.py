"""Conservative ZEUS signal evaluation using completed historical observations.

Research tool only. A chronological historical holdout is NOT a live forward
test, and separate BTC/ETH observations can still share market shocks.
No automatic strategy tuning or claims of profitability.
"""
from collections import Counter
from math import isfinite, sqrt
from statistics import mean, median

HORIZON_SECONDS = 3600

POLICIES = (
    ("all", "All qualified signals"),
    ("factors_2", "Exactly 2 confirmations"),
    ("factors_3plus", "3+ confirmations"),
    ("factors_4", "All 4 confirmations"),
    ("discord", "Discord-delivered signals"),
    ("buy", "BUY signals"),
    ("sell", "SELL signals"),
)


def _matching(row: dict, policy: str) -> bool:
    count = int(row["factor_count"])
    return (
        policy == "all"
        or (policy == "factors_2" and count == 2)
        or (policy == "factors_3plus" and count >= 3)
        or (policy == "factors_4" and count == 4)
        or (policy == "discord" and row["discord_status"] == "delivered")
        or (policy == "buy" and row["side"] == "BUY")
        or (policy == "sell" and row["side"] == "SELL")
    )


def nonoverlapping(rows: list[dict], spacing_seconds: int = HORIZON_SECONDS) -> list[dict]:
    """Take the first eligible signal per symbol, then skip the next hour.

    This reduces repeated observations of the same move, but it does not make
    cross-market observations or regime changes statistically independent.
    """
    selected = []
    last_by_market = {}
    for r in sorted(rows, key=lambda x: (x["epoch"], x["id"])):
        market = r["symbol"]
        when = r["epoch"]
        if when - last_by_market.get(market, float("-inf")) >= spacing_seconds:
            selected.append(r)
            last_by_market[market] = when
    return selected


def _summary(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"observed": 0, "positive": 0, "positive_pct": None,
                "avg_directional_move_pct": None, "median_directional_move_pct": None,
                "avg_always_buy_move_pct": None, "wilson_95_pct": None}
    moves = [r["move"] for r in rows]
    positive = sum(v > 0 for v in moves)
    p = positive / n
    z = 1.96
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    # Same timestamp baseline, not a separate backtest or executable trade.
    long_moves = [r["move"] * (1 if r["side"] == "BUY" else -1) for r in rows]
    return {
        "observed": n, "positive": positive,
        "positive_pct": round(p * 100, 1),
        "avg_directional_move_pct": round(mean(moves), 4),
        "median_directional_move_pct": round(median(moves), 4),
        "avg_always_buy_move_pct": round(mean(long_moves), 4),
        "wilson_95_pct": [
            round(100 * max(0, center - margin), 1),
            round(100 * min(1, center + margin), 1),
        ],
    }


def evaluate_validation(rows: list[dict], *, total: int | None = None,
                        missed: int = 0, pending: int = 0,
                        truncated: bool = False) -> dict:
    """Compare FIXED policies across past and later time windows.

    Only outcomes already labelled observed are input. Exclude future-leaking
    training observations by leaving a full 60-minute gap before the split.
    Decisions remain research-only and no thresholds are optimized in this code.
    """
    clean = []
    for r in rows:
        try:
            epoch = float(r["epoch"])
            move = float(r["move"])
            if not isfinite(epoch) or not isfinite(move):
                continue
            if r["symbol"] == "" or r["side"] not in ("BUY", "SELL"):
                continue
            if not 0 <= int(r["factor_count"]) <= 4:
                continue
            clean.append({**r, "epoch": epoch, "move": move})
        except (TypeError, ValueError, KeyError):
            continue
    clean.sort(key=lambda x: (x["epoch"], x["id"]))
    observed = len(clean)
    total = int(total) if total is not None else observed + missed + pending
    if not clean:
        return {
            "status": "NO_COMPLETED_DATA", "horizon_minutes": 60,
            "total_signals": total, "observed": 0, "missed": missed,
            "pending": pending, "truncated": truncated, "days_covered": 0,
            "all_observations": _summary([]), "spaced_observations": _summary([]),
            "split_epoch": None, "policies": [], "caveats": _caveats(),
        }
    start, end = clean[0]["epoch"], clean[-1]["epoch"]
    days = max(0, (end - start) / 86400)
    # At least 70% of observed time for historical training; 30% as holdout.
    # Never use the holdout outcomes to select or recalibrate a live rule.
    split = start + (end - start) * 0.70
    earlier = [r for r in clean if r["epoch"] + HORIZON_SECONDS <= split]
    later = [r for r in clean if r["epoch"] >= split]
    policies = []
    for key, title in POLICIES:
        training = nonoverlapping([r for r in earlier if _matching(r, key)])
        holdout = nonoverlapping([r for r in later if _matching(r, key)])
        policies.append({
            "key": key, "name": title,
            "training": _summary(training),
            "holdout": _summary(holdout),
            "holdout_sample_warning": len(holdout) < 40,
        })
    spaced = nonoverlapping(clean)
    # A week's backfilled outcome research cannot verify commercial accuracy.
    sufficient = days >= 14 and len(nonoverlapping(later)) >= 80
    return {
        "status": "RESEARCH_ONLY" if sufficient else "INSUFFICIENT_FORWARD_EVIDENCE",
        "horizon_minutes": 60,
        "total_signals": total, "observed": observed,
        "missed": missed, "pending": pending,
        "truncated": truncated,
        "days_covered": round(days, 2),
        "all_observations": _summary(clean),
        "spaced_observations": _summary(spaced),
        "split_epoch": round(split, 3),
        "training_end_before_epoch": round(split - HORIZON_SECONDS, 3),
        "policies": policies,
        "caveats": _caveats(),
    }


def _caveats() -> list[str]:
    return [
        "Observed spot moves are not executed positions, win rates or profit.",
        "Positive observations use a move greater than zero; fees, slippage and spread are excluded.",
        "One-hour spacing reduces repeated alerts but markets remain correlated.",
        "Historical chronological holdout is not a prospective out-of-sample live test.",
        "This dataset contains only signals the historical strategy gated in; rejected candidates are unavailable.",
        "Policy groups contain different timestamps; compare them cautiously.",
        "Short-selling returns are hypothetical and are not executable through spot alone.",
    ]
