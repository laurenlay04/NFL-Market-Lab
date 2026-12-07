# Experiment log

Every run is appended here, including the null results.

## Run 2026-12-06 (walk-forward, holdout locked)

2628 games, seasons 2016-2025. Baseline: raw Vegas moneyline probability (vig removed). 14 hypotheses tested together, all declared in advance.

- Placebo check: random noise features reached p<0.05 in 6/100 in-sample tests and 0/100 walk-forward tests (about 5 expected).
- Power check (a REAL edge planted in 20% of games; share of runs the in-sample / walk-forward test found it): 2 pts 12% / 0%, 5 pts 60% / 0%, 10 pts 100% / 28%.

| Hypothesis | Games affected | In-sample p | BH q | Walk-forward gain (log loss) | Verdict |
|---|---|---|---|---|---|
| west_away_early | 10% | 0.226 | 0.776 | +0.0002 [-0.0008, +0.0013] | no evidence |
| h2h | 57% | 0.241 | 0.776 | +0.0002 [-0.0009, +0.0012] | no evidence |
| dome_visitor_cold | 3% | 0.244 | 0.776 | +0.0003 [-0.0007, +0.0014] | no evidence |
| primetime | 19% | 0.275 | 0.776 | +0.0003 [-0.0009, +0.0014] | no evidence |
| qb_change_diff | 16% | 0.309 | 0.776 | +0.0002 [-0.0007, +0.0011] | no evidence |
| streak_diff | 62% | 0.333 | 0.776 | +0.0002 [-0.0008, +0.0011] | no evidence |
| div_game | 36% | 0.478 | 0.957 | -0.0002 [-0.0014, +0.0009] | no evidence |
| revenge_diff | 27% | 0.573 | 0.965 | -0.0000 [-0.0011, +0.0010] | no evidence |
| last_margin_diff | 90% | 0.633 | 0.965 | +0.0001 [-0.0008, +0.0010] | no evidence |
| wind_hi | 8% | 0.836 | 0.965 | -0.0004 [-0.0014, +0.0007] | no evidence |
| rest_diff | 34% | 0.894 | 0.965 | -0.0000 [-0.0010, +0.0009] | no evidence |
| cold | 4% | 0.897 | 0.965 | +0.0001 [-0.0008, +0.0010] | no evidence |
| short_rest_diff | 13% | 0.951 | 0.965 | -0.0003 [-0.0015, +0.0008] | no evidence |
| bye_diff | 21% | 0.965 | 0.965 | -0.0000 [-0.0009, +0.0009] | no evidence |

In-sample p asks whether the idea explains outcomes beyond the market at all. Walk-forward gain asks whether it would have improved real out-of-sample predictions. Gain > 0 means better than the raw market; intervals including 0 are no evidence. A non-significant result is weak evidence of absence when the power above is low.


## Run 2026-12-06 (walk-forward, holdout locked)

2628 games, seasons 2016-2025. Baseline: raw Vegas moneyline probability (vig removed). 17 hypotheses tested together: batch 1 (14, declared in advance) plus batch 2 (3, declared after batch 1 came back null).

- Placebo check: random noise features reached p<0.05 in 6/100 in-sample tests and 0/100 walk-forward tests (about 5 expected).
- Power check (a REAL edge planted in 20% of games; share of runs the in-sample / walk-forward test found it): 2 pts 12% / 0%, 5 pts 60% / 0%, 10 pts 100% / 28%.

