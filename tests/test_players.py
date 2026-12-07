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


def test_cards_keep_skill_players_and_split_traded_players_by_team(client):
    _, conn = client
    rows = sorted(conn.execute("SELECT player_id, team, games, rec_yds, rec_td FROM player_cards").fetchall())
    assert rows == [("qb1", "KC", 4, 0.0, 0),                  # kicker skipped
                    ("wr1", "BUF", 3, 180.0, 1), ("wr1", "KC", 1, 60.0, 0)]   # traded WR: each team only sees its own games


def test_old_single_key_table_is_rebuilt(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE player_cards (season INTEGER, player_id TEXT, player TEXT, team TEXT, position TEXT, headshot_url TEXT,"
                " games INTEGER, pass_yds REAL, pass_td INTEGER, interceptions INTEGER, rush_yds REAL, rush_td INTEGER,"
                " receptions INTEGER, targets INTEGER, rec_yds REAL, rec_td INTEGER, PRIMARY KEY (season, player_id))")
    old.commit(); old.close()
    conn = connect(path)
    save_player_cards(conn, 2026, _weekly())
    assert conn.execute("SELECT COUNT(*) FROM player_cards WHERE player_id='wr1'").fetchone()[0] == 2


def test_players_endpoint_per_game_and_filters(client):
    c, _ = client
    d = c.get("/players?team=kc").json()
    assert d["team"] == "KC" and [p["player"] for p in d["players"]] == ["Pat Passer", "Will Wideout"]
    assert d["players"][1]["games"] == 1 and d["players"][1]["rec_yds"] == 60.0   # only his KC game
    qb = d["players"][0]
    assert qb["games"] == 4 and qb["pass_td"] == 8 and qb["per_game"]["pass_yds"] == 250.0
    assert qb["headshot_url"] == "https://example.com/qb1.png"
    wr = c.get("/players?position=WR").json()["players"]          # league-wide: one card per team he played for
    assert [(p["player"], p["team"]) for p in wr] == [("Will Wideout", "BUF"), ("Will Wideout", "KC")]
