"""SQLite helpers shared by the data-pull scripts."""
import sqlite3

from nfl_market.paths import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS kalshi_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pulled_at TEXT NOT NULL,          -- UTC ISO timestamp of this pull
    ticker TEXT NOT NULL,
    event_ticker TEXT,
    title TEXT,
    status TEXT,
    close_time TEXT,
    yes_bid REAL,                     -- stored as a 0-1 probability-style price
    yes_ask REAL,
    last_price REAL,
    volume REAL,
    raw_json TEXT NOT NULL            -- full API response, so nothing is lost
);
CREATE INDEX IF NOT EXISTS idx_snap_ticker ON kalshi_snapshots(ticker, pulled_at);

CREATE TABLE IF NOT EXISTS kalshi_candles (
    ticker TEXT NOT NULL,
    end_period_ts INTEGER NOT NULL,   -- unix seconds, end of the candle
    yes_bid_close REAL,
    yes_ask_close REAL,
    price_close REAL,
    volume REAL,
    raw_json TEXT NOT NULL,
    PRIMARY KEY (ticker, end_period_ts)
);

CREATE TABLE IF NOT EXISTS predictions (
    game_id TEXT PRIMARY KEY,
    model_home_prob REAL NOT NULL,    -- logistic model, trained only on seasons before this game's
    elo_home_prob REAL,
    updated_at TEXT NOT NULL,
    reason TEXT                       -- plain-English summary of what drove the model
);

CREATE TABLE IF NOT EXISTS team_stats (
    season INTEGER, team TEXT, games INTEGER, wins INTEGER, losses INTEGER, ties INTEGER,
    ppg REAL, papg REAL, off_epa_play REAL, def_epa_play REAL,
    pass_ypg REAL, rush_ypg REAL, pass_allowed_ypg REAL, rush_allowed_ypg REAL,
    off_epa_rank INTEGER, def_epa_rank INTEGER,          -- 1 = best
    PRIMARY KEY (season, team)
);

CREATE TABLE IF NOT EXISTS def_vs_pos (
    season INTEGER, team TEXT, stat_key TEXT, per_game REAL, games INTEGER,
    rank INTEGER,                      -- 1 = allows the LEAST, 32 = allows the MOST
    PRIMARY KEY (season, team, stat_key)
);

CREATE TABLE IF NOT EXISTS player_form (
    season INTEGER, team TEXT, player TEXT, stat_key TEXT, per_game REAL, games INTEGER,
    PRIMARY KEY (season, team, player, stat_key)
);

CREATE TABLE IF NOT EXISTS player_cards (     -- one row per player per team per season (a traded player has one row per team)
    season INTEGER, player_id TEXT, player TEXT, team TEXT, position TEXT, headshot_url TEXT,
    games INTEGER, pass_yds REAL, pass_td INTEGER, interceptions INTEGER,
    rush_yds REAL, rush_td INTEGER, receptions INTEGER, targets INTEGER, rec_yds REAL, rec_td INTEGER,
    PRIMARY KEY (season, player_id, team)
);

CREATE TABLE IF NOT EXISTS report_card (key TEXT PRIMARY KEY, json TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS live_ticks (         -- one row per poll of a game in progress (see nfl_market/live)
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,                 -- unix seconds when WE saw it (the clock every lag number is measured on)
    game TEXT NOT NULL,               -- 'AWAY@HOME' plus date, e.g. '2026-12-06 HOU@PIT'
    qtr INTEGER, secs REAL,           -- quarter and game seconds remaining
    home_score INTEGER, away_score INTEGER,
    offense TEXT, down INTEGER, ydstogo INTEGER, yardline_100 REAL,
    spread REAL,                      -- home spread from the pregame line (home favored = positive)
    wp_model REAL,                    -- this project's home win probability for that state
    k_bid REAL, k_ask REAL, k_mid REAL,   -- Kalshi home-side price at the same moment
    raw_json TEXT                     -- the feed payload, kept on scoring changes so parsing can be audited
);
CREATE INDEX IF NOT EXISTS idx_live_game ON live_ticks(game, ts);

CREATE TABLE IF NOT EXISTS ledger (          -- append-only, hash-chained forecasts made BEFORE kickoff
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    logged_at TEXT NOT NULL, game_id TEXT NOT NULL, season INTEGER, week INTEGER,
    gameday TEXT, away_team TEXT, home_team TEXT, kickoff_utc TEXT NOT NULL,
    model_home_prob REAL NOT NULL, market_home_prob REAL,
    pick_side TEXT, pick_price REAL, pick_model_prob REAL, flagged INTEGER NOT NULL DEFAULT 0,
    prev_hash TEXT NOT NULL, hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS team_news (        -- daily news links per team (collect/news_pull.py); headlines and links only
    team TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL, source TEXT,
    site TEXT,                        -- publisher's web address, e.g. steelers.com (Google News links hide it)
    published TEXT,                   -- UTC ISO time the article was published (may be NULL)
    category TEXT,                    -- injury, qb, coaching, roster, weather, game, other
    players TEXT,                     -- comma-separated key players named in the headline
    score REAL,                       -- game relevance: category weight x freshness; higher first
    pulled_at TEXT NOT NULL,
    PRIMARY KEY (team, url)
);

CREATE TABLE IF NOT EXISTS refresh_log (      -- one row per automatic refresh job (nfl_market/refresh.py)
    job TEXT PRIMARY KEY,
    last_ok TEXT,                     -- UTC ISO time the job last finished without an error
    last_try TEXT,                    -- UTC ISO time the job last started
    last_error TEXT,                  -- short message if the last try failed, else NULL
    seconds REAL                      -- how long the last try took
);

CREATE TABLE IF NOT EXISTS nfl_games (
    game_id TEXT PRIMARY KEY,
    season INTEGER, week INTEGER, game_type TEXT, gameday TEXT,
    home_team TEXT, away_team TEXT,
    home_score INTEGER, away_score INTEGER,
    spread_line REAL, total_line REAL,
    home_moneyline REAL, away_moneyline REAL,
    gametime TEXT,                    -- kickoff, US Eastern, HH:MM
    home_qb_out INTEGER, away_qb_out INTEGER,   -- presumed starting QB is Out/Doubtful on that week's report
    home_out_n INTEGER, away_out_n INTEGER,     -- players listed Out/Doubtful that week
    inj_known INTEGER                           -- 1 if an injury report exists for that week
);
"""

def connect(path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=30)    # the site's background refresher may be writing; wait instead of failing
    conn.executescript(SCHEMA)
    # migration: older databases were created before the gametime column existed
    cols = [r[1] for r in conn.execute("PRAGMA table_info(nfl_games)")]
    for c, t in [("gametime", "TEXT"), ("home_qb_out", "INTEGER"), ("away_qb_out", "INTEGER"),
                 ("home_out_n", "INTEGER"), ("away_out_n", "INTEGER"), ("inj_known", "INTEGER")]:
        if c not in cols:
            conn.execute(f"ALTER TABLE nfl_games ADD COLUMN {c} {t}")
    pcols = [r[1] for r in conn.execute("PRAGMA table_info(predictions)")]
    if "reason" not in pcols:
        conn.execute("ALTER TABLE predictions ADD COLUMN reason TEXT")
    ncols = [r[1] for r in conn.execute("PRAGMA table_info(team_news)")]
    if "site" not in ncols:
        conn.execute("ALTER TABLE team_news ADD COLUMN site TEXT")
    return conn