| Hypothesis | Games affected | In-sample p | BH q | Walk-forward gain (log loss) | Verdict |
|---|---|---|---|---|---|
| team_resid_diff | 100% | 0.154 | 0.808 | +0.0004 [-0.0007, +0.0015] | no evidence |
| west_away_early | 10% | 0.226 | 0.808 | +0.0002 [-0.0008, +0.0013] | no evidence |
| h2h | 57% | 0.241 | 0.808 | +0.0002 [-0.0009, +0.0012] | no evidence |
| dome_visitor_cold | 3% | 0.244 | 0.808 | +0.0003 [-0.0007, +0.0014] | no evidence |
| primetime | 19% | 0.275 | 0.808 | +0.0003 [-0.0009, +0.0014] | no evidence |
| qb_change_diff | 16% | 0.309 | 0.808 | +0.0002 [-0.0007, +0.0011] | no evidence |
| streak_diff | 62% | 0.333 | 0.808 | +0.0002 [-0.0008, +0.0011] | no evidence |
| qb_exp_diff | 99% | 0.428 | 0.903 | -0.0003 [-0.0016, +0.0009] | no evidence |
| div_game | 36% | 0.478 | 0.903 | -0.0002 [-0.0014, +0.0009] | no evidence |
| revenge_diff | 27% | 0.573 | 0.974 | -0.0000 [-0.0011, +0.0010] | no evidence |
| last_margin_diff | 90% | 0.633 | 0.978 | +0.0001 [-0.0008, +0.0010] | no evidence |
| wind_hi | 8% | 0.836 | 1.000 | -0.0004 [-0.0014, +0.0007] | no evidence |
| rest_diff | 34% | 0.894 | 1.000 | -0.0000 [-0.0010, +0.0009] | no evidence |
| cold | 4% | 0.897 | 1.000 | +0.0001 [-0.0008, +0.0010] | no evidence |
| short_rest_diff | 13% | 0.951 | 1.000 | -0.0003 [-0.0015, +0.0008] | no evidence |
| bye_diff | 21% | 0.965 | 1.000 | -0.0000 [-0.0009, +0.0009] | no evidence |
| qb_resid_diff | 100% | 1.000 | 1.000 | -0.0001 [-0.0012, +0.0009] | no evidence |

In-sample p asks whether the idea explains outcomes beyond the market at all. Walk-forward gain asks whether it would have improved real out-of-sample predictions. Gain > 0 means better than the raw market; intervals including 0 are no evidence. A non-significant result is weak evidence of absence when the power above is low.


## Favorite-longshot test, Vegas history (2026-12-06)

Vegas moneylines (vig removed), 5051 regular-season games, 2006-2025. Both sides of every game counted in the buckets.

| Price range | Sides | Avg price | Actually won | Gap (pts) | 95% interval |
|---|---|---|---|---|---|
| 0%-10% | 48 | 8.4% | 4.2% | -4.3 | 1.2% to 14.0% |
| 10%-20% | 536 | 15.8% | 14.6% | -1.2 | 11.8% to 17.8% |
| 20%-30% | 1268 | 25.3% | 24.2% | -1.1 | 21.9% to 26.6% |
| 30%-40% | 1681 | 35.2% | 37.0% | +1.8 | 34.7% to 39.3% |
| 40%-50% | 1492 | 44.5% | 44.9% | +0.4 | 42.4% to 47.4% |
| 50%-60% | 1544 | 55.3% | 54.9% | -0.4 | 52.4% to 57.4% |
| 60%-70% | 1681 | 64.8% | 63.0% | -1.8 | 60.7% to 65.3% |
| 70%-80% | 1268 | 74.7% | 75.8% | +1.1 | 73.4% to 78.1% |
| 80%-90% | 536 | 84.2% | 85.4% | +1.2 | 82.2% to 88.2% |
| 90%-100% | 48 | 91.6% | 95.8% | +4.3 | 86.0% to 98.8% |

Slope **1.040** (95% 0.965 to 1.122), intercept -0.047 (-0.111 to +0.015). Prices are consistent with honest (slope 1, intercept 0).

These are de-vigged fair prices, not prices you can trade at, so this shows whether the bias exists, not whether it pays.

## Parlay simulator validation (2026-12-06)

3663 games, seasons 2012-2025, 242536 same-game combinations (2-3 legs). Pool = earlier seasons only. Ran in 30s.

| | Brier (lower is better) |
|---|---|
| Simulation | 0.12482 |
| Multiply the odds | 0.13527 |

Simulation better by 0.01045 (95% 0.01021 to 0.01070) per combination, averaged over games.

Where correlation matters most, by how much the simulation says the legs move together (lift = joint / product):

