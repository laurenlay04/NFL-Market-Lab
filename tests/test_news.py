"""Daily team news: parsing the free feeds, ranking for game relevance, and the /news endpoint."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from nfl_market import api
from nfl_market.collect import news_pull as n
from nfl_market.db import connect

NOW = datetime(2026, 12, 7, 18, tzinfo=timezone.utc)

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Steelers QB ruled out with ankle injury - Steelers Wire</title><link>https://ex.com/a</link>
<pubDate>Mon, 07 Dec 2026 12:00:00 GMT</pubDate><source url="https://ex.com">Steelers Wire</source></item>
<item><title>Steelers tickets on sale for playoff push - Local Paper</title><link>https://ex.com/b</link>
<pubDate>Mon, 07 Dec 2026 12:00:00 GMT</pubDate><source url="https://ex.com">Local Paper</source></item>
<item><title>Steelers fire offensive coordinator</title><link>https://ex.com/c</link>
<pubDate>Sun, 06 Dec 2026 12:00:00 GMT</pubDate></item>
</channel></rss>"""

ESPN = {"articles": [
    {"headline": "Steelers QB ruled out with ankle injury", "published": "2026-12-07T13:00:00Z",
     "links": {"web": {"href": "https://espn.com/dup"}}},
    {"headline": "Steelers sign veteran receiver Will Wideout", "published": "2026-12-05T10:00:00Z",
     "description": "", "links": {"web": {"href": "https://espn.com/sign"}}},
    {"headline": "No link", "published": "2026-12-05T10:00:00Z"},
]}


def test_parsers_read_google_rss_and_espn():
    g = n.parse_google_rss(RSS)
    assert [i["title"] for i in g][0] == "Steelers QB ruled out with ankle injury"   # " - Source" stripped
    assert g[0]["source"] == "Steelers Wire" and g[0]["published"].tzinfo is not None
    assert g[0]["site"] == "ex.com"                                                 # publisher shown beside Google links
    e = n.parse_espn(ESPN)
    assert len(e) == 2 and e[0]["source"] == "ESPN"


def test_classify_puts_injuries_and_qb_news_first():
    assert n.classify("Star WR questionable with hamstring")[0] == "injury"
    assert n.classify("Rookie quarterback will start Sunday")[0] == "qb"
    assert n.classify("Team fires head coach")[0] == "coaching"
    assert n.classify("Team trades for linebacker")[0] == "roster"
    assert n.classify("Ten things we learned")[0] == "other"


def test_qb_tag_needs_a_playing_status_word():
    assert n.classify("Cowboys QB Dak Prescott encourages cancer screenings")[0] == "other"
    assert n.classify("Former QB Troy Aikman signs new broadcasting deal")[0] != "qb"
    assert n.classify("Hall of Fame quarterback Troy Aikman talks broadcasting")[0] == "other"
    assert n.classify("Steelers QB to start Monday night")[0] == "qb"
    assert n.classify("Texans bench quarterback after three interceptions")[0] == "qb"


def test_rank_drops_noise_dedupes_and_sorts_by_relevance():
    raw = n.parse_google_rss(RSS) + n.parse_espn(ESPN)
    raw.append({"title": "Old news about injuries", "url": "https://ex.com/old", "source": "x",
                "published": NOW - timedelta(days=10), "summary": ""})
    out = n.rank_items(raw, NOW, players=["Wideout"])
    titles = [d["title"] for d in out]
    assert "Steelers tickets on sale for playoff push" not in titles      # noise
    assert "Old news about injuries" not in titles                         # stale
    assert titles.count("Steelers QB ruled out with ankle injury") == 1   # duplicate across sources
    assert out[0]["category"] == "injury"
    signed = next(d for d in out if "Wideout" in d["title"])
    assert signed["players"] == ["Wideout"] and signed["category"] == "roster"
    assert [d["score"] for d in out] == sorted((d["score"] for d in out), reverse=True)


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = str(tmp_path / "t.db")
    conn = connect(db)
    conn.execute("INSERT INTO nfl_games (game_id, season, week, home_team, away_team) VALUES ('g1', 2026, 14, 'PIT', 'HOU')")
    n.save(conn, "PIT", n.rank_items(n.parse_google_rss(RSS), NOW), NOW.isoformat()); conn.commit()
    monkeypatch.setattr(api, "connect", lambda: connect(db))
    monkeypatch.setattr(n, "NEWS_JSON", tmp_path / "news.json")
    return TestClient(api.app), conn, tmp_path


def test_news_endpoint_by_team_and_by_game(client):
    c, conn, tmp = client
    r = c.get("/news?team=pit").json()
    assert r["teams"][0]["team"] == "PIT" and r["teams"][0]["items"][0]["category"] == "injury"
    assert "Not betting advice" in r["disclaimer"]
    g = c.get("/news?game_id=g1").json()
    assert [t["team"] for t in g["teams"]] == ["HOU", "PIT"]          # away first
    assert g["teams"][0]["items"] == []                               # no HOU news yet
    assert c.get("/news?game_id=nope").status_code == 404
    assert c.get("/news").status_code == 400


def test_news_falls_back_to_exported_json(client):
    c, conn, tmp = client
    n.export_json(conn, tmp / "news.json")
    conn.execute("DELETE FROM team_news"); conn.commit()
    r = c.get("/news?team=PIT").json()["teams"][0]
    assert r["items"] and r["updated"] == NOW.isoformat()
    assert json.loads((tmp / "news.json").read_text())["teams"]["PIT"]["items"][0]["url"] == "https://ex.com/a"


def test_every_team_has_a_feed_name():
    assert len(n.TEAMS) == 32


def test_news_uses_newer_json_over_stale_database(client):
    c, conn, tmp = client
    (tmp / "news.json").write_text(json.dumps({"teams": {"PIT": {"updated": "2026-12-09T11:00:00+00:00", "items": [
        {"title": "Fresh", "url": "https://ex.com/f", "source": "x", "published": None, "category": "qb",
         "players": [], "score": 0.9}]}}}))
    r = c.get("/news?team=PIT").json()["teams"][0]
    assert r["items"][0]["title"] == "Fresh"


def test_site_survives_database_and_export(client):
    c, conn, tmp = client
    assert c.get("/news?team=PIT").json()["teams"][0]["items"][0]["site"] == "ex.com"
    n.export_json(conn, tmp / "news.json")
    assert json.loads((tmp / "news.json").read_text())["teams"]["PIT"]["items"][0]["site"] == "ex.com"


def test_old_news_table_gains_site_column(tmp_path):
    import sqlite3
    db = str(tmp_path / "old.db")
    sqlite3.connect(db).executescript("CREATE TABLE team_news (team TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL,"
        " source TEXT, published TEXT, category TEXT, players TEXT, score REAL, pulled_at TEXT NOT NULL, PRIMARY KEY (team, url));")
    cols = [r[1] for r in connect(db).execute("PRAGMA table_info(team_news)")]
    assert "site" in cols
