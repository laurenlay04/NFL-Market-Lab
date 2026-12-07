# What I learned trying to beat the NFL betting market (and failing, carefully)

*A short write-up of NFL Market Lab. Paper trading only; nothing here places an order.*

## The question

Sports betting markets are one of the few places where a prediction gets a price and a verdict within days. That makes them a good
laboratory for a question quant researchers care about: when you think you have found an edge, how do you know it is real?

My question was narrow: **is the NFL moneyline market efficient, or can a model, or a popular betting idea, find information the price is missing?**

## What I built

- **A walk-forward research lab.** Every model or idea is scored on seasons it never trained on. I declared 14 ideas in advance (wind,
  cold, primetime, rest, revenge games, win streaks and so on), then added 3 more after seeing the first batch came back empty and
  corrected for all 17 jointly (Benjamini-Hochberg). The 2026 season stayed locked.
- **A check on the checker.** I fed the lab random-noise features (flagged 6 times in 100, about 5 expected, so it does not invent
  findings) and planted real edges of known size to measure what it can detect (2 points of win probability: found 12% of the time;
  10 points: 100%). So a null result means "no large, easy edge", not "nothing there".
- **A model shootout.** Elo, regularized ridge ratings and gradient-boosted trees against the Vegas line on 1,865 games.
- **A backtester.** Eight simple betting rules replayed at closing moneylines with the book's cut included, with bootstrap intervals,
  drawdowns, a Sharpe-style ratio and a luck check against random bets.
- **A same-game parlay simulator.** Multiplying leg odds is wrong when legs share a game. I resample historical (margin minus spread,
  total minus total line) pairs so the dependence is real, and add player props with a Gaussian copula whose correlations I measured
  from player-game data.
- **A live forecast record.** A hash-chained, append-only ledger written before kickoff, mirrored to GitHub by a scheduled job so the
  timestamps are not just my word.
- **An in-game win-probability model and live logger** that records its own probability beside Kalshi's price every few seconds, and a
  lag analysis that measures how long the market takes to reprice a score.

## What I found

1. **The market is hard to beat.** Vegas Brier 0.2105; my best market-free model 0.223. Adding the market line as an input to a
   gradient-boosted model made it *worse* (p = 0.01). Extra flexibility fit noise.
2. **None of the 17 popular ideas survive correction.** The smallest corrected q-value was 0.81.
3. **The price is the edge, and the book takes it.** Every betting rule loses once the 3.2% average overround is paid. At a fair price,
   backing 60-80% favorites sits at -0.1%: the idea is fine, the price absorbs it. Longshots under 30% lose 11% even at a fair price.
4. **Same-game legs are far from independent, and a simulator captures it.** On combos the simulator called strongly linked (1.7x or
   more), the real hit rate was 25.6%, the simulation said 25.2%, and multiplying odds said 12.3%. That is a pricing lesson, not an edge:
   sportsbooks price the link too.
5. **My own forecasts were overconfident.** On one live game, my 80% ranges contained the result 56-60% of the time. The prediction
   journal exists to catch exactly that.
6. **A home-grown win-probability model is useful but not state of the art.** On 122,556 plays from unseen seasons it scores Brier 0.154,
   against 0.147 for nflfastR's spread-aware model (the fair comparison, since both use the pregame line) and 0.210 for the line alone.
   It trails nflfastR in every quarter; an earlier comparison against nflfastR's spread-free column made it look better than it is.

## What I would do next

- Collect a season of live ticks and publish the repricing-lag distribution, with the feed's own delay separated from the market's.
- Test whether any short-lived gap survives fees and the bid-ask spread. I expect it does not, and a clean null there would be a result.
- Extend to point spreads and totals, where more games and more price variation give the tests more power.

## What this is not

It is not a betting system and it makes no claim of profit. The result is the method and the measured conclusion that, on the evidence
here, the market is hard to beat. Past results do not predict future ones.
