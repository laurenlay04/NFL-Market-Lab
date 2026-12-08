"""The background refresher re-pulls only stale data, keeps old data when a source fails, and /status reports it."""
from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _setup(tmp_path, monkeypatch, jobs):
    import nfl_market.refresh as rf
    from nfl_market.db import connect
    db = str(tmp_path / "r.db")
    monkeypatch.setattr(rf, "connect", lambda: connect(db))
    monkeypatch.setattr(rf, "JOBS", jobs)
    return rf, db


def test_current_season():
    from nfl_market.refresh import current_season
    assert current_season(date(2026, 12, 8)) == 2026
    assert current_season(date(2027, 1, 20)) == 2026
    assert current_season(date(2027, 9, 10)) == 2027


def test_runs_due_jobs_then_skips_until_stale(tmp_path, monkeypatch):
    calls = []
    jobs = [("prices", 300, lambda c: (calls.append("prices"), ("1 changed", True))[1], "Prices"),
            ("stats", 3600, lambda c: (calls.append("stats"), ("ok", True))[1], "Stats")]
    rf, db = _setup(tmp_path, monkeypatch, jobs)
    res, changed = rf.run_once()
    assert calls == ["prices", "stats"] and changed and res["prices"].startswith("ok")
    res, changed = rf.run_once()                      # fresh now: nothing runs
    assert calls == ["prices", "stats"] and not changed and res == {"prices": "skipped", "stats": "skipped"}
    later = datetime.now(timezone.utc) + timedelta(minutes=6)
    c = rf.connect()
    assert rf.is_due(c, "prices", 300, now=later) and not rf.is_due(c, "stats", 3600, now=later)
    rf.run_once(force=True)
    assert calls.count("prices") == 2


def test_failed_job_keeps_last_ok_and_waits_before_retry(tmp_path, monkeypatch):
    state = {"fail": False}

    def job(c):
        if state["fail"]:
            raise ConnectionError("no internet")
        return "ok", True
    rf, db = _setup(tmp_path, monkeypatch, [("news", 60, job, "News")])
    rf.run_once()
    ok_at = rf._get(rf.connect(), "news")["last_ok"]
    state["fail"] = True
    res, changed = rf.run_once(force=True)
    row = rf._get(rf.connect(), "news")
    assert res["news"].startswith("error: ConnectionError") and not changed
    assert row["last_ok"] == ok_at and "no internet" in row["last_error"]
    soon = datetime.now(timezone.utc) + timedelta(minutes=2)
    assert not rf.is_due(rf.connect(), "news", 60, now=soon)            # resting after a failure
    assert rf.is_due(rf.connect(), "news", 60, now=soon + timedelta(minutes=10))


def test_predictions_rerun_when_games_change(tmp_path, monkeypatch):
    rf, db = _setup(tmp_path, monkeypatch, [])
    c = rf.connect()
    assert rf.is_due(c, "predictions", None)                            # never run
    rf._set(c, "predictions")
    assert not rf.is_due(c, "predictions", None)
    later = datetime.now(timezone.utc) + timedelta(seconds=2)
    c.execute("INSERT INTO refresh_log (job, last_ok, last_try) VALUES ('games_changed', ?, ?)",
              (later.isoformat(timespec="seconds"),) * 2)
    assert rf.is_due(c, "predictions", None, now=later)
    assert rf.is_due(c, "predictions", None, now=datetime.now(timezone.utc) + timedelta(hours=7))


def test_games_on_now(tmp_path, monkeypatch):
    from zoneinfo import ZoneInfo
    rf, db = _setup(tmp_path, monkeypatch, [])
    c = rf.connect()
    c.execute("INSERT INTO nfl_games (game_id, season, gameday, gametime, home_team, away_team) "
              "VALUES ('g', 2026, '2026-12-07', '20:15', 'SEA', 'DAL')")
    kick = datetime(2026, 12, 7, 20, 15, tzinfo=ZoneInfo("America/New_York"))
    assert rf.games_on_now(c, kick + timedelta(hours=1))
    assert not rf.games_on_now(c, kick - timedelta(hours=3))
    assert not rf.games_on_now(c, kick + timedelta(hours=6))


def test_status_keeps_old_fields_and_adds_refresh_info(tmp_path, monkeypatch):
    import nfl_market.api as api
    rf, db = _setup(tmp_path, monkeypatch, [("prices", 300, lambda c: ("x", True), "Kalshi prices"),
                                            ("games", 3600, lambda c: ("x", True), "Games"),
                                            ("stats", 3600, lambda c: ("x", True), "Stats")])
    from nfl_market.db import connect
    monkeypatch.setattr(api, "connect", lambda: connect(db))
    c = connect(db)
    c.execute("INSERT INTO kalshi_snapshots (pulled_at, ticker, raw_json) VALUES ('2026-12-01T00:00:00+00:00', 't', '{}')")
    c.commit()
    cl = TestClient(api.app)
    s = cl.get("/status").json()
    for k in ("prices_updated", "predictions_updated", "news_updated", "season", "completed_games",
              "paper_trades_ready", "stats_ready"):
        assert k in s
    assert s["prices_updated"] == "2026-12-01T00:00:00+00:00"
    assert s["auto_refresh"]["enabled"] is False                         # tests never start the thread
    rf.run_once(only={"prices"})
    s = cl.get("/status").json()
    assert s["prices_updated"] > "2026-12-01T00:00:00+00:00"            # "checked" time counts even if nothing changed
    assert s["auto_refresh"]["jobs"]["prices"]["last_ok"]
    assert cl.post("/refresh").json()["started"] is True
