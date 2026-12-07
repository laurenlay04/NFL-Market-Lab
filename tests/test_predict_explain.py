from collections import namedtuple
from nfl_market.predict import explain

Row = namedtuple("Row", "elo_diff form_diff inj_known home_team away_team home_qb_out away_qb_out home_out_n away_out_n")


def test_explain_runs_and_names_the_teams():
    text = explain(Row(40.0, 2.5, 1, "PIT", "HOU", 0, 0, 3, 4))
    assert "PIT" in text and "Elo" in text


def test_expected_starters_use_projection_last_starter_or_backup_when_listed_out():
    import pandas as pd
    from nfl_market.predict import BACKUP_QB, expected_starters
    d = pd.DataFrame({"game_id": ["g1", "g2", "g3", "g4"], "home_team": ["A", "A", "A", "A"], "away_team": ["B", "C", "D", "E"],
                      "home_score": [20, None, None, None], "away_score": [10, None, None, None],
                      "home_qb_id": ["star", None, "star", "other"], "away_qb_id": ["b1", None, None, None]})
    out = expected_starters(d, {("g3", "home"): 1, ("g4", "home"): 1})
    assert out.home_qb_id.iloc[1] == "star"                          # no projection: last starter
    assert out.home_qb_id.iloc[2] == BACKUP_QB                       # projection is the starter, but he is listed out
    assert out.home_qb_id.iloc[3] == "other"                         # projection already names someone else: keep it
    assert out.away_qb_id.iloc[1] == BACKUP_QB                       # team C has no earlier starter on record
    assert list(out.qb_known) == [True, False, False, False]


def _v2_row(**kw):
    from types import SimpleNamespace
    base = dict(home_team="IND", away_team="BAL", ridge_margin=-2.0, net_epa_diff=-0.05, qb_val_diff=1.5,
                home_qb_delta=0.0, away_qb_delta=0.0, final_week_diff=0, home_field=2.0, qb_known=False)
    base.update(kw); return SimpleNamespace(**base)


def test_explain_v2_names_the_team_that_actually_changed_qb():
    from nfl_market.predict import explain_v2
    t = explain_v2(_v2_row(home_qb_delta=3.0))               # IND upgraded; BAL kept its starter
    assert "IND is starting a stronger-rated QB" in t and "BAL is starting" not in t
    t = explain_v2(_v2_row(away_qb_delta=-4.0))              # BAL downgraded
    assert "BAL is starting a weaker-rated QB" in t and "IND is starting" not in t
    assert "projected starters" in explain_v2(_v2_row()) and "actual starters" in explain_v2(_v2_row(qb_known=True))


def test_predict_falls_back_to_v1_when_v2_fails(monkeypatch):
    from nfl_market import predict
    calls = []
    monkeypatch.setattr(predict, "main_v2", lambda conn, season: (_ for _ in ()).throw(OSError("download failed")))
    monkeypatch.setattr(predict, "main_v1", lambda conn, season: calls.append(season) or ([], "v1 FALLBACK"))
    class C:
        def execute(self, *a): return self
        def fetchone(self): return (2026,)
        def executemany(self, *a): pass
        def commit(self): pass
    monkeypatch.setattr(predict, "connect", lambda: C())
    predict.main()
    assert calls == [2026]