| Lift bucket | Combos | Actually hit | Simulation said | Multiplying said |
|---|---|---|---|---|
| 0 to 0.8 | 120762 | 6.4% | 5.7% | 17.3% |
| 0.8 to 0.95 | 1986 | 25.6% | 21.3% | 24.7% |
| 0.95 to 1.05 | 43174 | 24.9% | 24.2% | 24.2% |
| 1.05 to 1.3 | 17559 | 21.3% | 19.4% | 16.4% |
| 1.3 to 1.7 | 44425 | 34.7% | 34.1% | 22.7% |
| 1.7 to 99 | 14630 | 25.6% | 25.2% | 12.3% |

## Model shootout (2026-12-06)

1865 regular-season games 2019-2025, walk-forward, 2026 holdout locked. Brier: lower is better; gain vs market is in log loss, positive = beats the market, with a 95% paired-bootstrap interval.

| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] |
|---|---|---|---|---|
| market | 0.2105 | 0.6084 | 66.5% | (the benchmark) |
| elo | 0.2232 | 0.6383 | 63.4% | -0.0299 [-0.0400, -0.0204] |
| current | 0.2228 | 0.6368 | 63.3% | -0.0284 [-0.0374, -0.0192] |
| ridge | 0.2237 | 0.6386 | 64.1% | -0.0302 [-0.0389, -0.0213] |
| gbm | 0.2259 | 0.6431 | 62.7% | -0.0347 [-0.0442, -0.0248] |
| gbm+market | 0.2137 | 0.6157 | 64.8% | -0.0073 [-0.0134, -0.0015] |
| blend | 0.2108 | 0.6092 | 66.4% | -0.0008 [-0.0025, +0.0010] |

Against the current model: ridge -0.0018 [-0.0078, +0.0041]; gbm -0.0063 [-0.0132, +0.0005] (log-loss gain, positive = better than current).
Best market-free model used in the blend: current.

## Strategy backtest (2026-12-06)

2628 games 2016-2025, closing moneylines, flat 1-unit bets, average overround 3.2%. Predictions are walk-forward.

| Rule | Bets | Win rate | Return per unit [95% CI] | At fair price | Sharpe | Max drawdown | Random bets did as well |
|---|---|---|---|---|---|---|---|
| Model edge: current | 1896 | 41.1% | -5.6% [-11.8, +0.5] | -2.7% | -0.59 | 164u | 72% |
| Model edge: ridge | 1896 | 36.9% | -8.8% [-14.8, -2.9] | -5.9% | -0.89 | 192u | 98% |
| Model edge: gbm | 2006 | 41.1% | -8.6% [-13.9, -3.0] | -5.7% | -0.94 | 182u | 96% |
| Model edge: blend | 94 | 62.8% | -5.6% [-21.2, +10.0] | -3.0% | -0.31 | 10u | 54% |
| Favorites 60-80% | 1542 | 69.2% | -3.1% [-6.6, +0.1] | -0.1% | -0.60 | 51u | 36% |
| Longshots under 30% | 910 | 19.9% | -14.2% [-25.2, -2.4] | -11.4% | -0.75 | 132u | 100% |
| Every home team | 2628 | 54.6% | -4.9% [-8.8, -1.0] | -1.9% | -0.78 | 143u | 65% |
| Every underdog | 2628 | 33.3% | -5.6% [-11.0, -0.3] | -2.7% | -0.63 | 187u | 78% |

## In-game win probability model (2026-12-06)

Trained on 2016-2022 (278,571 plays), tested on 2023-2025 (122,556 plays, games never seen). Brier, lower is better.

| Slice | Plays | This model | nflfastR | Pregame line only |
|---|---|---|---|---|
| all plays | 122,556 | 0.1538 | 0.1621 | 0.2102 |
| last 5 min | 13,989 | 0.0906 | 0.0813 | 0.2173 |
| Q4 before last 5 | 19,580 | 0.1085 | 0.1062 | 0.2103 |
| Q3 | 27,826 | 0.1419 | 0.1454 | 0.2092 |
| Q2 | 33,600 | 0.1738 | 0.1866 | 0.2087 |
| Q1 | 27,561 | 0.2057 | 0.2298 | 0.2095 |

Calibration of this model on the test plays (said vs happened): 3% to 6%; 15% to 18%; 25% to 28%; 35% to 38%; 45% to 48%; 55% to 58%; 65% to 67%; 75% to 75%; 85% to 83%; 97% to 95%

## In-game win probability model (2026-12-06)

