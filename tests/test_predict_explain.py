from collections import namedtuple
from nfl_market.predict import explain

Row = namedtuple("Row", "elo_diff form_diff inj_known home_team away_team home_qb_out away_qb_out home_out_n away_out_n")


def test_explain_runs_and_names_the_teams():
    text = explain(Row(40.0, 2.5, 1, "PIT", "HOU", 0, 0, 3, 4))
    assert "PIT" in text and "Elo" in text


def test_expected_starters_use_last_starter_or_backup_when_listed_out():
    import pandas as pd
    from nfl_market.predict import BACKUP_QB, expected_starters
    d = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "home_team": ["A", "A", "A"], "away_team": ["B", "C", "D"],
                      "home_qb_id": ["star", None, None], "away_qb_id": ["b1", None, None]})
    out = expected_starters(d, {("g3", "home"): 1})
    assert list(out.home_qb_id) == ["star", "star", BACKUP_QB]      # g3: injury report lists the starter out
    assert out.away_qb_id.iloc[1] == BACKUP_QB                       # team C has no earlier starter on record
    assert list(out.qb_known) == [True, False, False]
