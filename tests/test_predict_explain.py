from collections import namedtuple
from nfl_market.predict import explain

Row = namedtuple("Row", "elo_diff form_diff inj_known home_team away_team home_qb_out away_qb_out home_out_n away_out_n")


def test_explain_runs_and_names_the_teams():
    text = explain(Row(40.0, 2.5, 1, "PIT", "HOU", 0, 0, 3, 4))
    assert "PIT" in text and "Elo" in text