Trained on 2016-2022 (278,571 plays), tested on 2023-2025 (122,556 plays, games never seen). Brier, lower is better.

| Slice | Plays | This model | nflfastR | Pregame line only |
|---|---|---|---|---|
| all plays | 122,556 | 0.1538 | 0.1621 | 0.2102 |
| last 5 min | 13,989 | 0.0906 | 0.0813 | 0.2173 |
| Q4 before last 5 | 19,580 | 0.1085 | 0.1062 | 0.2103 |
| Q3 | 27,826 | 0.1419 | 0.1454 | 0.2092 |
| Q2 | 33,600 | 0.1738 | 0.1866 | 0.2087 |
| Q1 | 27,561 | 0.2057 | 0.2298 | 0.2095 |

Calibration of this model on the test plays (said vs happened): 3% to 6%; 15% to 18%; 25% to 28%; 35% to 38%; 45% to 48%; 55% to 58%; 65% to 67%; 75% to 75%; 85% to 83%; 97% to 95%

## Run 2026-12-06 (walk-forward, holdout locked)

2628 games, seasons 2016-2025. Baseline: raw Vegas moneyline probability (vig removed). 17 hypotheses tested together: batch 1 (14, declared in advance) plus batch 2 (3, declared after batch 1 came back null).

- Placebo check: random noise features reached p<0.05 in 6/100 in-sample tests and 0/100 walk-forward tests (about 5 expected).
- Power check (a REAL edge planted in 20% of games; share of runs the in-sample / walk-forward test found it): 2 pts 12% / 0%, 5 pts 60% / 0%, 10 pts 100% / 28%.

| Hypothesis | Games affected | In-sample p | BH q | Walk-forward gain (log loss) | Verdict |
|---|---|---|---|---|---|
| team_resid_diff | 100% | 0.154 | 0.808 | +0.0004 [-0.0007, +0.0015] | no evidence |
| west_away_early | 10% | 0.226 | 0.808 | +0.0002 [-0.0008, +0.0013] | no evidence |
| h2h | 57% | 0.241 | 0.808 | +0.0002 [-0.0009, +0.0012] | no evidence |
| dome_visitor_cold | 3% | 0.244 | 0.808 | +0.0003 [-0.0007, +0.0014] | no evidence |
| primetime | 19% | 0.275 | 0.808 | +0.0003 [-0.0009, +0.0014] | no evidence |
| qb_change_diff | 16% | 0.309 | 0.808 | +0.0002 [-0.0007, +0.0011] | no evidence |
| streak_diff | 62% | 0.333 | 0.808 | +0.0002 [-0.0008, +0.0011] | no evidence |
| qb_exp_diff | 99% | 0.428 | 0.903 | -0.0003 [-0.0016, +0.0009] | no evidence |
| div_game | 36% | 0.478 | 0.903 | -0.0002 [-0.0014, +0.0009] | no evidence |
| revenge_diff | 27% | 0.573 | 0.974 | -0.0000 [-0.0011, +0.0010] | no evidence |
| last_margin_diff | 90% | 0.633 | 0.978 | +0.0001 [-0.0008, +0.0010] | no evidence |
| wind_hi | 8% | 0.836 | 1.000 | -0.0004 [-0.0014, +0.0007] | no evidence |
| rest_diff | 34% | 0.894 | 1.000 | -0.0000 [-0.0010, +0.0009] | no evidence |
| cold | 4% | 0.897 | 1.000 | +0.0001 [-0.0008, +0.0010] | no evidence |
| short_rest_diff | 13% | 0.951 | 1.000 | -0.0003 [-0.0015, +0.0008] | no evidence |
| bye_diff | 21% | 0.965 | 1.000 | -0.0000 [-0.0009, +0.0009] | no evidence |
| qb_resid_diff | 100% | 1.000 | 1.000 | -0.0001 [-0.0012, +0.0009] | no evidence |

In-sample p asks whether the idea explains outcomes beyond the market at all. Walk-forward gain asks whether it would have improved real out-of-sample predictions. Gain > 0 means better than the raw market; intervals including 0 are no evidence. A non-significant result is weak evidence of absence when the power above is low.


## Favorite-longshot test, Vegas history (2026-12-06)

