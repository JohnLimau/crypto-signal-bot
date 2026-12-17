"""RSI research: causal confirmed pivots, snapshots and honest cohorts."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from indicators import Technical
from momentum_lab import confirmed_divergence, momentum_metrics, assess_context
from momentum_research import momentum_report
from state import StateStore


class MomentumDetectionTests(unittest.TestCase):
    def test_bullish_divergence_on_confirmed_lower_low_higher_rsi(self):
        highs=[110.0]*30
        lows=[95.0]*30
        values=[50.0]*30
        lows[8]=91.0
        lows[18]=90.0
        values[8]=23.0
        values[18]=32.0
        kind, age, idx=confirmed_divergence(highs,lows,values)
        self.assertEqual((kind,age,idx),("BULLISH",11,18))

    def test_bearish_divergence_on_higher_high_lower_rsi(self):
        highs=[110.0]*30
        lows=[95.0]*30
        values=[50.0]*30
        highs[8]=111.0
        highs[18]=112.0
        values[8]=78.0
        values[18]=67.0
        self.assertEqual(confirmed_divergence(highs,lows,values)[0],"BEARISH")

    def test_unconfirmed_last_two_candles_cannot_create_divergence(self):
        highs=[110.0]*30
        lows=[95.0]*30
        values=[50.0]*30
        lows[8]=91.0
        lows[28]=89.0
        values[8]=24.0
        values[28]=32.0
        self.assertEqual(confirmed_divergence(highs,lows,values)[0],"NONE")

    def test_no_divergence_from_equal_lows_or_tiny_rsi_mismatch(self):
        highs=[110.0]*30
        lows=[95.0]*30
        values=[50.0]*30
        lows[8]=91.0
        lows[18]=91.0
        values[8]=24.0
        values[18]=28.0
        self.assertEqual(confirmed_divergence(highs,lows,values)[0],"NONE")

    def test_unclosed_candle_with_huge_reversal_never_changes_metrics(self):
        now=int(time.time()*1000)
        rows=[]
        for i in range(70):
            close=100+i*0.2
            rows.append([now-(71-i)*60000,str(close-1),str(close+1),
                         str(close-1),str(close),"100",now-(70-i)*60000-1])
        a=momentum_metrics(rows,now)
        future=rows+[[now-1000,"110","250","1","1","100000",now+50000]]
        b=momentum_metrics(future,now)
        self.assertEqual(a,b)
        self.assertEqual(a.rsi_direction,"FLAT")
        self.assertIsNotNone(a.rsi_delta_3m)

    def test_small_dataset_returns_unknown_without_guessing(self):
        self.assertEqual(momentum_metrics([],12345).divergence,"UNKNOWN")


class ContextClassificationTests(unittest.TestCase):
    def setup_tech(self,**kwargs):
        args={
            "trend_5m":"UP","trend_15m":"UP",
            "rsi_delta_3m":4.0,"rsi_direction":"RISING",
            "rsi_divergence":"NONE","rsi_divergence_age_bars":None,
            "rsi_divergence_pivot_ms":None
        }
        args.update(kwargs)
        return SimpleNamespace(**args)

    def test_trend_aligned_is_only_context_not_permission(self):
        info=assess_context("BUY",self.setup_tech())
        self.assertEqual(info["label"],"TREND_ALIGNED")
        self.assertTrue(info["research_only"])
        self.assertNotIn("probability",info)

    def test_opposing_divergence_takes_priority(self):
        info=assess_context("BUY",self.setup_tech(rsi_divergence="BEARISH"))
        self.assertEqual(info["label"],"DIVERGENCE_CAUTION")

    def test_matching_divergence_is_watch_not_prediction(self):
        info=assess_context("SELL",self.setup_tech(
            trend_5m="DOWN",trend_15m="DOWN",rsi_divergence="BEARISH",
            rsi_delta_3m=-4,rsi_direction="FALLING"))
        self.assertEqual(info["label"],"REVERSAL_WATCH")

    def test_missing_higher_timeframes_is_not_assumed_alignment(self):
        info=assess_context("BUY",self.setup_tech(trend_15m="UNKNOWN"))
        self.assertEqual(info["label"],"INSUFFICIENT_CONTEXT")

    def test_conflicting_momentum(self):
        info=assess_context("BUY",self.setup_tech(
            rsi_delta_3m=-4,rsi_direction="FALLING"))
        self.assertEqual(info["label"],"COUNTER_TREND")


class MomentumCohortTests(unittest.TestCase):
    def test_grouping_and_spaced_denominator(self):
        now=time.time()
        events=[
            {"id":1,"symbol":"BTCUSDT","side":"BUY","epoch":now,
             "context_label":"TREND_ALIGNED","status":"observed","move":0.5},
            {"id":2,"symbol":"BTCUSDT","side":"BUY","epoch":now+20,
             "context_label":"TREND_ALIGNED","status":"observed","move":-0.5},
            {"id":3,"symbol":"BTCUSDT","side":"BUY","epoch":now+60,
             "context_label":"TREND_ALIGNED","status":"pending","move":None},
            {"id":4,"symbol":"ETHUSDT","side":"SELL","epoch":now,
             "context_label":"REVERSAL_WATCH","status":"observed","move":0.3}
        ]
        out=momentum_report(events,total=7,legacy=3)
        cohort=next(x for x in out["cohorts"] if x["key"]=="TREND_ALIGNED")
        self.assertEqual(cohort["signals"],3)
        self.assertEqual(cohort["observed"],2)
        self.assertEqual(cohort["spaced_observed"],1)
        self.assertEqual(cohort["spaced_positive_pct"],100)
        self.assertEqual(cohort["pending"],1)
        self.assertEqual(out["legacy_without_momentum_evidence"],3)

    def test_state_only_includes_new_momentum_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            st=StateStore(Path(tmp)/"signals.sqlite3")
            now=time.time()-7200
            flow=SimpleNamespace(price=100.0,buy_pct=72.0,trades=130)
            c=SimpleNamespace(symbol="BTCUSDT",side="BUY",flow=flow,
                              factors=("EMA 9/21 trend","RSI momentum"))
            legacy=st.record_candidate(c,now-7200,{"captured_at_epoch":now-7200},"Legacy")
            recent=st.record_candidate(c,now,{
                "captured_at_epoch":now,
                "momentum_context":{
                    "label":"TREND_ALIGNED","research_only":True
                }
            },"Research")
            with st.db:
                for aid,at,move in ((legacy,now-7200,-.2),(recent,now,.4)):
                    st.db.execute(
                        """INSERT INTO signal_outcomes
                        (alert_id,horizon_minutes,status,sampled_at,sampled_price,directional_move_pct)
                        VALUES(?,60,'observed',?,?,?)""",
                        (aid,at+3602,100.4,move))
            out=st.momentum_lab(hours=0)
            self.assertEqual(out["with_momentum_evidence"],1)
            self.assertEqual(out["legacy_without_momentum_evidence"],1)
            group=next(x for x in out["cohorts"] if x["key"]=="TREND_ALIGNED")
            self.assertEqual(group["spaced_positive_pct"],100)
            self.assertEqual(st.count(),2)
            st.close()


if __name__=="__main__":
    unittest.main()
