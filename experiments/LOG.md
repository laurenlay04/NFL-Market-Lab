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

## Favorite-longshot test, Kalshi (2026-12-06)

Kalshi pre-kickoff prices, 139 games. Small sample: read intervals, not point estimates.

Slope 1.233 (95% 0.791 to 1.808), intercept -0.297. Prices are consistent with honest (slope 1, intercept 0).

Buying each side at the ask, fees included:

| Ask range | Contracts | Avg ask | Win rate | Return | 95% interval |
|---|---|---|---|---|---|
| 10%-20% | 12 | 16% | 8% | -51.3% | -100.0% to +53.9% |
| 20%-30% | 36 | 25% | 28% | +5.0% | -47.8% to +61.2% |
| 30%-40% | 45 | 36% | 29% | -22.4% | -57.8% to +13.5% |
| 40%-50% | 38 | 44% | 42% | -7.1% | -41.0% to +27.9% |
| 50%-60% | 36 | 55% | 53% | -6.2% | -35.9% to +22.4% |
| 60%-70% | 53 | 64% | 70% | +6.3% | -13.7% to +24.0% |
| 70%-80% | 34 | 74% | 76% | +1.0% | -18.5% to +17.5% |
| 80%-90% | 18 | 83% | 78% | -7.7% | -33.3% to +12.2% |

## Kalshi vs Vegas (2026-12-06)

139 games with both prices and a result. Small sample: trust the intervals, not the point estimates.

| | Kalshi | Vegas |
|---|---|---|
| Brier | 0.2008 | 0.2014 |
| Log loss | 0.5876 | 0.5886 |

Kalshi scores better, but the paired difference in log loss (Kalshi minus Vegas, positive = Kalshi better) is +0.0010 [-0.0037, +0.0052], p = 0.63.

Average gap between the two prices: 0.9 points. Weight on Kalshi's disagreement c = **1.94** (95% -6.51 to 11.65); 0 means Vegas is right, 1 means Kalshi is.

Buying the cheaper side whenever the gap is 3+ points: too few trades to measure.