Vegas moneylines (vig removed), 5051 regular-season games, 2006-2025. Both sides of every game counted in the buckets.

| Price range | Sides | Avg price | Actually won | Gap (pts) | 95% interval |
|---|---|---|---|---|---|
| 0%-10% | 48 | 8.4% | 4.2% | -4.3 | 1.2% to 14.0% |
| 10%-20% | 536 | 15.8% | 14.6% | -1.2 | 11.8% to 17.8% |
| 20%-30% | 1268 | 25.3% | 24.2% | -1.1 | 21.9% to 26.6% |
| 30%-40% | 1681 | 35.2% | 37.0% | +1.8 | 34.7% to 39.3% |
| 40%-50% | 1492 | 44.5% | 44.9% | +0.4 | 42.4% to 47.4% |
| 50%-60% | 1544 | 55.3% | 54.9% | -0.4 | 52.4% to 57.4% |
| 60%-70% | 1681 | 64.8% | 63.0% | -1.8 | 60.7% to 65.3% |
| 70%-80% | 1268 | 74.7% | 75.8% | +1.1 | 73.4% to 78.1% |
| 80%-90% | 536 | 84.2% | 85.4% | +1.2 | 82.2% to 88.2% |
| 90%-100% | 48 | 91.6% | 95.8% | +4.3 | 86.0% to 98.8% |

Slope **1.040** (95% 0.965 to 1.122), intercept -0.047 (-0.111 to +0.015). Prices are consistent with honest (slope 1, intercept 0).

These are de-vigged fair prices, not prices you can trade at, so this shows whether the bias exists, not whether it pays.

## Model shootout (2026-12-06)

1865 regular-season games 2019-2025, walk-forward, 2026 holdout locked. Brier: lower is better; gain vs market is in log loss, positive = beats the market, with a 95% paired-bootstrap interval.

| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] |
|---|---|---|---|---|
| market | 0.2105 | 0.6084 | 66.5% | (the benchmark) |
| elo | 0.2232 | 0.6383 | 63.4% | -0.0299 [-0.0400, -0.0204] |
| current | 0.2228 | 0.6368 | 63.3% | -0.0284 [-0.0374, -0.0192] |
| ridge | 0.2237 | 0.6386 | 64.1% | -0.0302 [-0.0389, -0.0213] |
| gbm | 0.2257 | 0.6429 | 63.1% | -0.0345 [-0.0440, -0.0247] |
| gbm+market | 0.2138 | 0.6159 | 64.8% | -0.0075 [-0.0136, -0.0018] |
| blend | 0.2108 | 0.6092 | 66.4% | -0.0008 [-0.0025, +0.0010] |

Against the current model: ridge -0.0018 [-0.0078, +0.0041]; gbm -0.0061 [-0.0132, +0.0008] (log-loss gain, positive = better than current).
Best market-free model used in the blend: current.

## Strategy backtest (2026-12-06)

2628 games 2016-2025, closing moneylines, flat 1-unit bets, average overround 3.2%. Predictions are walk-forward.

| Rule | Bets | Win rate | Return per unit [95% CI] | At fair price | Sharpe | Max drawdown | Random bets did as well |
|---|---|---|---|---|---|---|---|
| Model edge: current | 1896 | 41.1% | -5.6% [-11.8, +0.5] | -2.7% | -0.59 | 164u | 72% |
| Model edge: ridge | 1896 | 36.9% | -8.8% [-14.8, -2.9] | -5.9% | -0.89 | 192u | 98% |
| Model edge: gbm | 2026 | 41.3% | -8.1% [-13.8, -2.4] | -5.2% | -0.90 | 175u | 96% |
| Model edge: blend | 94 | 62.8% | -5.6% [-21.3, +10.3] | -3.0% | -0.31 | 10u | 53% |
| Favorites 60-80% | 1542 | 69.2% | -3.1% [-6.4, +0.0] | -0.1% | -0.60 | 51u | 35% |
| Longshots under 30% | 910 | 19.9% | -14.2% [-25.4, -1.9] | -11.4% | -0.75 | 132u | 100% |
| Every home team | 2628 | 54.6% | -4.9% [-9.1, -0.8] | -1.9% | -0.78 | 143u | 60% |
| Every underdog | 2628 | 33.3% | -5.6% [-11.1, -0.5] | -2.7% | -0.63 | 187u | 76% |

