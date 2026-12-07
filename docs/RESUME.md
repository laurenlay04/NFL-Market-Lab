# Resume and interview notes (NFL Market Lab)

## Resume bullets (pick 3-4)

- Built a quantitative research platform in Python (FastAPI, SQLite, scikit-learn, pandas) testing whether NFL betting markets are efficient;
  evaluated 6 model variants and 17 hypotheses walk-forward on 10 seasons with Benjamini-Hochberg correction, a locked holdout, placebo
  and power checks. Result: none beat the market, with the detectable-effect size quantified.
- Designed a strategy backtester (bootstrap CIs, Sharpe-style ratio, drawdown, random-bet luck test, fractional-Kelly sizing) that charges
  the book's cut on every bet and separates the idea from the price.
- Wrote a same-game parlay simulator that models dependence between legs by resampling historical margin and total residuals plus a
  Gaussian copula for player props; validated out of sample (simulated 25.2% vs actual 25.6% vs 12.3% from multiplying odds).
- Trained a gradient-boosted in-game win-probability model on 400k+ plays (Brier 0.154 on unseen seasons vs 0.210 for the pregame line; within 0.007 of nflfastR's spread-aware model) and built a
  live logger that measures how quickly a prediction market reprices after a score.
- Created a hash-chained, append-only forecast ledger with a scheduled GitHub Actions mirror so predictions are timestamped before kickoff;
  69 unit tests and CI.

## One-sentence pitch

"I built the research infrastructure to test whether a prediction market is efficient, and the honest answer, with the evidence, is that it mostly is."

## Questions you will be asked, and short answers

**Why does a null result matter?** Because most published "edges" disappear out of sample. I measured what my tests could and could not detect: they find a 10-point edge every time and a 2-point edge 12% of the time, so "no evidence" rules out large effects only.

**How did you avoid overfitting?** Walk-forward seasons, ideas declared before testing, the second batch labeled as post-hoc and corrected jointly, a locked 2026 holdout, and a placebo test showing random features are flagged at about the 5% rate.

**Why did adding the market to the tree model make it worse?** The market line already contains most of the signal, and flexible trees spend capacity fitting noise on top of it. The simple blend was indistinguishable from the market.

**What is the difference between your simulator and multiplying odds?** Legs from one game share an outcome, so the joint chance is not the product. The simulator resamples real score-versus-line residual pairs, so dependence comes from data.

**What are the limits?** One sport, closing lines, a free live feed several seconds behind the broadcast, and a small Kalshi history. Past performance does not predict future results.

**What would you do with more time?** A season of live ticks to publish the repricing-lag distribution, then test whether any gap survives fees and the spread.
