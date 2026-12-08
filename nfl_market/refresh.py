"""Keeps the site's data fresh by itself, so nobody has to run the pull commands by hand.

When the website starts, a background thread checks every minute (and right away whenever the page is opened or
refreshed) which data is out of date, and re-pulls only that. The page never waits for it: it shows what is saved,
and swaps in the new numbers once the refresh finishes.

How fresh each piece is kept (re-pulled once it is older than this):
  prices       Kalshi prices for open games                      every 5 minutes
  games        schedule, scores, Vegas lines, injury reports     every 10 minutes while games are on, else hourly
  predictions  model v2 win probabilities                        whenever games/injuries changed, and every 6 hours
  results      settled Kalshi markets, price history, paper-trade table   hourly
  stats        team stats, matchups, player cards, report card  every 6 hours
  news         team news links for teams playing this week       every 3 hours

A job that fails (no internet, a source is down) keeps the old data and is retried after 10 minutes.
Each job's last run is saved in the refresh_log table and shown by GET /status.

Turn it off with the environment variable NFL_AUTO_REFRESH=0 (the tests and the GitHub Actions do).
Run one pass by hand:  python -m nfl_market.refresh          (add --force to re-pull everything)
"""
import hashlib
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from nfl_market.db import connect

MIN, HOUR = 60, 3600
RETRY_AFTER = 10 * MIN          # wait this long after a failed try
CHECK_EVERY = 60                # seconds between background checks
FIRST_SEASON = 2018             # an empty database is filled from this season on
SERIES = "KXNFLGAME"
ET = ZoneInfo("America/New_York")


def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def _parse(s):
    if not s:
        return None
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def current_season(today=None):
    """NFL season a date belongs to: March-December is that year's season, January-February the previous one's."""
    today = today or datetime.now(ET).date()
    return today.year if today.month >= 3 else today.year - 1


def games_on_now(conn, now=None):
    """True if a game kicked off in the last 5 hours (or starts within 30 minutes) and has no final score yet."""
    now = now or _now()
    rows = conn.execute("SELECT gameday, gametime FROM nfl_games WHERE home_score IS NULL AND gameday BETWEEN ? AND ?",
                        ((now - timedelta(days=1)).date().isoformat(), (now + timedelta(days=1)).date().isoformat())).fetchall()
    for day, t in rows:
        try:
            kick = datetime.fromisoformat(f"{day}T{t or '13:00'}").replace(tzinfo=ET)
        except ValueError:
            continue
        if kick - timedelta(minutes=30) <= now <= kick + timedelta(hours=5):
            return True
    return False


def _games_fingerprint(conn, season):
    """Changes whenever a score, line or injury flag changes for the season, so predictions re-run only when needed."""
    rows = conn.execute("SELECT * FROM nfl_games WHERE season=? ORDER BY game_id", (season,)).fetchall()
    return hashlib.sha1(repr(rows).encode()).hexdigest()


# ------------------------------------------- the jobs (each returns (short note, whether the page's data changed))

def job_prices(conn):
    from nfl_market.collect.kalshi_pull import pull_series
    n = pull_series(SERIES, status="open", skip_unchanged=True)
    return f"{n} changed prices", n > 0


def job_games(conn):
    from nfl_market.collect import nfl_pull
    season = current_season()
    have = conn.execute("SELECT COUNT(*) FROM nfl_games").fetchone()[0]
    before = _games_fingerprint(conn, season)
    if have == 0:                       # brand-new database: fill the history the models train on
        nfl_pull.main(FIRST_SEASON, season)
    else:                               # load last season too (for "usual starting QB"), but only rewrite this season
        nfl_pull.main(season - 1, season, save_from=season)
    changed = _games_fingerprint(conn, season) != before
    if changed:
        _set(conn, "games_changed", note="games changed")
    return ("changed" if changed else "no change"), changed


def job_predictions(conn):
    from nfl_market import predict
    predict.main()
    return "predictions rewritten", True


def job_results(conn):
    from nfl_market import build_dataset
    from nfl_market.collect import kalshi_backfill
    from nfl_market.collect.kalshi_pull import pull_series
    pull_series(SERIES, skip_unchanged=True)          # every market, so finished games show as settled
    kalshi_backfill.main(SERIES)                       # price history for newly settled games
    build_dataset.main()                               # paper trades / report tables
    return "settled markets updated", True


def job_stats(conn):
    from nfl_market.collect import stats_pull
    stats_pull.main()
    return "stats rebuilt", True


def job_news(conn):
    from nfl_market.collect import news_pull
    news_pull.main([])
    return "news pulled", True


def predictions_due(conn, now, row):
    """Re-predict when games changed since the last prediction run, or every 6 hours."""
    if row is None or not row["last_ok"]:
        return True
    gc = _get(conn, "games_changed")
    if gc and gc["last_ok"] and _parse(gc["last_ok"]) > _parse(row["last_ok"]):
        return True
    return now - _parse(row["last_ok"]) > timedelta(hours=6)


