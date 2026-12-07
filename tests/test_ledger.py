import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from nfl_market import ledger
from nfl_market.db import connect

NOW = datetime(2026, 12, 6, 14, 0, tzinfo=timezone.utc)


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    # one future game (HOU@PIT, Sunday night) and one that already kicked off
    c.executemany("INSERT INTO nfl_games (game_id, season, week, game_type, gameday, home_team, away_team, home_score, away_score, gametime) VALUES (?,?,?,?,?,?,?,?,?,?)", [
        ("g1", 2026, 14, "REG", "2026-12-06", "PIT", "HOU", None, None, "20:20"),
        ("g2", 2026, 14, "REG", "2026-12-06", "NE", "BUF", None, None, "08:00")])   # 8:00 ET = already past at NOW
    c.executemany("INSERT INTO predictions (game_id, model_home_prob, updated_at) VALUES (?,?,?)", [("g1", .46, "x"), ("g2", .50, "x")])
    c.executemany("INSERT INTO kalshi_snapshots (pulled_at, ticker, status, yes_bid, yes_ask, last_price, raw_json) VALUES (?,?,?,?,?,?,'{}')", [
        ("2026-12-06T11:00:00", "KXNFLGAME-26DEC06HOUPIT-HOU", "active", .54, .56, .55),
        ("2026-12-06T11:00:00", "KXNFLGAME-26DEC06HOUPIT-PIT", "active", .44, .46, .45)])
    c.commit()
    return c


def test_logs_future_games_and_refuses_started_ones(conn):
    r = ledger.log_upcoming(conn, NOW)
    assert r == {"added": 1, "unchanged": 0, "already_started": 1}
    assert conn.execute("SELECT game_id FROM ledger").fetchall() == [("g1",)]


def test_identical_numbers_are_not_logged_twice_but_changes_are(conn):
    ledger.log_upcoming(conn, NOW)
    assert ledger.log_upcoming(conn, NOW + timedelta(hours=1))["added"] == 0
    conn.execute("UPDATE predictions SET model_home_prob=.40 WHERE game_id='g1'")
    assert ledger.log_upcoming(conn, NOW + timedelta(hours=2))["added"] == 1


def test_chain_verifies_and_detects_tampering(conn):
    ledger.log_upcoming(conn, NOW)
    conn.execute("UPDATE predictions SET model_home_prob=.40 WHERE game_id='g1'")
    ledger.log_upcoming(conn, NOW + timedelta(hours=1))
    assert ledger.verify(conn)[0]
    conn.execute("UPDATE ledger SET model_home_prob=0.99 WHERE id=1")        # rewrite history
    ok, n, bad = ledger.verify(conn)
    assert not ok and bad == 1


def test_official_forecast_is_last_entry_before_kickoff_and_grades(conn):
    ledger.log_upcoming(conn, NOW)
    conn.execute("UPDATE predictions SET model_home_prob=.40 WHERE game_id='g1'")
    ledger.log_upcoming(conn, NOW + timedelta(hours=1))
    conn.execute("UPDATE nfl_games SET home_score=20, away_score=17 WHERE game_id='g1'")   # PIT (home) wins
    s = ledger.summary(conn)
    assert s["graded"] == 1 and s["chain_ok"]
    assert s["model_brier"] == pytest.approx((0.40 - 1) ** 2, abs=1e-3)       # uses .40, the later pre-kickoff entry
    assert s["market_brier"] == pytest.approx((0.45 / (0.45 + 0.55) - 1) ** 2, abs=2e-3)


def test_entry_logged_after_kickoff_never_counts(conn):
    ledger.log_upcoming(conn, NOW)
    late = "2026-12-07T05:00:00+00:00"
    row = ("2026-12-07T05:00:00+00:00", "g1", 2026, 14, "2026-12-06", "HOU", "PIT", "2026-12-07T01:20:00+00:00", .99, .5, "home", .5, .99, 1)
    ledger_prev = conn.execute("SELECT hash FROM ledger ORDER BY id DESC LIMIT 1").fetchone()[0]
    conn.execute(f"INSERT INTO ledger ({','.join(ledger.FIELDS)}, prev_hash, hash) VALUES ({','.join('?' * 16)})",
                 row + (ledger_prev, ledger.chain_hash(ledger_prev, row)))
    conn.execute("UPDATE nfl_games SET home_score=3, away_score=10 WHERE game_id='g1'")
    assert ledger.official(conn).model_home_prob.iloc[0] == pytest.approx(.46)   # the post-kickoff .99 is ignored


def test_paper_pnl_includes_fee():
    assert ledger.paper_pnl(0.5, 0.6, True) == pytest.approx(0.5 - 0.0175)
    assert ledger.paper_pnl(0.5, 0.6, False) == pytest.approx(-0.5175)


def test_restore_roundtrip_and_rejects_edits(conn, tmp_path, monkeypatch):
    ledger.log_upcoming(conn, NOW)
    monkeypatch.setattr(ledger, "DATA", tmp_path)
    ledger.export(conn)
    fresh = connect(str(tmp_path / "fresh.db"))
    assert ledger.restore(fresh, tmp_path / "ledger.csv") == 1 and ledger.verify(fresh)[0]
    bad = (tmp_path / "ledger.csv").read_text().replace("0.46", "0.99")
    (tmp_path / "bad.csv").write_text(bad)
    other = connect(str(tmp_path / "other.db"))
    with pytest.raises(ValueError):
        ledger.restore(other, tmp_path / "bad.csv")


def test_ledger_endpoint_on_empty_database(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import nfl_market.api as api
    db = str(tmp_path / "api.db")
    monkeypatch.setattr(api, "connect", lambda: connect(db))
    r = TestClient(api.app).get("/ledger")
    assert r.status_code == 200 and r.json()["chain_ok"] is True and r.json()["graded"] == 0
