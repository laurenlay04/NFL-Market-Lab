import numpy as np
import pandas as pd
import pytest
from nfl_market.research.kalshi_vs_vegas import accuracy, disagreement_weight, trade_when_different


def fake(n=3000, kalshi_is_truth=False, seed=0):
    r = np.random.default_rng(seed)
    truth = r.uniform(.2, .8, n)
    other = np.clip(truth + r.normal(0, .04, n), .03, .97)               # a noisy second opinion
    y = (r.random(n) < truth).astype(float)
    kalshi, vegas = (truth, other) if kalshi_is_truth else (other, truth)
    d = pd.DataFrame({"market_home_prob": kalshi, "vegas_home_prob": vegas, "home_win": y})
    d["home_ask"] = np.clip(kalshi + .01, .02, .98); d["away_ask"] = np.clip(1 - kalshi + .01, .02, .98)
    return d


def test_when_vegas_is_truth_its_weight_is_zero_and_it_scores_better():
    d = fake(kalshi_is_truth=False)
    a = accuracy(d, np.random.default_rng(0)); w = disagreement_weight(d, B=150)
    assert a["brier_vegas"] < a["brier_kalshi"]
    assert w["c_lo"] < 0.3 and w["c_hi"] < 0.9


def test_when_kalshi_is_truth_its_weight_is_near_one():
    w = disagreement_weight(fake(kalshi_is_truth=True), B=150)
    assert w["c"] > 0.6


def test_trade_return_after_fees_is_negative_without_real_edge():
    d = fake(kalshi_is_truth=True)                       # Kalshi is right, so 'buying the gap' follows the wrong signal
    t = trade_when_different(d, B=200)
    assert t and t["roi_pct"] < 0


def test_too_few_trades_returns_none():
    d = fake(n=40); d["vegas_home_prob"] = d["market_home_prob"]
    assert trade_when_different(d) is None
