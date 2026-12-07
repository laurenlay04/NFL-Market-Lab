import numpy as np
import pytest
from nfl_market.research.calibration import bucket_table, both_sides, kalshi_roi, slope_test, verdict, wilson


def test_wilson_basic():
    lo, hi = wilson(50, 100)
    assert lo < 0.5 < hi and hi - lo < 0.21
    assert wilson(0, 0)[0] != wilson(0, 0)[0]            # nan for no data


def test_buckets_cover_each_side_once():
    p = np.array([0.7, 0.55, 0.3]); y = np.array([1.0, 0.0, 0.0])
    pp, yy = both_sides(p, y)
    assert len(pp) == 6 and (pp + 0 <= 1).all()
    t = bucket_table(pp, yy)
    assert t.n.sum() == 6


def test_honest_prices_give_slope_near_one():
    r = np.random.default_rng(1); p = r.uniform(.15, .85, 4000); y = (r.random(4000) < p).astype(float)
    res = slope_test(p, y, B=300)
    assert res["slope_lo95"] < 1 < res["slope_hi95"] and "honest" in verdict(res)


def test_planted_longshot_bias_is_detected():
    r = np.random.default_rng(2); p = r.uniform(.1, .9, 6000)
    x = np.log(p / (1 - p)); true = 1 / (1 + np.exp(-1.4 * x))          # true chances more extreme than prices
    y = (r.random(6000) < true).astype(float)
    res = slope_test(p, y, B=300)
    assert res["slope_lo95"] > 1 and "Longshots" in verdict(res)


def test_kalshi_roi_includes_fee():
    asks = np.full(100, 0.5); y = np.concatenate([np.ones(50), np.zeros(50)])     # wins exactly half the time
    t = kalshi_roi(asks, y, B=50)
    # cost 0.5 + 0.0175 each; profit sum = 50 - 100*0.5175 = -1.75 -> -3.38%
    assert t.roi_pct.iloc[0] == pytest.approx(-1.75 / 51.75 * 100, abs=0.01)
