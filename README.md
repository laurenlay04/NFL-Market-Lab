# NFL Market Lab

![tests](https://img.shields.io/badge/tests-passing-brightgreen) ![python](https://img.shields.io/badge/python-3.12-blue) ![status](https://img.shields.io/badge/trading-paper%20only-orange)

**Question:** Is the NFL moneyline market efficient, or can a model, or a popular betting idea, find information the price is missing?

**Short answer so far: no, and the evidence is written down.** Six model variants, seventeen pre-declared ideas and eight betting rules
were tested against ten seasons of closing prices with the walk-forward and multiple-testing discipline a quant research desk uses.
None beat the market. The tooling that produced that answer is the project: honest backtests, a hash-chained live forecast record,
a same-game correlation simulator, and a live in-game price logger. Paper trading only. Not betting advice.

![Overview](docs/img/overview.png)

| Tab | What it is | |
|---|---|---|
| Biggest gaps, Paper slip | Where the model and Kalshi disagree; what a ticket would cost and pay after fees | |
| Report card, Live ledger | Out-of-sample scoring and a forecast record nobody can quietly edit | [Report card](docs/img/report-card.png) |
| Backtest | Simple rules replayed on ten seasons of closing prices, vig included, with luck checks | [screenshot](docs/img/backtest.png) |
| Parlay lab | Same-game combinations priced from a simulation of the game | [screenshot](docs/img/parlay-lab.png) |
| In-game model | Win probability updating every play, logged beside Kalshi to measure repricing speed | [screenshot](docs/img/in-game-model.png) |

Try the site with made-up data: open `nfl_market/static/index.html?demo=1` after `make serve`, or see **Hosted demo** below.

## Architecture

```mermaid
flowchart LR
  subgraph Data
    N[nflreadpy: games, lines, play-by-play] --> DB[(SQLite)]
    K[Kalshi public API] --> DB
    E[ESPN scoreboard, live] --> L
  end
  DB --> M[model v2: QB track record, EPA, ratings] --> P[predictions]
  DB --> R[research lab: 17 pre-declared tests, BH, placebo, power]
  P --> S[model shootout: Elo, ridge, GBM vs market]
  S --> B[backtest: rules at closing prices, fees, luck check]
  DB --> PE[parlay engine: resampled joint outcomes + copula props]
  N --> W[in-game win-probability model]
  W --> L[live logger]
  K --> L --> LAG[repricing-lag analysis]
  P --> LED[hash-chained ledger]
  LED --> GH[GitHub Actions timestamp]
  P & R & B & PE & LAG & LED --> API[FastAPI] --> UI[single-page site]
```

## Findings

| Test | Result |
|---|---|
| Elo + form + injury model vs. the Vegas line, 1,879 games, walk-forward | Model Brier 0.2204 to 0.2206 vs. market 0.2103. **The market is better.** |
| Do any feature sets add information on top of the Vegas line? (`edge_test.py`) | No feature set improved on Vegas. |
| "Home teams on a 4+ win streak are underpriced" | Market said 59.7%, actual 64.8% (+/- 6.9). Gain in log loss -0.0027 [-0.0061, +0.0009]: **no evidence.** |
| Chance alone: how often does a random matchup show an "8+ of last 10" pattern? | 58 of 992 random matchups did, so a hot-looking pattern is common by luck alone. |
| 14 pre-declared ideas (wind, cold, dome teams, primetime, west-coast early games, rest, byes, division games, head-to-head, revenge, last-game margin, QB change, win streaks), 2,628 games 2016-2025 (`hypothesis_lab.py`) | **None survive multiple-testing correction.** Full table in `experiments/LOG.md`. |
| 3 more ideas added after seeing that (a QB's or a team's track record against the spread, QB experience) | **Also nothing.** Tested jointly with the first 14 (17 tests); smallest corrected q-value is 0.81. |
| Parlay simulator vs. multiplying the odds, walk-forward 2012-2025 (`research/parlay_validation.py`) | Joint Brier 0.1248 (simulated) vs 0.1353 (multiplied). Combos the simulator calls strongly linked (x1.7 or more) hit 25.6%; it predicted 25.2%, multiplying predicted 12.3%. **Same-game legs are far from independent, and the simulator captures it.** |
| Model shootout, 1,865 games 2016-2025, walk-forward (`research/model_shootout.py`) | Market Brier 0.2105. Best market-free models 0.223 (Elo+form), 0.224 (ridge ratings), 0.226 (gradient boosting). Giving the trees the market line as an input made it **worse** (0.2137, p=0.01): more flexibility fit noise. A learned blend of market and model: 0.2108, indistinguishable from the market. |
| Model v2 (QB track record, team EPA, ridge ratings, rested-starter and home-field terms), 2,819 games 2016-2026, walk-forward (`research/model_v2.py`) | Clearly better than the old model (log-loss gain +0.0093, 95% +0.0040 to +0.0145) but still behind the closing line (-0.0145). Where it disagrees most with the market, the market is right. This is the model the app now uses. |
| Early-week test: v2 vs Kalshi 96 hours before kickoff, 135 games of 2026 (`research/clv_test.py`, the one-time 2026 unlock) | Prices drift slightly toward the model by kickoff (slope +0.06, 95% -0.02 to +0.15) but closing line value averages about 0 points and returns after fees are noise. **No reliable edge, even early in the week.** |
| Eight betting rules at closing moneylines with vig, 2016-2025 (`research/backtest.py`) | Every rule loses to the book's cut (average overround 3.2%). At a fair price, favorites at 60-80% sit at -0.1%: the idea is fine, the price takes the edge. Longshots under 30% lose -11% even at a fair price. For 7 of the 8 rules, random bets of the same size did at least as well in more than half of simulations. |
| In-game win probability, tested on 122,556 plays from games it never saw (`live/wp_model.py`) | Brier 0.1538 vs 0.1473 for nflfastR's spread-aware model (`vegas_home_wp`), the fair benchmark, so it trails nflfastR in every quarter (by 0.0065 overall, 95% CI 0.0032 to 0.0101). It beats nflfastR's spread-free `home_wp` (0.1621) and the pregame line alone (0.2102). Calibrated within 3 points across deciles. |
| Favorite-longshot bias in Vegas prices, 5,051 games 2006-2025 (`research/calibration.py`) | Prices are honest: calibration slope 1.04 (95% 0.97 to 1.12). The extreme buckets lean the classic way but the intervals include the price. |

**What the lab can and cannot rule out (measured, not assumed).** Random noise features were flagged 6 times in 100 (about 5 expected), so
the machinery does not invent findings. I also planted a real edge in 20% of games and counted how often the in-sample test found it:
2 points of win probability, 12% of runs; 5 points, 60%; 10 points, 100%. So this rules out large edges in these features. It does **not**
rule out small ones, and the stricter out-of-sample test is even less sensitive (it found only 28% of the 10-point edges). A null result here
means "no big, easy edge," which matches how liquid this market is.

**Fees matter.** At a 57-cent contract a $10 order pays $7.01 profit on a win, and the break-even chance is 58.76%, about 1.8 points above
the price. A bettor has to beat the market by more than the fee before anything counts as an edge.

## Method (what keeps this honest)

1. **Hypotheses are declared before results** (the `HYPOTHESES` list in `hypothesis_lab.py` is the pre-registration).
2. **Walk-forward only.** Each season is predicted from earlier seasons; a feature may only use information known before kickoff.
   `tests/test_hypothesis_lab.py` changes a game's own score and checks that none of its features move (and I confirmed the test fails if a leak is introduced).
3. **Baseline is the market itself** (vig removed), compared with paired-bootstrap 95% intervals.
4. **Multiple testing:** Benjamini-Hochberg false-discovery correction across all ideas.
5. **Placebo and power checks** run every time, so a null result comes with how much it can see.
6. **Locked holdout:** the 2027 season is never used unless you run `--unlock-holdout` once, and the run is logged. (2026 was the holdout until it was unlocked once on 2026-12-07 for the early-line test; see `experiments/LOG.md`.)
7. **A live ledger** (`nfl_market/ledger.py`): the model's forecast and the Kalshi price are logged before kickoff in an append-only,
   hash-chained table (each entry's SHA-256 includes the previous one, so any edit breaks the chain). A scheduled GitHub job commits
   `data/ledger.csv`, so git history is an outside timestamp. Forecasts logged after kickoff are refused and never count.
8. **A graded prediction journal** (`data/predictions_journal.csv`, `score_journal.py`): timestamped forecasts scored with Brier and 80%-range coverage,
   including misses, with in-game entries labeled separately.

## Live ledger

    python -m nfl_market.ledger log      # record every upcoming game (refuses games already kicked off)
    python -m nfl_market.ledger verify   # check the hash chain
    python -m nfl_market.ledger export   # write data/ledger.csv

`.github/workflows/refresh.yml` runs this hourly on game days and commits the CSV. The hashes only prove no past entry was edited if a
copy lives somewhere you do not control (GitHub). Open the **Live ledger** tab to see Brier vs. the market, the running gap and the chain status.

## Kalshi tests (need your own data)

    python -m nfl_market.research.calibration kalshi       # favorite-longshot test on Kalshi prices, with return after fees
    python -m nfl_market.research.kalshi_vs_vegas          # who is sharper, and does their disagreement pay?

Both read `market_vs_outcome` (built by `python -m nfl_market.build_dataset`) and append to `experiments/LOG.md`. Kalshi history is
short, so read the intervals, not the point estimates.

## Parlay lab (same-game combinations, paper only)

Most parlay math multiplies each leg's odds, which is wrong when legs share a game: a favorite covering a spread and winning outright
are the same event. The engine simulates the game instead. It resamples historical (margin minus spread, total minus total line) pairs
so the dependence between margin and total is real, then settles every leg in the same simulated game (moneyline, spread, total, team
totals, player props). Push handling, redundancy filtering (a -6.5 already implies the moneyline) and a legs cap are built in.

    python -m nfl_market.parlay_engine AWAY HOME            # best combinations for one game
    python -m nfl_market.research.parlay_validation          # out-of-sample check against multiplying
    python -m nfl_market.research.prop_corr                  # measured prop-to-game correlations

Player props need a marginal chance from you (a line, a projection); the engine supplies how the stat moves with game margin and total,
measured within-player on 2018 to 2025 games (for example QB passing TDs vs. game total: Spearman +0.50, QB passing yards: +0.37).
The site's **Parlay lab** tab and `/parlay/build` expose all of it.

**Read the payout column carefully.** "Pays if independent" assumes a book multiplies the leg odds. Books price same-game correlation,
so that number is an upper bound; the useful comparison is simulated chance vs. the fair payout. The simulator measures *chance*; it
does not claim any combination beats a book's price.

## Live in-game logging (new)

    make wp                                   # once: train the in-game win-probability model (about 30 seconds)
    python -m nfl_market.live.feed --probe    # check the feed parses a live game the way the TV shows it
    make live                                 # during games: every 5 seconds, log feed + model + Kalshi price
    python -m nfl_market.live.lag             # after: how fast did Kalshi reprice each scoring play?

The question is measured, not assumed: for each scoring play, how much of Kalshi's move had already happened when our feed showed the
score, and how much was left 5, 10, 20 and 40 seconds later? A free feed trails the broadcast, so negative lags (the market moved first)
are an expected result and say the feed is the slow part. The lag math is unit-tested against synthetic games with a known delay.
The ESPN endpoint is unofficial; the parser returns None on anything unexpected, and the logger keeps raw payloads on score changes so parsing can be audited.

## Hosted demo

`.github/workflows/pages.yml` publishes the site with demo data to GitHub Pages: repository Settings, Pages, Source: GitHub Actions.
The hosted page never touches your database or any live feed.

## Reproduce

    pip install -r requirements.txt
    python -m nfl_market.research.hypothesis_lab            # about 25 seconds, appends to experiments/LOG.md
    python -m nfl_market.research.model_shootout            # about 10 seconds; then python -m nfl_market.research.backtest
    python -m pytest                    # 69 tests
    python -m nfl_market.research.score_journal --template  # then fill actuals_template.csv and run --actuals

## Limitations

- The win model uses moneyline games only; prop legs take your probability as input and only the correlation is measured. Play-by-play is used for the in-game model only; ideas like "performs well under pressure" are untested (that needs a split-half persistence test).
- Historical Vegas lines are from nflreadpy; Kalshi history is shorter, so the Kalshi comparison has a smaller sample than the Vegas one.
- One regular-season sample per year; a small real edge would need many more seasons to detect.
- Paper trading only. Nothing here places an order.

## Setup
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

## Week 1: collect data
    python -m nfl_market.collect.nfl_pull 2018 2025          # historical games + Vegas lines
    python -m nfl_market.collect.kalshi_pull --find nfl      # discover Kalshi NFL series tickers
    python -m nfl_market.collect.kalshi_pull --series KXNFLGAME   # snapshot current prices
    python -m nfl_market.collect.kalshi_backfill                  # hourly price history for finished games

Run the Kalshi pull on a schedule (cron or GitHub Actions) to build price history.

## Layout
    nfl_market/
      collect/      nfl_pull, kalshi_pull, kalshi_backfill, stats_pull, news_pull   (get data)
      research/     hypothesis_lab, calibration, kalshi_vs_vegas, edge_test, score_journal, parlay_validation, prop_corr, model_shootout, backtest   (the experiments)
      live/         wp_model, feed, kalshi_live, logger, lag   (in-game model and live logging)
      db.py model.py slip.py parlay_engine.py build_dataset.py predict.py                  (core logic)
      api.py static/ guide.json                                           (the website)
      paths.py                                                            (every file location in one place)
    tests/          69 tests (run in CI)
    experiments/    hypothesis-lab results and LOG.md
    data/           prediction journal and scoring outputs
    docs/           GUIDE.md (generated)
    .github/        CI (tests) and the scheduled ledger refresh
    nfl_market.db   your data (git-ignored, stays in the project folder)

Run anything with `python -m nfl_market.<module>`, or use the shortcuts in the `Makefile` (`make help`).

## Dashboard (website)
**Mac: double-click `start.command`** in the project folder (or run `make start`). The first time it sets up Python
packages in `.venv`; then it starts the site and opens http://127.0.0.1:8000. Keep the window open; close it to stop.

You never need to run the pull commands by hand. While the site runs, `nfl_market/refresh.py` re-pulls whatever is out
of date in the background, starting the moment you open or refresh the page:

| Data | Kept fresh |
|---|---|
| Kalshi prices (open games) | every 5 minutes |
| Schedule, scores, Vegas lines, injury reports | every 10 minutes while games are on, otherwise hourly |
| Model predictions | whenever games or injuries change, and every 6 hours |
| Settled markets, price history, paper trades | hourly |
| Team stats, matchups, player cards, report card | every 6 hours |
| Team news | every 3 hours |

The page never waits: it shows what is saved, says "Updating ..." at the bottom of the menu, and re-draws by itself when
new data lands (on the Paper slip and Parlay lab tabs it shows a "New data: show it" link instead, so your typing isn't
wiped). If a source is down, the old data stays and that source is retried after 10 minutes; hover the status line to
see why. "Update now" re-pulls everything at once. An empty database is filled from 2018 on the first start (a few
minutes). Set `NFL_AUTO_REFRESH=0` to turn this off. `make refresh` runs one full pass by hand.

The individual pull commands still work (see `make help`). Add `?demo` to the address to preview with fake data.
API docs at /docs. Paper trading only; not betting advice.

## Method notes
- Model (v2, `predict.py`): logistic regression on Elo, last-4-game margin, ridge team ratings, team EPA per play, the
  starting QB's shrunk EPA track record, a "different QB than last game" term, a last-week rested-starter flag and
  recent home-field size. Trained on earlier seasons only. Upcoming games use nflverse's projected starter, or a backup
  if the injury report lists the usual starter out. If v2 can't run (e.g. a download fails), the older Elo + form +
  injury model is used and the reason line says so.
- Market price: last hourly Kalshi candle ending at or before kickoff (prices after kickoff are never used).
- Paper trades: filled at the ASK, minus Kalshi's taker fee (0.07 x P x (1 - P) per contract), on games where the
  model and the market midpoint differ by 5+ points. Results are compared with the typical random swing.
- Backtest finding: the model scores about level with the market on small samples and shows no reliable edge.

## Stats tabs
    python -m nfl_market.collect.stats_pull        # team stats, defense-vs-position, player form, walk-forward report card
Run it weekly after `nfl_pull.py`. Tabs: Matchups (soft defenses vs productive players, plus defense-vs-position
rankings), Teams (sortable EPA/points/yards), Report card (model vs Vegas by season, calibration).
Descriptive only: no betting lines are used, and no edge is claimed.

## Team news (daily)
    python -m nfl_market.collect.news_pull         # teams playing in the next 8 days (or --all, or --teams PIT,HOU)
Pulls free public headlines (Google News RSS and ESPN's team news feed) and keeps the ones most likely to matter for
a game: injuries and practice status, QB changes, coaching changes, trades/signings/releases, weather. Each link is
scored by category x freshness (halves every 36 hours), with a bump if a team's top player is named. Tickets, TV and
fantasy filler are dropped. Links and headlines only, never article text. Results go into the `team_news` table. A GitHub Action (`refresh-news`) refreshes `data/news.json` for all 32 teams every morning (`--export`), so a
fresh `git pull` has today's links even before you run the pull yourself. `make data` also runs it.

API: `GET /news?team=PIT` (one team) or `GET /news?game_id=<id>` (both teams, away first); optional `limit` (1-30, default 8).
Each item: `title, url, source, site, published (UTC ISO), category, players, score`. Google News links are
redirects (news.google.com/...) that open the real article; `site` names the publisher's web address (e.g. `steelers.com`)
so the page can show where a link goes. A headline only counts as `qb` news if it is about who plays (start, bench,
injury, ruled out, practice, and so on), so stories that merely mention a QB land in `other`. Context only, not a signal: the model
does not use news, and nothing here has been tested for an edge.

## Using the site
Open the **Guide** tab for a 60-second tour, a glossary, and the update routine. Every page has a
"How to read this page" box. The same text is in GUIDE.md (generated from guide.json by `python -m nfl_market.make_guide`).

## Paper slip (what a bet would cost and pay)

The **Paper slip** tab turns a Kalshi price into plain numbers without placing anything:

- **One bet**: pick a live game-winner market (or type a price in cents) and a stake. It shows contracts, fee,
  payout if it wins, loss if it loses, the break-even chance and the expected result at *your* chance.
- **Parlay**: stack up to 6 legs that must all win. The chance multiplies, the payout multiplies, and a table shows
  what each extra leg does. With two legs a relatedness slider shows how correlation changes the joint chance.
- **Odds converter**: turns sportsbook odds like +550 into a price you can use as a leg.

The math lives in `slip.py` (run `python -m nfl_market.slip` for examples). Kalshi fee = `ceil(0.07 * contracts * P * (1-P))`
rounded up to the next cent per order. The page's JavaScript uses the same formulas. Only game-winner markets are pulled
by this app; type prices for anything else (first touchdown, player props).

## Look and feel

The site is dark by default (sun/moon button in the corner switches to light). The **Games** and **Biggest gaps** tabs are cards:
each team shows the model's chance, Kalshi's price and a one-line fact strip (record, points scored/allowed, QB flag).
**Tap a Kalshi price** to add it to **Your picks**, a sheet at the bottom that shows what a stake would pay if every pick wins and how
often that happens. Picks are saved in your browser. The arrow opens the full Paper slip. Headlines use a condensed font
(Avenir Next Condensed on a Mac) with a system fallback elsewhere.