## Model v2: QB + EPA + home field (2026-12-07)

2628 regular-season games 2016-2025, walk-forward (train from 2010), 2026 holdout locked (not even loaded). Gain is per-game log loss, positive = better.

| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] | Gain vs current [95% CI] | Disagreement coef [95% CI] |
|---|---|---|---|---|---|---|
| market | 0.2105 | 0.6085 | 66.8% | (benchmark) | | |
| current | 0.2216 | 0.6336 | 63.7% | -0.0250 [-0.0329, -0.0170] | +0.0000 [+0.0000, +0.0000] | -0.037 [-0.255, +0.182] |
| v2_logit | 0.2173 | 0.6240 | 65.5% | -0.0154 [-0.0218, -0.0093] | +0.0096 [+0.0042, +0.0150] | -0.037 [-0.262, +0.194] |
| v2_gbm | 0.2200 | 0.6300 | 65.3% | -0.0215 [-0.0291, -0.0139] | +0.0036 [-0.0031, +0.0104] | +0.019 [-0.183, +0.196] |

Market + v2_logit blend (weight learned from earlier seasons only, 1865 games 2019-2025): gain vs market -0.0012 [-0.0032, +0.0008].
Top 10% disagreements (263 games): the v2_logit side won 37.6%; the market priced that side at 37.9%.
Disagreement coef > 0 with an interval above 0 would mean the model knows something the closing line does not.
Standardized v2_logit weights (all seasons, descriptive only): elo_diff +0.22, form_diff +0.08, ridge_margin +0.34, net_epa_diff -0.01, qb_val_diff +0.29, qb_delta_diff +0.08, final_week_diff -0.05, home_field +0.02.

## Early-line (CLV) test vs Kalshi, 2026 (2026-12-07)

**Holdout unlocked for this test** (2026, approved by the owner on 2026-12-07; 2027 is the new clean holdout).
139 regular-season 2026 games with Kalshi prices both 96h before kickoff and at kickoff (early snapshot median 96h before). Model = v2_logit trained 2010-2025, given the previous week's starter as the expected QB.

Price movement toward the model: slope +0.062 [-0.017, +0.141], correlation +0.140. Positive with an interval above 0 = the market later moved the way the model said.

Paper bets at the early Kalshi ask (CLV = closing fair price minus price paid, in probability points):

| Model edge needed | Bets | Avg CLV [95% CI] | Beat the close | Return per $ [95% CI] |
|---|---|---|---|---|
| 3% | 89 | +0.1 pts [-0.7, +1.0] | 43% | -3.9% [-27.4%, +17.9%] |
| 5% | 64 | +0.2 pts [-0.6, +1.2] | 45% | -1.1% [-28.5%, +25.7%] |

| Forecast | Brier |
|---|---|
| Kalshi 96h before | 0.2033 |
| Kalshi 48h before | 0.2013 |
| Kalshi at kickoff | 0.2008 |
| Model, early-week QB guess | 0.2082 |
| Model, actual starter | 0.2056 |
| 50/50 model + early price | 0.2040 |

Small sample (139 games): an edge of a few points cannot be told apart from luck here; treat this as a first look.

## Early-line (CLV) test vs Kalshi, 2026 (2026-12-07)

**2026 holdout unlocked once for this test with the project owner's approval (2026-12-07); 2027 is the new clean holdout.** Corrected run: no starter-change signal in the early-week model, games whose early price predates either team's previous game dropped (4: 2026_06_SEA_DEN, 2026_08_CAR_GB, 2026_12_CHI_DET, 2026_12_PHI_DAL), Kalshi taker fees included.
135 regular-season 2026 games with Kalshi prices both 96h before kickoff and at kickoff (early snapshot median 96h before). Model = v2_logit trained 2010-2025, given the previous week's starter as the expected QB.

Price movement toward the model: slope +0.061 [-0.023, +0.147], correlation +0.131. Positive with an interval above 0 = the market later moved the way the model said.

Paper bets at the early Kalshi ask (CLV = closing fair price minus price paid, in probability points):

