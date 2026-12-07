import numpy as np
import pandas as pd
import pytest

from nfl_market.research import model_v2 as v2


def _games():
    return pd.DataFrame({
        "game_id": ["g1", "g2", "g3"], "season": [2020, 2020, 2020],
        "home_team": ["A", "A", "A"], "away_team": ["B", "B", "B"],
        "home_qb_id": ["star", "star", "backup"], "away_qb_id": ["b1", "b1", "b1"]})


def test_qb_features_use_only_earlier_games_and_flag_a_new_starter():
    qb = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "player_id": ["star", "star", "backup"],
                       "epa": [20.0, 20.0, -50.0], "plays": [40, 40, 40]})
    f = v2.qb_features(_games(), qb)
    assert f.qb_val_diff.iloc[0] == pytest.approx(0)            # nobody has played yet: both QBs at the prior
    assert f.qb_val_diff.iloc[1] > 0                            # star's first game now counts
    assert f.qb_delta_diff.iloc[1] == 0                         # same starter as last week
    assert f.qb_delta_diff.iloc[2] < 0                          # backup replaces a good starter
    # the backup's own disastrous g3 must not leak into g3's features
    assert f.qb_val_diff.iloc[2] == pytest.approx(0)


def test_team_epa_ignores_the_current_game():
    tm = pd.DataFrame({"game_id": ["g1", "g1", "g2", "g2"], "team": ["A", "B", "A", "B"],
                       "epa": [30.0, -30.0, 30.0, -30.0], "plays": [60, 60, 60, 60]})
    s = v2.team_epa_features(_games().iloc[:2], tm)
    assert s.iloc[0] == 0 and s.iloc[1] > 0


def test_context_home_field_uses_previous_seasons_only():
    d = pd.DataFrame({"season": [2019] * 2 + [2020] * 2, "week": [1, 2, 1, 2], "game_type": "REG",
                      "home_team": ["A", "B", "A", "B"], "away_team": ["B", "A", "B", "A"],
                      "home_margin": [10.0, 4.0, -50.0, -50.0], "location": "Home"})
    c = v2.context_features(d)
    assert c.home_field.iloc[2] == pytest.approx(7.0)           # 2019 average, not 2020's
    assert list(c.is_final_week) == [0, 1, 0, 1]
