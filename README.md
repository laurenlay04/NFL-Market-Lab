# NFL Market Lab

**Question:** Is the NFL moneyline market efficient, or can a model, or a popular betting idea, find information the price is missing?

**Short answer so far: no, and the evidence is written down.** This is a research tool, not a betting system.
Paper trading only. Not betting advice.

## Findings

| Test | Result |
|---|---|
| Elo + form + injury model vs. the Vegas line, 1,879 games, walk-forward | Model Brier 0.2204 to 0.2206 vs. market 0.2103. **The market is better.** |
| Do any feature sets add information on top of the Vegas line? (`edge_test.py`) | No feature set improved on Vegas. |
| "Home teams on a 4+ win streak are underpriced" | Market said 59.7%, actual 64.8% (+/- 6.9). Gain in log loss -0.0027 [-0.0061, +0.0009]: **no evidence.** |
| Chance alone: how often does a random matchup show an "8+ of last 10" pattern? | 58 of 992 random matchups did, so a hot-looking pattern is common by luck alone. |
| 14 pre-declared ideas (wind, cold, dome teams, primetime, west-coast early games, rest, byes, division games, head-to-head, revenge, last-game margin, QB change, win streaks), 2,628 games 2016-2025 (`hypothesis_lab.py`) | **None survive multiple-testing correction.** Full table in `experiments/LOG.md`. |
| 3 more ideas added after seeing that (a QB's or a team's track record against the spread, QB experience) | **Also nothing.** Tested jointly with the first 14 (17 tests); smallest corrected q-value is 0.81. |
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
6. **Locked holdout:** the 2026 season is never used unless you run `--unlock-holdout` once, and the run is logged.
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

## Reproduce

    pip install -r requirements.txt
    python -m nfl_market.research.hypothesis_lab            # about 25 seconds, appends to experiments/LOG.md
    python -m pytest                    # 43 tests
    python -m nfl_market.research.score_journal --template  # then fill actuals_template.csv and run --actuals

## Limitations

- Moneyline games only; no player props or play-by-play data, so ideas like "performs well under pressure" are untested here
  (that needs a split-half persistence test on play-by-play).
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
      collect/      nfl_pull, kalshi_pull, kalshi_backfill, stats_pull   (get data)
      research/     hypothesis_lab, calibration, kalshi_vs_vegas, edge_test, score_journal   (the experiments)
      db.py model.py slip.py build_dataset.py predict.py                  (core logic)
      api.py static/ guide.json                                           (the website)
      paths.py                                                            (every file location in one place)
    tests/          43 tests (run in CI)
    experiments/    hypothesis-lab results and LOG.md
    data/           prediction journal and scoring outputs
    docs/           GUIDE.md (generated)
    .github/        CI (tests) and the scheduled ledger refresh
    nfl_market.db   your data (git-ignored, stays in the project folder)

Run anything with `python -m nfl_market.<module>`, or use the shortcuts in the `Makefile` (`make help`).

## Dashboard (website)
    python -m nfl_market.collect.nfl_pull 2018 2026
    python -m nfl_market.collect.kalshi_pull --series KXNFLGAME
    python -m nfl_market.collect.kalshi_backfill
    python -m nfl_market.build_dataset
    python -m nfl_market.predict
    uvicorn nfl_market.api:app --reload
Open http://127.0.0.1:8000 (add `?demo` to preview with fake data).
API docs at /docs. Paper trading only; not betting advice.

## Method notes
- Model: logistic regression on Elo difference, last-4-game margin difference, and injury-report features
  (presumed starting QB listed Out/Doubtful; count of players Out/Doubtful). Trained on earlier seasons only.
- Market price: last hourly Kalshi candle ending at or before kickoff (prices after kickoff are never used).
- Paper trades: filled at the ASK, minus Kalshi's taker fee (0.07 x P x (1 - P) per contract), on games where the
  model and the market midpoint differ by 5+ points. Results are compared with the typical random swing.
- Backtest finding: the model scores about level with the market on small samples and shows no reliable edge.

## Stats tabs
    python -m nfl_market.collect.stats_pull        # team stats, defense-vs-position, player form, walk-forward report card
Run it weekly after `nfl_pull.py`. Tabs: Matchups (soft defenses vs productive players, plus defense-vs-position
rankings), Teams (sortable EPA/points/yards), Report card (model vs Vegas by season, calibration).
Descriptive only: no betting lines are used, and no edge is claimed.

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