| Model edge needed (after fee) | Bets | Avg CLV [95% CI] | Beat the close | Return per $ after fees [95% CI] |
|---|---|---|---|---|
| 3% | 66 | +0.0 pts [-0.9, +0.9] | 44% | -2.8% [-29.7%, +24.2%] |
| 5% | 49 | +0.2 pts [-0.9, +1.3] | 43% | +3.1% [-27.4%, +34.4%] |

| Forecast | Brier |
|---|---|
| Kalshi 96h before | 0.2000 |
| Kalshi 48h before | 0.1977 |
| Kalshi at kickoff | 0.1969 |
| Model, early-week QB guess | 0.2042 |
| Model, actual starter | 0.2020 |
| 50/50 model + early price | 0.2006 |

Small sample (135 games): an edge of a few points cannot be told apart from luck here; treat this as a first look.

## Model v2: QB + EPA + home field (2026-12-07)

2819 regular-season games 2016-2026, walk-forward (train from 2010), 2027 holdout locked (not even loaded). Gain is per-game log loss, positive = better.

| Model | Brier | Log loss | Accuracy | Gain vs market [95% CI] | Gain vs current [95% CI] | Disagreement coef [95% CI] |
|---|---|---|---|---|---|---|
| market | 0.2107 | 0.6089 | 66.8% | (benchmark) | | |
| current | 0.2214 | 0.6327 | 63.7% | -0.0238 [-0.0315, -0.0163] | +0.0000 [+0.0000, +0.0000] | -0.003 [-0.208, +0.177] |
| v2_logit | 0.2171 | 0.6234 | 65.4% | -0.0145 [-0.0208, -0.0083] | +0.0093 [+0.0040, +0.0145] | -0.005 [-0.264, +0.207] |
| v2_gbm | 0.2198 | 0.6295 | 65.0% | -0.0206 [-0.0285, -0.0131] | +0.0032 [-0.0035, +0.0098] | +0.029 [-0.162, +0.210] |

Market + v2_logit blend (weight learned from earlier seasons only, 2056 games 2019-2026): gain vs market -0.0011 [-0.0030, +0.0008].
Top 10% disagreements (282 games): the v2_logit side won 37.6%; the market priced that side at 38.2%.
Disagreement coef > 0 with an interval above 0 would mean the model knows something the closing line does not.
Standardized v2_logit weights (all seasons, descriptive only): elo_diff +0.24, form_diff +0.09, ridge_margin +0.32, net_epa_diff -0.02, qb_val_diff +0.30, qb_delta_diff +0.07, final_week_diff -0.05, home_field +0.03.

## In-game win probability model (2026-12-07)

Trained on 2016-2022 (278,571 plays), tested on 2023-2025 (122,556 plays, games never seen). Brier, lower is better.

Fair benchmark: nflfastR's vegas_home_wp (uses the pregame spread, like this model). Its home_wp ignores the spread and is shown for reference only.

| Slice | Plays | This model | nflfastR (with spread) | This model better by [95% CI, by game] | nflfastR (no spread) | Pregame line only |
|---|---|---|---|---|---|---|
| all plays | 122,556 | 0.1538 | 0.1473 | -0.0065 [-0.0101, -0.0032] | 0.1621 | 0.2102 |
| last 5 min | 13,989 | 0.0906 | 0.0796 | -0.0110 [-0.0161, -0.0062] | 0.0813 | 0.2173 |
| Q4 before last 5 | 19,580 | 0.1085 | 0.1032 | -0.0054 [-0.0091, -0.0018] | 0.1062 | 0.2103 |
| Q3 | 27,826 | 0.1419 | 0.1371 | -0.0048 [-0.0087, -0.0012] | 0.1454 | 0.2092 |
| Q2 | 33,600 | 0.1738 | 0.1675 | -0.0064 [-0.0107, -0.0023] | 0.1866 | 0.2087 |
| Q1 | 27,561 | 0.2057 | 0.1987 | -0.0069 [-0.0113, -0.0027] | 0.2298 | 0.2095 |

Calibration of this model on the test plays (said vs happened): 3% to 6%; 15% to 18%; 25% to 28%; 35% to 38%; 45% to 48%; 55% to 58%; 65% to 67%; 75% to 75%; 85% to 83%; 97% to 95%