# name, how old the data may get (seconds; a function of the connection for "games"), function, label for the page
JOBS = [
    ("prices", 5 * MIN, job_prices, "Kalshi prices"),
    ("games", lambda c: 10 * MIN if games_on_now(c) else HOUR, job_games, "Schedule, scores and injuries"),
    ("predictions", None, job_predictions, "Model predictions"),
    ("results", HOUR, job_results, "Settled markets and paper trades"),
    ("stats", 6 * HOUR, job_stats, "Team stats and player cards"),
    ("news", 3 * HOUR, job_news, "Team news"),
]


# ---------------------------------------------------------------- bookkeeping in the refresh_log table

def _get(conn, job):
    r = conn.execute("SELECT job, last_ok, last_try, last_error, seconds FROM refresh_log WHERE job=?", (job,)).fetchone()
    return None if r is None else dict(zip(("job", "last_ok", "last_try", "last_error", "seconds"), r))


def _set(conn, job, ok=True, started=None, error=None, seconds=None, note=None):
    now = _iso(_now())
    prev = _get(conn, job) or {}
    conn.execute("INSERT OR REPLACE INTO refresh_log (job, last_ok, last_try, last_error, seconds) VALUES (?,?,?,?,?)",
                 (job, now if ok else prev.get("last_ok"), _iso(started) if started else now, error, seconds))
    conn.commit()


def is_due(conn, name, ttl, now=None):
    now = now or _now()
    row = _get(conn, name)
    if row and row["last_error"] and row["last_try"] and now - _parse(row["last_try"]) < timedelta(seconds=RETRY_AFTER):
        return False                                   # failed recently: give the source a rest
    if name == "predictions":
        return predictions_due(conn, now, row)
    if row is None or not row["last_ok"]:
        return True
    ttl = ttl(conn) if callable(ttl) else ttl
    return now - _parse(row["last_ok"]) > timedelta(seconds=ttl)


def run_once(force=False, only=None, on_job=None, on_changed=None):
    """Run every job that is due (all of them with force=True). Returns ({job: 'ok: note' | 'error: ...' | 'skipped'},
    whether any job saved new data)."""
    out, changed = {}, False
    for name, ttl, fn, _label in JOBS:
        if only and name not in only:
            continue
        conn = connect()
        try:
            if not (force or is_due(conn, name, ttl)):
                out[name] = "skipped"
                continue
            if on_job:
                on_job(name)
            started = _now()
            print(f"[refresh] {name}: starting", flush=True)
            try:
                note, did_change = fn(conn)
                changed = changed or did_change
                if did_change and on_changed:
                    on_changed(name)            # the page can show this job's new data without waiting for the rest
                _set(conn, name, started=started, seconds=round(time.time() - started.timestamp(), 1))
                out[name] = f"ok: {note}"
            except BaseException as e:                 # noqa: BLE001 (SystemExit from a CLI helper included)
                if isinstance(e, KeyboardInterrupt):
                    raise
                msg = f"{type(e).__name__}: {e}"[:300]
                traceback.print_exc()
                _set(conn, name, ok=False, started=started, error=msg,
                     seconds=round(time.time() - started.timestamp(), 1))
                out[name] = f"error: {msg}"
            print(f"[refresh] {name}: {out[name]}", flush=True)
        finally:
            conn.close()
    return out, changed


# ---------------------------------------------------------------- the background thread the website starts

class Refresher:
    def __init__(self):
        self._wake = threading.Event()
        self._force = False
        self._thread = None
        self._stop = False
        self.running = False
        self.current = None
        self.version = 0                 # goes up each time a pass saves new data; the page re-draws when it changes

    @staticmethod
    def enabled():
        return os.environ.get("NFL_AUTO_REFRESH", "1").strip().lower() not in ("0", "false", "no", "off")

    def start(self):
        if not self.enabled() or (self._thread and self._thread.is_alive()):
            return
        self._stop = False
        try:                                           # readers never wait on the refresher's writes
            c = connect(); c.execute("PRAGMA journal_mode=WAL"); c.close()
        except Exception:                              # noqa: BLE001
            pass
        self._thread = threading.Thread(target=self._loop, name="nfl-refresh", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop = True
        self._wake.set()

    def kick(self, force=False):
        """Ask for a check now (the page calls this on every load). Never blocks."""
        self._force = self._force or force
        self._wake.set()

    def _bump(self, _job):
        self.version += 1

    def _loop(self):
        while not self._stop:
            force, self._force = self._force, False
            self._wake.clear()
            self.running = True
            try:
                run_once(force=force, on_job=lambda n: setattr(self, "current", n), on_changed=self._bump)
            except Exception:                          # noqa: BLE001 (never let the thread die)
                traceback.print_exc()
            finally:
                self.running, self.current = False, None
            self._wake.wait(CHECK_EVERY)

    def status(self):
        conn = connect()
        try:
            jobs = {}
            for name, _ttl, _fn, label in JOBS:
                row = _get(conn, name) or {}
                jobs[name] = {"label": label, "last_ok": row.get("last_ok"), "last_error": row.get("last_error"),
                              "last_try": row.get("last_try"), "seconds": row.get("seconds")}
        finally:
            conn.close()
        return {"enabled": self.enabled() and bool(self._thread and self._thread.is_alive()),
                "running": self.running, "current": self.current, "version": self.version, "jobs": jobs}


refresher = Refresher()


if __name__ == "__main__":
    print(run_once(force="--force" in sys.argv)[0])
