"""Daily team news: links to recent articles that could sway a game (injuries, QB status, coaching, trades).

Free public sources, no API keys:
  - Google News RSS search, one query per team (last 3 days)
  - ESPN's public team news feed
Each headline is sorted into a category by keywords and scored (category weight x freshness),
so the most game-relevant items come first. We store links and headlines only, never article text.

Usage:
  python -m nfl_market.collect.news_pull              # teams playing in the next 8 days (all 32 if none)
  python -m nfl_market.collect.news_pull --all        # all 32 teams
  python -m nfl_market.collect.news_pull --teams PIT,HOU
  python -m nfl_market.collect.news_pull --all --export   # also write data/news.json (the daily GitHub Action)
Results go into the team_news table. The /news endpoint falls back to data/news.json for teams with no stored news.
"""
import argparse, json, re, time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urlparse

import requests

from nfl_market.db import connect
from nfl_market.paths import DATA

NEWS_JSON = DATA / "news.json"
KEEP_DAYS = 7                       # older items are deleted on each run
HEADERS = {"User-Agent": "nfl-market-lab/1.0 (research tool)"}

# nflverse abbreviation -> (full team name, ESPN abbreviation)
TEAMS = {
    "ARI": ("Arizona Cardinals", "ari"), "ATL": ("Atlanta Falcons", "atl"), "BAL": ("Baltimore Ravens", "bal"),
    "BUF": ("Buffalo Bills", "buf"), "CAR": ("Carolina Panthers", "car"), "CHI": ("Chicago Bears", "chi"),
    "CIN": ("Cincinnati Bengals", "cin"), "CLE": ("Cleveland Browns", "cle"), "DAL": ("Dallas Cowboys", "dal"),
    "DEN": ("Denver Broncos", "den"), "DET": ("Detroit Lions", "det"), "GB": ("Green Bay Packers", "gb"),
    "HOU": ("Houston Texans", "hou"), "IND": ("Indianapolis Colts", "ind"), "JAX": ("Jacksonville Jaguars", "jax"),
    "KC": ("Kansas City Chiefs", "kc"), "LA": ("Los Angeles Rams", "lar"), "LAC": ("Los Angeles Chargers", "lac"),
    "LV": ("Las Vegas Raiders", "lv"), "MIA": ("Miami Dolphins", "mia"), "MIN": ("Minnesota Vikings", "min"),
    "NE": ("New England Patriots", "ne"), "NO": ("New Orleans Saints", "no"), "NYG": ("New York Giants", "nyg"),
    "NYJ": ("New York Jets", "nyj"), "PHI": ("Philadelphia Eagles", "phi"), "PIT": ("Pittsburgh Steelers", "pit"),
    "SEA": ("Seattle Seahawks", "sea"), "SF": ("San Francisco 49ers", "sf"), "TB": ("Tampa Bay Buccaneers", "tb"),
    "TEN": ("Tennessee Titans", "ten"), "WAS": ("Washington Commanders", "wsh"),
}

# category -> (weight, keyword pattern). First match in this order wins, so injuries beat "other".
CATEGORIES = [
    ("injury", 1.0, r"injur|questionable|doubtful|ruled out|\bout for\b|\bIR\b|injured reserve|concussion|hamstring|"
                    r"ankle|knee|\bACL\b|groin|shoulder|limited practice|did not practice|\bDNP\b|inactive|"
                    r"game-time decision|return(s|ing)? to practice|designated to return|day-to-day|week-to-week|surgery"),
    ("qb", 0.95, r"quarterback|\bQBs?\b|signal-?caller"),       # only counts with a QB_ACTION word too (see classify)
    ("coaching", 0.85, r"head coach|coordinator|\bcoach\b|fired|hired|interim|play-?call"),
    ("roster", 0.75, r"trade[ds]?\b|acquire|signs?\b|signed|release[ds]?|waive[ds]?|claimed|activated|suspend|"
                     r"elevate[ds]?|practice squad|holdout|contract|cut\b"),
    ("weather", 0.6, r"weather|snow|wind|rain|cold|forecast"),
    ("game", 0.5, r"preview|prediction|keys to|matchup|game plan|depth chart|takeaways|film"),
]
# headlines that are almost never about who plays or how well: dropped
NOISE = re.compile(r"tickets?|jersey|merch|how to watch|tv channel|live stream|streaming|mock draft|"
                   r"fantasy football rankings|\bpodcast\b|cheerleader|uniform|giveaway|promo code|bonus code",
                   re.I)


