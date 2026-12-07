"""Player cards: season totals saved by stats_pull, served by /players, and linked into /mismatches."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from nfl_market import api
from nfl_market.collect.stats_pull import save_player_cards
from nfl_market.db import connect


def _weekly():
    rows = []
    for wk in (1, 2, 3, 4):
        rows.append(dict(player_id="qb1", player_display_name="Pat Passer", position="QB", team="KC", week=wk,
                         headshot_url="https://example.com/qb1.png", passing_yards=250, passing_tds=2,
                         passing_interceptions=0, rushing_yards=10, rushing_tds=0, receptions=0, targets=0,
                         receiving_yards=0, receiving_tds=0))
        rows.append(dict(player_id="wr1", player_display_name="Will Wideout", position="WR",
                         team="BUF" if wk < 4 else "KC", week=wk, headshot_url=None, passing_yards=0,
                         passing_tds=0, passing_interceptions=0, rushing_yards=0, rushing_tds=0, receptions=5,
                         targets=8, receiving_yards=60, receiving_tds=1 if wk == 2 else 0))
        rows.append(dict(player_id="k1", player_display_name="Kicker", position="K", team="KC", week=wk,
                         headshot_url=None, passing_yards=0, passing_tds=0, passing_interceptions=0, rushing_yards=0,
                         rushing_tds=0, receptions=0, targets=0, receiving_yards=0, receiving_tds=0))
    return pd.DataFrame(rows)


@pytest.fixture
def client(tmp_path, monkeypatch):
    conn = connect(str(tmp_path / "t.db"))
    conn.execute("INSERT INTO nfl_games (game_id, season, week, home_team, away_team) VALUES ('g', 2026, 1, 'KC', 'BUF')")
    save_player_cards(conn, 2026, _weekly()); conn.commit()
    monkeypatch.setattr(api, "connect", lambda: connect(str(tmp_path / "t.db")))
    return TestClient(api.app), conn


def test_cards_keep_skill_players_and_latest_team(client):
    _, conn = client
    rows = dict(conn.execute("SELECT player_id, team FROM player_cards").fetchall())
    assert rows == {"qb1": "KC", "wr1": "KC"}                  # kicker skipped; traded WR shows his newest team


def test_players_endpoint_per_game_and_filters(client):
    c, _ = client
    d = c.get("/players?team=kc").json()
    assert d["team"] == "KC" and [p["player"] for p in d["players"]] == ["Pat Passer", "Will Wideout"]
    qb = d["players"][0]
    assert qb["games"] == 4 and qb["pass_td"] == 8 and qb["per_game"]["pass_yds"] == 250.0
    assert qb["headshot_url"] == "https://example.com/qb1.png"
    assert [p["player"] for p in c.get("/players?position=WR").json()["players"]] == ["Will Wideout"]
