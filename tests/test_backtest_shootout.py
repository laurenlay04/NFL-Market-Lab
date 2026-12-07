import numpy as np
import pandas as pd
import pytest
from nfl_market.research import backtest as bt
from nfl_market.research.model_shootout import ridge_margins


def test_win_profit_matches_american_odds():
    assert bt.win_profit([150, -200, 100, -110]) == pytest.approx([1.5, 0.5, 1.0, 100 / 110])


def _frame(n=600, seed=0, vig=True):
    r = np.random.default_rng(seed); p = r.uniform(.25, .75, n); y = (r.random(n) < p).astype(float)
    ml = lambda q: np.where(q >= .5, -100 * q / (1 - q), 100 * (1 - q) / q)
    k = 1.045 if vig else 1.0                                                  # sportsbook margin
    P = pd.DataFrame({"season": 2016 + np.arange(n) // 60, "gameday": pd.date_range("2016-09-01", periods=n).astype(str), "game_id": range(n),
                      "mkt": p, "y": y, "home_moneyline": ml(np.minimum(p * k, .97)), "away_moneyline": ml(np.minimum((1 - p) * k, .97))})
    P["win_home"] = bt.win_profit(P.home_moneyline); P["win_away"] = bt.win_profit(P.away_moneyline)
    return P


def test_fair_price_bets_have_zero_edge_and_vig_costs_money():
    P = _frame(4000)
    b = bt.bets_from(P, np.ones(len(P), bool), np.ones(len(P), bool)); f = bt.bets_from(P, np.ones(len(P), bool), np.ones(len(P), bool), fair=True)
    assert abs(f.profit.mean()) < 0.06                                          # calibrated prices: no edge before vig
    assert b.profit.mean() < f.profit.mean()                                    # the vig is a cost on every ticket


def test_a_planted_edge_is_found_and_luck_check_notices():
    P = _frame(4000); P["y"] = (np.random.default_rng(3).random(len(P)) < np.clip(P.mkt + 0.08, 0, 1)).astype(float)   # home wins 8 pts more
    b = bt.bets_from(P, np.ones(len(P), bool), np.ones(len(P), bool)); s = bt.summarize(b, np.random.default_rng(0))
    assert s["roi_lo"] > 0 and s["bets"] == len(P)
    assert bt.luck_check(P, b, np.random.default_rng(1)) < 0.05


def test_too_few_bets_are_not_summarized():
    P = _frame(100); assert bt.summarize(bt.bets_from(P, np.ones(100, bool), np.arange(100) < 10), np.random.default_rng(0)) is None


def test_kelly_never_bets_more_than_the_cap_and_ignores_negative_edge():
    P = _frame(300); always = np.ones(len(P), bool)
    flat = bt.kelly_curve(P, always, always, np.full(len(P), .01))               # model thinks home never wins: stakes are 0 on home side
    assert np.allclose(flat, 1.0)
    path = bt.kelly_curve(P, always, always, np.full(len(P), .99))
    assert (path[1:] / path[:-1]).min() >= 1 - 0.05 - 1e-9


def test_ridge_ratings_use_no_future_information():
    r = np.random.default_rng(0); teams = list("ABCDEFGH"); rows = []
    for k in range(900):
        h, a = r.choice(teams, 2, replace=False); rows.append((h, a, 2010 + k // 120, 1 + (k % 120) // 8, r.normal(2, 13)))
    d = pd.DataFrame(rows, columns=["home_team", "away_team", "season", "week", "home_margin"])
    d["gameday"] = pd.date_range("2010-09-01", periods=len(d), freq="D").astype(str)
    base = ridge_margins(d)
    cut = 700
    d2 = d.copy(); d2.loc[cut:, "home_margin"] += 40                              # rewrite the future
    after = ridge_margins(d2)
    # predictions for games in a week that starts at or before `cut` must not move because later games changed
    safe = d.index[(d.index < cut) & (d.groupby(["season", "week"]).cumcount() >= 0)]
    wk_start = d.groupby(["season", "week"]).apply(lambda g: g.index.min(), include_groups=False)
    ok = [i for i in safe if wk_start[(d.season[i], d.week[i])] + 8 <= cut]
    assert len(ok) > 100 and np.allclose(base[ok], after[ok])


def test_api_backtest_endpoint(tmp_path, monkeypatch):
    import json
    from fastapi.testclient import TestClient
    import nfl_market.api as api, nfl_market.paths as paths
    monkeypatch.setattr(paths, "EXPERIMENTS", tmp_path)
    cl = TestClient(api.app)
    assert cl.get("/backtest").status_code == 404
    (tmp_path / "backtest.json").write_text(json.dumps({"meta": {"games": 1}, "strategies": []}))
    r = cl.get("/backtest").json()
    assert r["meta"]["games"] == 1 and "disclaimer" in r
