import numpy as np
import pandas as pd
import pytest
from nfl_market.live import feed, lag, logger, wp_model
from nfl_market.db import connect


def espn_event(**o):
    d = {"id": "401", "date": "2026-12-07T01:20Z", "competitions": [{
        "status": {"displayClock": "4:32", "period": 3, "type": {"state": "in"}},
        "competitors": [{"homeAway": "home", "score": "13", "team": {"id": "23", "abbreviation": "PIT"}},
                        {"homeAway": "away", "score": "10", "team": {"id": "34", "abbreviation": "HOU"}}],
        "situation": {"down": 2, "distance": 7, "possession": "34", "possessionText": "PIT 29", "homeTimeouts": 2, "awayTimeouts": 3}}]}
    d["competitions"][0]["situation"].update(o); return d


def test_parse_event_reads_state_and_ball_position():
    g = feed.parse_event(espn_event())
    assert (g["home"], g["away"], g["qtr"], g["secs"]) == ("PIT", "HOU", 3, 272 + 900)       # 4:32 left in Q3 = 272 s + the whole 4th quarter
    assert (g["offense"], g["down"], g["ydstogo"]) == ("HOU", 2, 7)
    assert g["yardline_100"] == 29.0                       # HOU has the ball on PIT's 29: 29 yards from the end zone
    assert (g["home_to"], g["away_to"]) == (2, 3)


def test_ball_on_own_side_and_name_fixes():
    g = feed.parse_event(espn_event(possessionText="HOU 29"))
    assert g["yardline_100"] == 71.0
    ev = espn_event(); ev["competitions"][0]["competitors"][0]["team"]["abbreviation"] = "WSH"
    assert feed.parse_event(ev)["home"] == "WAS"


def test_bad_payloads_return_none_not_exceptions():
    assert feed.parse_event({}) is None and feed.parse_event({"competitions": []}) is None
    g = feed.parse_event(espn_event(possession=None, possessionText=None)); assert g["offense"] is None and g["yardline_100"] is None
    assert feed.clock_to_secs("garbage", 2) is None and feed.clock_to_secs("1:00", 5) is None       # overtime unsupported


def test_wp_features_have_the_right_shape_and_goal_to_go():
    X = wp_model.make_features(7, 600, 600, 4, 1, 3, 1, 3, 2, 2, 3.5)
    assert X.shape == (1, len(wp_model.FEATS)) and X[0, wp_model.FEATS.index("goal_to_go")] == 1.0


@pytest.fixture(scope="module")
def tiny_model():
    r = np.random.default_rng(0); n = 6000
    hd = r.integers(-21, 22, n); secs = r.uniform(0, 3600, n); sp = r.normal(0, 6, n)
    y = (r.random(n) < 1 / (1 + np.exp(-(hd / np.sqrt(secs / 60 + 1) * 1.1 + sp * .05)))).astype(float)
    X = wp_model.make_features(hd, secs, np.where(secs > 1800, secs - 1800, secs), np.where(secs > 2700, 1, np.where(secs > 1800, 2, np.where(secs > 900, 3, 4))),
                               r.integers(0, 2, n), r.uniform(1, 99, n), r.integers(0, 5, n), r.integers(1, 15, n), 3, 3, sp)
    return wp_model.fit(pd.DataFrame(X, columns=wp_model.FEATS).assign(y=y))


def test_model_is_monotone_in_the_lead_and_refuses_overtime(tiny_model):
    base = dict(secs=700, half_secs=700, qtr=4, off_home=1, yardline_100=60, down=1, ydstogo=10, home_to=3, away_to=3, spread=0)
    ps = [wp_model.predict(tiny_model, home_diff=d, **base) for d in (-14, -7, 0, 7, 14)]
    assert ps == sorted(ps) and ps[-1] > 0.8 > 0.2 > ps[0] - 0.0001 or ps[0] < 0.2
    assert wp_model.predict(tiny_model, home_diff=0, **{**base, "qtr": 5}) is None
    assert wp_model.predict(tiny_model, home_diff=0, **{**base, "off_home": None}) is None


def test_tick_writes_a_row_and_keeps_raw_on_request(tmp_path, tiny_model):
    conn = connect(str(tmp_path / "t.db")); g = feed.parse_event(espn_event())
    row = logger.tick(conn, tiny_model, g, espn_event(), 3.0, (0.40, 0.44, 0.42), now=1000.0, keep_raw=True)
    assert row["wp_model"] is not None and 0 < row["wp_model"] < 1
    r = conn.execute("SELECT game, k_mid, raw_json FROM live_ticks").fetchone()
    assert r[0] == "2026-12-07 HOU@PIT" and r[1] == 0.42 and r[2].startswith("{")
    logger.tick(conn, tiny_model, g, espn_event(), None, None, now=1005.0)                   # no spread / no Kalshi: still logs, model blank
    assert conn.execute("SELECT wp_model, k_mid FROM live_ticks WHERE ts=1005").fetchone() == (None, None)


def synth(market_delay, feed_delay=0.0, jump=0.20, tau=6.0):
    """A game with one scoring play at t=300. Kalshi reprices after `market_delay` seconds, smoothing with time constant tau."""
    ts = np.arange(0, 600, 1.0); t_event = 300.0
    score = np.where(ts >= t_event + feed_delay, 7, 0)
    k = np.full(len(ts), 0.50)
    for i, t in enumerate(ts):
        if t > t_event + market_delay:
            k[i] = 0.50 + jump * (1 - np.exp(-(t - t_event - market_delay) / tau))
    return pd.DataFrame({"ts": ts, "home_score": score, "away_score": 0, "k_mid": k, "wp_model": np.where(score > 0, 0.70, 0.50)})


def test_lag_analysis_recovers_a_known_market_delay():
    ev = lag.events(synth(market_delay=12))
    assert len(ev) == 1
    assert 12 < ev[0]["t50"] < 22 and ev[0]["left_0s"] > 0.95 and ev[0]["left_40s"] < 0.1
    assert ev[0]["model_move"] == pytest.approx(0.20, abs=1e-6)


def test_slow_feed_shows_as_negative_lag():
    ev = lag.events(synth(market_delay=2, feed_delay=15))
    assert ev[0]["t50"] < 0 and ev[0]["left_0s"] < 0.2            # the market had already moved before our feed showed the score


def test_small_moves_and_flat_games_are_ignored():
    assert lag.events(synth(market_delay=5, jump=0.01)) == []
    d = synth(5); d["home_score"] = 0; assert lag.events(d) == [] and lag.summarize([]) is None


def test_live_api_endpoints(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import nfl_market.api as api
    db = str(tmp_path / "l.db"); conn = connect(db); s = synth(market_delay=10)
    for r in s.itertuples():
        conn.execute("INSERT INTO live_ticks (ts, game, qtr, secs, home_score, away_score, wp_model, k_mid) VALUES (?,?,?,?,?,?,?,?)",
                     (1000 + r.ts, "2026-12-13 HOU@WAS", 2, 900 - r.ts, r.home_score, r.away_score, r.wp_model, r.k_mid))
    conn.commit(); monkeypatch.setattr(api, "connect", lambda: connect(db)); cl = TestClient(api.app)
    assert cl.get("/live/games").json()["games"][0]["ticks"] == 600
    r = cl.get("/live/ticks", params={"game": "2026-12-13 HOU@WAS", "max_points": 100}).json()
    assert len(r["ticks"]) <= 120 and r["summary"]["events"] == 1 and r["events"][0]["t50"] > 5
    assert cl.get("/live/ticks", params={"game": "nope"}).status_code == 404
