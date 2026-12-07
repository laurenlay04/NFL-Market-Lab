"""The most important tests in the repo: no feature may use information from its own game."""
import numpy as np
import pandas as pd
import pytest
from nfl_market.research.hypothesis_lab import benjamini_hochberg, build, devig

TEAMS = ["HOU", "PIT", "DEN", "KC"]


def fake_schedule(n_weeks=8, seed=0):
    r = np.random.default_rng(seed); rows = []
    for w in range(1, n_weeks + 1):
        for k, (a, h) in enumerate([("HOU", "PIT"), ("DEN", "KC")] if w % 2 else [("PIT", "HOU"), ("KC", "DEN")]):
            rows.append(dict(game_id=f"2020_{w:02d}_{a}_{h}", season=2020, game_type="REG", week=w,
                             gameday=f"2020-09-{w:02d}" if w < 10 else f"2020-10-{w:02d}", gametime="13:00",
                             away_team=a, home_team=h, away_score=int(r.integers(3, 35)), home_score=int(r.integers(3, 35)),
                             away_rest=7, home_rest=7, away_moneyline=120, home_moneyline=-140, spread_line=2.5, div_game=0, roof="outdoors",
                             temp=60, wind=5, away_qb_id=f"{a}1", home_qb_id=f"{h}1"))
    return pd.DataFrame(rows)


FEATURES = ["last_margin_diff", "qb_change_diff", "streak_diff", "h2h", "revenge_diff", "qb_resid_diff", "qb_exp_diff", "team_resid_diff"]


@pytest.mark.parametrize("row", [3, 5, 7])
def test_features_ignore_the_games_own_result(row):
    base = fake_schedule()
    alt = base.copy()
    alt.loc[row, ["home_score", "away_score"]] = [99, 0]          # change ONLY this game's outcome
    a, b = build(base), build(alt)
    gid = base.game_id[row]
    assert a.loc[a.game_id == gid, FEATURES].values.tolist() == b.loc[b.game_id == gid, FEATURES].values.tolist()


def test_later_games_do_see_earlier_results():
    base = fake_schedule()
    alt = base.copy(); alt.loc[0, ["home_score", "away_score"]] = [50, 0]
    a, b = build(base), build(alt)
    assert not np.allclose(a[FEATURES].values, b[FEATURES].values)     # sanity: the history is wired up


def test_devig_sums_to_one_and_favors_the_favorite():
    p = devig(np.array([-140.0]), np.array([120.0]))
    assert 0.5 < p[0] < 0.6
    assert devig(np.array([-110.0]), np.array([-110.0]))[0] == pytest.approx(0.5)


def test_benjamini_hochberg_known_values():
    q = benjamini_hochberg([0.01, 0.04, 0.03, 0.005])
    assert q.tolist() == pytest.approx([0.02, 0.04, 0.04, 0.02])
    assert all(q >= np.array([0.01, 0.04, 0.03, 0.005]))


def test_write_log_produces_a_readable_table(tmp_path):
    from types import SimpleNamespace
    from nfl_market.research.hypothesis_lab import write_log
    res = pd.DataFrame([dict(hypothesis="wind_hi", share_nonzero=.1, p_lr=.5, q_value_bh=.9, gain_logloss=.0001, ci_lo=-.001, ci_hi=.001, verdict="no evidence"),
                        dict(hypothesis="qb_exp_diff", share_nonzero=.9, p_lr=.4, q_value_bh=.9, gain_logloss=-.0001, ci_lo=-.001, ci_hi=.001, verdict="no evidence")])
    write_log(tmp_path / "LOG.md", res, 100, 2025, 6, 5, 100, SimpleNamespace(unlock_holdout=False), {2: (.1, 0.0)})
    text = (tmp_path / "LOG.md").read_text()
    assert "| wind_hi |" in text and "batch 1 (1, declared in advance)" in text and "batch 2 (1," in text