# a QB headline only counts as QB news if it is about who plays or how: "QB Dak Prescott encourages cancer
# screenings" or a former QB's TV job is not
QB_ACTION = (r"\bstart|bench|injur|\bout\b|ruled|return|status|questionable|doubtful|practice|\bnamed\b|replac|"
             r"backup|sidelined|available|inactive|under center|take over|takes over|debut|demot|promot|\bIR\b|"
             r"concussion|healthy|cleared|update|depth chart|struggl|turnover|interception")


def _matches(name, pat, text):
    return re.search(pat, text, re.I) and (name != "qb" or re.search(QB_ACTION, text, re.I))


def classify(title: str, summary: str = ""):
    """(category, weight) for a headline; summary text only counts at half weight."""
    for name, w, pat in CATEGORIES:
        if _matches(name, pat, title):
            return name, w
    for name, w, pat in CATEGORIES:
        if summary and _matches(name, pat, summary):
            return name, w * 0.5
    return "other", 0.25


def site_of(url: str) -> str:
    """'https://www.steelers.com/news' -> 'steelers.com' (shown next to Google News links, which hide the real address)."""
    host = urlparse(url or "").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def score(weight: float, published: datetime | None, now: datetime, key_player_hit: bool = False) -> float:
    """Category weight x freshness (halves every 36 hours), +0.2 if a team's key player is named."""
    age_h = 72.0 if published is None else max(0.0, (now - published).total_seconds() / 3600)
    return round(weight * 0.5 ** (age_h / 36) + (0.2 if key_player_hit else 0.0), 4)


def norm_title(t: str) -> str:
    t = re.sub(r"\s+-\s+[^-]{2,60}$", "", t)       # Google News appends " - Source Name"
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


def _get(url, timeout=20):
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 429:
                time.sleep(2 ** attempt); continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError("Too many retries")


def parse_google_rss(xml_text: str):
    """Google News RSS -> list of {title, url, source, published}."""
    out = []
    root = ET.fromstring(xml_text)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        src = it.find("source")
        source = (src.text or "").strip() if src is not None else ""
        site = site_of(src.get("url")) if src is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)]
        pub = it.findtext("pubDate")
        try:
            published = parsedate_to_datetime(pub).astimezone(timezone.utc) if pub else None
        except (TypeError, ValueError):
            published = None
        if title and link:
            out.append({"title": title, "url": link, "source": source or "Google News",
                        "site": site, "published": published, "summary": ""})
    return out


def parse_espn(data: dict):
    """ESPN news JSON -> list of {title, url, source, published, summary}."""
    out = []
    for a in data.get("articles", []):
        url = ((a.get("links") or {}).get("web") or {}).get("href")
        title = (a.get("headline") or "").strip()
        try:
            published = datetime.fromisoformat(a["published"].replace("Z", "+00:00")) if a.get("published") else None
        except ValueError:
            published = None
        if title and url:
            out.append({"title": title, "url": url, "source": "ESPN", "site": site_of(url), "published": published,
                        "summary": a.get("description") or ""})
    return out


