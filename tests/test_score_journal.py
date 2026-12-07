import pandas as pd
import pytest
from nfl_market.research.score_journal import derive, grade, parlay_outcomes, summarize, wilson


def test_derive_everything_from_points():
    a = derive({"Houston points": 20, "Pittsburgh points": 17, "Pittsburgh team rushing yards": 90})
    assert a["Total points"] == 37 and a["Houston wins"] == 1 and a["Pittsburgh wins"] == 0
    assert a["Total under 38.5"] == 1 and a["Game decided by 8 or fewer"] == 1 and a["Pittsburgh team rush over 100.5"] == 0


def test_parlay_needs_every_leg():
    a = derive({"Houston points": 20, "Pittsburgh points": 17, "Stroud 2+ passing TDs": 0})
    assert parlay_outcomes(a)["PARLAY HOU A"] == 1.0
    assert parlay_outcomes(a)["PARLAY HOU B"] == 0.0


def journal():
    return pd.DataFrame([
        dict(game="g", logged_at="2026-12-06 18:52 CT", who="Claude", item="Houston wins", type="probability", estimate=0.54, low_80=None, high_80=None, actual=None, result=None),
        dict(game="g", logged_at="2026-12-06 19:28 CT (LIVE: Q1)", who="Claude", item="Total points", type="range", estimate=38, low_80=27, high_80=49, actual=None, result=None),
        dict(game="g", logged_at=None, who="Lauren", item="Houston wins", type="probability", estimate=None, low_80=None, high_80=None, actual=None, result=None),
    ])


def test_grading_and_labels():
    g = grade(journal(), {"Houston points": 24, "Pittsburgh points": 10})
    assert g.result.tolist() == ["happened", "hit", "ungraded"]          # blank Lauren pick is counted, not hidden
    assert g.phase.tolist() == ["pregame", "in-game", "pregame"]


def test_brier_matches_hand_calculation():
    g = grade(journal(), {"Houston points": 24, "Pittsburgh points": 10})
    assert "0.212" in summarize(g)            # (0.54 - 1)^2 = 0.2116


def test_wilson_interval_contains_the_rate():
    lo, hi = wilson(8, 10)
    assert lo < 0.8 < hi and 0 <= lo and hi <= 1
