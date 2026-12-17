"""Read-only, evidence-backed RSI setup cohorts and observed 60-minute moves.

Do not infer RSI settings for legacy alerts lacking captured momentum_context.
Descriptive statistics are not win rates or proof of a predictive advantage.
"""
from statistics import mean

from validation_lab import nonoverlapping

LABELS = (
    ("TREND_ALIGNED", "Trend + RSI momentum aligned"),
    ("REVERSAL_WATCH", "RSI divergence reversal watch"),
    ("DIVERGENCE_CAUTION", "Opposing RSI divergence"),
    ("COUNTER_TREND", "Counter-trend or fading momentum"),
    ("MIXED", "Mixed momentum / trend"),
    ("INSUFFICIENT_CONTEXT", "Insufficient data"),
)


def _group(rows: list[dict]) -> dict:
    observed = [r for r in rows
                if r.get("status") == "observed" and r.get("move") is not None]
    spaced = nonoverlapping(observed)
    moves = [float(r["move"]) for r in spaced]
    positive = sum(x > 0 for x in moves)
    return {
        "signals": len(rows), "observed": len(observed),
        "pending": sum(r.get("status") == "pending" for r in rows),
        "missed": sum(r.get("status") == "missed" for r in rows),
        "spaced_observed": len(moves),
        "spaced_positive": positive,
        "spaced_positive_pct": round(100 * positive / len(moves), 1) if moves else None,
        "spaced_average_move_pct": round(mean(moves), 4) if moves else None,
        "sample_warning": len(moves) < 40,
    }


def momentum_report(rows: list[dict], *, total: int, legacy: int,
                    truncated: bool = False) -> dict:
    groups = []
    for label, name in LABELS:
        subset = [r for r in rows if r["context_label"] == label]
        groups.append({
            "key": label, "name": name,
            **_group(subset),
        })
    return {
        "status": "RESEARCH_ONLY" if rows else "AWAITING_NEW_MOMENTUM_EVIDENCE",
        "total_signals": total, "with_momentum_evidence": len(rows),
        "legacy_without_momentum_evidence": legacy, "truncated": truncated,
        "cohorts": groups,
        "disclaimer": (
            "Only signal rows with V5.4 decision-time momentum evidence are included. "
            "Spaced samples remain correlated across BTC and ETH, and cohort timing "
            "differs. These are observed spot moves, not executed trades or net P&L. "
            "Past data do not establish a predictive edge."
        ),
    }
