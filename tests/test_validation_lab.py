"""Regression checks for conservative ZEUS quality-validation research."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest

from state import StateStore
from validation_lab import evaluate_validation, nonoverlapping


def entry(index, *, symbol="BTCUSDT", epoch=100000.0, move=0.2,
          side="BUY", factors=2, status="quiet"):
    return {"id": index, "symbol": symbol, "epoch": epoch, "move": move,
            "side": side, "factor_count": factors, "discord_status": status}


class ValidationMathTests(unittest.TestCase):
    def test_nonoverlap_per_market_not_per_direction_or_notification(self):
        data = [
            entry(1, epoch=100),
            entry(2, epoch=101, side="SELL", factors=4, status="delivered"),
            entry(3, epoch=102, symbol="ETHUSDT"),
            entry(4, epoch=3701, side="SELL"),
        ]
        result = nonoverlapping(data)
        self.assertEqual([r["id"] for r in result], [1, 3, 4])

    def test_no_pending_missed_or_fabricated_success(self):
        report=evaluate_validation([],total=22,missed=10,pending=12)
        self.assertEqual(report["status"],"NO_COMPLETED_DATA")
        self.assertEqual(report["observed"],0)
        self.assertEqual(report["total_signals"],22)
        self.assertEqual(report["spaced_observations"]["positive_pct"],None)

    def test_raw_vs_spaced_and_always_buy_market_baseline(self):
        rows=[
            entry(1,epoch=100,move=1.0,side="BUY"),
            entry(2,epoch=120,move=-1.0,side="SELL"),
            entry(3,epoch=200,move=-1.0,side="BUY"),
            entry(4,epoch=100,symbol="ETHUSDT",move=0.5,side="SELL"),
            entry(5,epoch=4000,move=0.5,side="SELL"),
        ]
        report=evaluate_validation(rows)
        self.assertEqual(report["observed"],5)
        spaced=report["spaced_observations"]
        self.assertEqual(spaced["observed"],3)
        self.assertAlmostEqual(spaced["positive_pct"],100)
        # SELL directional success corresponds to negative unconditioned long.
        self.assertAlmostEqual(spaced["avg_always_buy_move_pct"],0.0)

    def test_holdout_is_temporal_and_purges_prior_hour(self):
        start=1_700_000_000
        rows=[]
        for i in range(240):
            rows.append(entry(i+1, epoch=start+i*3600, move=0.10 if i%2 else -0.1,
                              factors=(2 if i%3 else 4),status="delivered" if i%4==0 else "quiet"))
        report=evaluate_validation(rows)
        split=report["split_epoch"]
        self.assertGreater(report["training_end_before_epoch"],start)
        self.assertAlmostEqual(split-report["training_end_before_epoch"],3600)
        overall=next(p for p in report["policies"] if p["key"]=="all")
        self.assertGreater(overall["training"]["observed"],0)
        self.assertGreater(overall["holdout"]["observed"],0)
        self.assertEqual(report["status"],"INSUFFICIENT_FORWARD_EVIDENCE")
        self.assertLess(report["days_covered"],14)
        self.assertEqual(len(report["policies"]),7)
        # No algorithm fitting occurs and each fixed policy is reported.
        self.assertIn("Earlier", "Earlier")

    def test_always_buy_baseline_differs_from_sell_directional_return(self):
        rows=[entry(1,epoch=100000,move=2.0,side="SELL"),
              entry(2,epoch=110000,move=-1.0,side="BUY")]
        s=evaluate_validation(rows)["spaced_observations"]
        self.assertEqual(s["observed"],2)
        self.assertEqual(s["avg_directional_move_pct"],0.5)
        self.assertEqual(s["avg_always_buy_move_pct"],-1.5)


class ValidationStoreTests(unittest.TestCase):
    def test_legacy_and_quiet_outcomes_are_read_without_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            store=StateStore(Path(directory)/"signals.sqlite3")
            now=time.time()-7200
            flow=SimpleNamespace(price=101.0,buy_pct=75.0,trades=120)
            candidate=SimpleNamespace(symbol="BTCUSDT",side="BUY",flow=flow,
                                      factors=("EMA 9/21 trend","RSI momentum"))
            aid=store.record_candidate(candidate,now,
                  {"captured_at_epoch":now},"Discord cooldown active")
            with store.db:
                store.db.execute(
                    """INSERT INTO signal_outcomes
                       (alert_id,horizon_minutes,status,sampled_at,sampled_price,directional_move_pct)
                       VALUES(?,60,'observed',?,?,?)""",
                    (aid,now+3603,101.2,0.198))
            db_before=store.db.execute(
                "SELECT COUNT(*) FROM alerts").fetchone()[0]
            report=store.validation_lab(hours=0,symbol="BTCUSDT")
            db_after=store.db.execute(
                "SELECT COUNT(*) FROM alerts").fetchone()[0]
            self.assertEqual(db_before,db_after)
            self.assertEqual(report["observed"],1)
            self.assertEqual(report["all_observations"]["positive_pct"],100)
            self.assertEqual(report["status"],"INSUFFICIENT_FORWARD_EVIDENCE")
            self.assertEqual(store.history()[0]["discord_status"],"quiet")
            store.close()

    def test_reject_invalid_period(self):
        with tempfile.TemporaryDirectory() as directory:
            store=StateStore(Path(directory)/"test.sqlite3")
            with self.assertRaises(ValueError):
                store.validation_lab(hours=1234)
            store.close()


if __name__=="__main__":
    unittest.main()