def fetch_team(team: str):
    """Raw items from every source for one team. A source that fails is skipped, not fatal."""
    name, espn = TEAMS[team]
    items, errors = [], []
    q = quote_plus(f'"{name}" when:3d')
    try:
        items += parse_google_rss(_get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en").text)
    except Exception as e:                                         # noqa: BLE001 (network or parse error)
        errors.append(f"google: {e}")
    try:
        items += parse_espn(_get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/news?team={espn}&limit=25").json())
    except Exception as e:                                         # noqa: BLE001
        errors.append(f"espn: {e}")
    return items, errors


def key_players(conn, team: str, n: int = 6):
    """Last names of the team's top players by yards per game (from player_cards), to spot them in headlines."""
    try:
        rows = conn.execute("""SELECT player FROM player_cards WHERE team=? AND games>0
                               AND season=(SELECT MAX(season) FROM player_cards)
                               ORDER BY (pass_yds+rush_yds+rec_yds)*1.0/games DESC LIMIT ?""", (team, n)).fetchall()
    except Exception:                                              # noqa: BLE001 (table missing in old dbs)
        return []
    return [r[0].split()[-1] for r in rows if r[0] and len(r[0].split()[-1]) > 2]


def rank_items(raw, now, players=(), limit=15):
    """Drop noise and stale items, de-duplicate, classify and score. Returns the top `limit`."""
    seen, out = set(), []
    cutoff = now - timedelta(days=KEEP_DAYS)
    for it in raw:
        if NOISE.search(it["title"]):
            continue
        if it["published"] is not None and it["published"] < cutoff:
            continue
        k = norm_title(it["title"])
        if not k or k in seen:
            continue
        seen.add(k)
        cat, w = classify(it["title"], it.get("summary", ""))
        named = [p for p in players if re.search(rf"\b{re.escape(p)}\b", it["title"], re.I)]
        out.append({"title": it["title"], "url": it["url"], "source": it["source"], "site": it.get("site", ""),
                    "published": it["published"].isoformat(timespec="seconds") if it["published"] else None,
                    "category": cat, "players": named, "score": score(w, it["published"], now, bool(named))})
    out.sort(key=lambda d: -d["score"])
    return out[:limit]


def upcoming_teams(conn, days=8):
    today = datetime.now(timezone.utc).date()
    rows = conn.execute("""SELECT home_team, away_team FROM nfl_games
                           WHERE home_score IS NULL AND gameday BETWEEN ? AND ?""",
                        (today.isoformat(), (today + timedelta(days=days)).isoformat())).fetchall()
    return sorted({t for r in rows for t in r if t in TEAMS})


def save(conn, team, items, pulled_at):
    conn.execute("DELETE FROM team_news WHERE team=?", (team,))
    conn.executemany("""INSERT OR REPLACE INTO team_news
        (team, url, title, source, site, published, category, players, score, pulled_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        [(team, d["url"], d["title"], d["source"], d.get("site", ""), d["published"], d["category"],
          ",".join(d["players"]), d["score"], pulled_at) for d in items])


def export_json(conn, path=NEWS_JSON):
    """Write every stored team's news to data/news.json (used when the database has no news, e.g. a fresh clone)."""
    teams = {}
    for team, url, title, source, site, pub, cat, players, sc, pulled in conn.execute(
            "SELECT team, url, title, source, site, published, category, players, score, pulled_at FROM team_news "
            "ORDER BY team, score DESC"):
        teams.setdefault(team, {"updated": pulled, "items": []})["items"].append(
            {"title": title, "url": url, "source": source, "site": site or "", "published": pub, "category": cat,
             "players": [p for p in (players or "").split(",") if p], "score": sc})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"teams": teams}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--teams", help="comma-separated team abbreviations, e.g. PIT,HOU")
    ap.add_argument("--all", action="store_true", help="all 32 teams")
    ap.add_argument("--limit", type=int, default=15, help="links kept per team")
    ap.add_argument("--export", action="store_true",
                    help="also write data/news.json (the daily GitHub Action does this; local runs skip it so git stays clean)")
    a = ap.parse_args(argv)
    conn = connect()
    if a.teams:
        teams = [t.strip().upper() for t in a.teams.split(",") if t.strip().upper() in TEAMS]
    elif a.all:
        teams = sorted(TEAMS)
    else:
        teams = upcoming_teams(conn) or sorted(TEAMS)
    now = datetime.now(timezone.utc)
    pulled_at = now.isoformat(timespec="seconds")
    ok = 0
    for team in teams:
        raw, errors = fetch_team(team)
        for e in errors:
            print(f"  {team} source skipped: {e}")
        items = rank_items(raw, now, key_players(conn, team), a.limit)
        if items:                       # keep yesterday's links rather than wiping them on a failed pull
            save(conn, team, items, pulled_at); ok += 1
        print(f"{team}: {len(items)} links")
        time.sleep(0.5)                 # be polite to the free feeds
    conn.execute("DELETE FROM team_news WHERE pulled_at < ?", ((now - timedelta(days=KEEP_DAYS)).isoformat(),))
    conn.commit()
    print(f"Saved news for {ok}/{len(teams)} teams -> team_news table")
    if a.export and ok:                 # never overwrite good links with an empty file when every source failed
        export_json(conn)
        print(f"Wrote {NEWS_JSON}")


if __name__ == "__main__":
    main()
