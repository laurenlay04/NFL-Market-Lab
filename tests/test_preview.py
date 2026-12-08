"""The /preview endpoint pulls one game's evidence together and must not break when parts are missing."""
from fastapi.testclient import TestClient


def test_preview_with_sparse_data(tmp_path, monkeypatch):
    import nfl_market.api as api
    from nfl_market.db import connect
    db = str(tmp_path / "pv.db"); c = connect(db)
    past = [("g1", "2026-11-01", "SEA", "DAL", 24, 17), ("g2", "2026-11-08", "DAL", "PHI", 20, 27),
            ("g3", "2025-10-05", "DAL", "SEA", 30, 10)]
    for gid, day, h, a, hs, as_ in past:
        c.execute("INSERT INTO nfl_games (game_id, season, game_type, gameday, home_team, away_team, home_score, away_score) VALUES (?,?,?,?,?,?,?,?)",
                  (gid, int(day[:4]), "REG", day, h, a, hs, as_))
    c.execute("INSERT INTO nfl_games (game_id, season, week, game_type, gameday, gametime, home_team, away_team, spread_line, total_line, home_moneyline, away_moneyline) "
              "VALUES ('up',2026,13,'REG','2026-12-07','20:15','SEA','DAL',6,51.5,-263,216)")
    c.commit()
    monkeypatch.setattr(api, "connect", lambda: connect(db))
    cl = TestClient(api.app)
    d = cl.get("/preview/up").json()
    assert d["game"]["home_team"] == "SEA" and d["game"]["away_team"] == "DAL"
    v = d["vegas"]                                   # no-vig: the two implied chances are rescaled to sum to 1
    assert 0.69 < v["home_prob"] < 0.70 and v["overround_pct"] > 0
    assert [g["opponent"] for g in d["recent"]["away"]] == ["PHI", "SEA", "SEA"]   # newest first, both home and away games
    assert d["recent"]["away"][0]["result"] == "L"
    assert len(d["head_to_head"]) == 2
    assert d["kalshi"] is None and d["ledger"] == []
    assert cl.get("/preview/nope").status_code == 404
