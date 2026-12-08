# NFL Market Lab: How to use it

NFL Market Lab compares a simple statistical model's win chances with the prices on Kalshi, a prediction market, and checks honestly whether the model is any good. It is a research project. Everything is paper trading: no real money is involved.

> So far the evidence says the model does not beat the market. The market's price is usually the better estimate. This site is built to measure that honestly, not to hand out bets.

## 60-second tour

- **Overview**: Headline numbers and charts on one page.
- **Biggest gaps**: Games where the model and Kalshi disagree the most.
- **Games**: Every unplayed game with the model and market chances side by side.
- **Matchups**: Weak defenses against productive players, plus defense-vs-position rankings.
- **Teams**: Sortable team stats: points, EPA, yards.
- **Report card**: How well the model predicted past seasons compared with Vegas.
- **Results**: Finished games: what the model and market thought, and what happened.
- **Paper trades**: A pretend trade log that checks whether the gaps ever paid off.
- **Paper slip**: See what a bet would cost and pay, and how often it must win. Nothing is placed.
- **Live ledger**: Forecasts locked before kickoff and graded afterward.

## Overview

One page with the headline numbers and four charts.

**How to read it**

1. Top tiles: how the model compares with Vegas, the live ledger, paper trades and the biggest gap right now.
2. Season bars: red means the model did worse than Vegas that season, blue means better.
3. Calibration: dots on the diagonal mean the model's percentages were honest.

**Example.** A 55% dot sitting at 50% on the vertical axis means the model was a little overconfident there.

**Watch out**

- One season is only ~270 games, so single bars bounce around.
- The live ledger is the cleanest test because forecasts are locked before kickoff.

## Game preview

One page per upcoming game that pulls together everything the lab knows: the model, Kalshi and Vegas side by side, why the model says what it says, how past gaps like this one turned out, season stats, recent form, key players, matchup angles, paper prices and the most likely same-game parlays.

**How to read it**

1. Pick a game at the top. Tonight's game is first. On the Games tab, 'Full preview →' on any card opens the same page.
2. 'Three opinions' shows Kalshi's price, the Vegas moneyline with the bookmaker's margin removed, and the model, each as one bar split between the two teams.
3. 'Before you trust the gap' shows how the model's side did this season when it disagreed with Kalshi by a similar amount, after fees, plus what the model can't see (injuries, weather, late news).
4. 'Team news' lists each team's latest headlines, with injuries and QB status first. Links open the original source. Refreshed daily (or run make news).
5. Season stats are side by side and the better number is green. For defense, lower EPA allowed is better.
6. Paper bet shows what $10 on each side would cost and pay at the current Kalshi ask, fee included. Nothing is placed.

**Example.** "Model 61% SEA, Kalshi 71%" with a bucket line of "16 of 40 won, −1.25 units" means: the model is much lower on Seattle than the market, and in past gaps of this size, siding with the model lost money.

**Watch out**

- The model has trailed the market in every backtest. A big gap usually means the model is missing news, not that the market is wrong.
- Player and matchup sections are descriptive. Sportsbooks price these too.
- Same-game parlay chances come from simulating past games with a similar spread and total, not from this matchup's details.
- Headlines are sorted by keywords, so a story that just mentions a QB can be tagged QB. The model does not use news.

## Biggest gaps

Games where the model and Kalshi differ by 5 percentage points or more, ranked by the size of the gap. These are paper picks, meaning pretend trades for testing.

**How to read it**

1. "X to win" is the team the model likes more than the market does.
2. "Model says" is the model's chance that team wins. "Kalshi price" is what the market charges for a $1 contract on that team, which is roughly the market's chance (40% means 40 cents).
3. "Gap" is the difference in points. A bigger gap means a bigger disagreement, not a better bet.
4. Read the reason line under each pick. It lists what the model used: team ratings, per-play efficiency (EPA), each starting quarterback's track record, any change of quarterback, and home field.

**Example.** "DET to win: Model 78%, Kalshi 40%, gap +37.7." The model is far more bullish on Detroit than the market. Before believing it, check the news: a quarterback injury or weather could explain why the market is lower.

**Watch out**

- The Report card shows the model scores worse than the market, so a big gap is usually the model missing something, not the market being wrong.
- Treat every pick as a hypothesis to test on the Paper trades tab, not as a recommendation.
- If the page says there are no picks, no game currently has a gap of 5+ points, or prices have not been refreshed (see Weekly routine).

## Games

Every game not yet played this season, as cards. Each team shows the model's chance, Kalshi's price and a few quick facts.

**How to read it**

1. Under each team: record, points scored and allowed per game, and a flag if the starting QB is listed out. The header shows kickoff time and the Vegas line.
2. The orange bar is Kalshi's price for that team and the blue tick is the model's chance. Bar and tick close together means they agree.
3. The blue pill is the model. The orange pill is the Kalshi price you would pay. A ⚑ note appears when the two differ by 5 points or more.
4. Tap a Kalshi price to add it to Your picks at the bottom. The sheet shows what a $10 stake pays if every pick wins and how often that happens. Tap again to remove it. One side per game.
5. A dash (–) instead of a number means no live Kalshi price is saved for that game yet.

**Example.** "Houston: Model 53%, Kalshi 59%" means the market likes Houston more than the model does. Adding it to your picks shows what a win would pay.

**Watch out**

- Games far in the future often have no Kalshi price yet.
- Prices change quickly. The page shows the last saved prices, so check the "updated" line at the bottom.
- A combo's payout looks big because every pick has to win. The sheet shows how often that really happens.

## Matchups

Two tables built from real player and team stats: a watchlist of soft defenses facing productive players, and a ranking of every defense against each position.

**How to read it**

1. Watchlist: each player card is a productive player whose team faces a defense that allows a lot to his position. The card shows his season average, that defense's rank, and the naive projection; a player listed for two stats shows both on one card. "Show as a table" lists the same rows in a table.
2. "Def. rank" counts from 1 (allows the least) to 32 (allows the most). "Allows / game" is what that defense gives up to the whole position per game; "League avg" is the typical amount.
3. "Player avg" is that player's season average. "Naive projection" is the player's average scaled by how soft the defense is: player average x (allows / league average).
4. Defense vs position: pick a stat from the menu to rank all 32 defenses. Rank 32 is the softest. "Next opponent" shows who they play this week.

**Example.** "DAL, WR receiving yards, rank 30, allows 177 vs league 148, player avg 122, projection 146." Dallas gives up about 20% more WR yards than normal, so a receiver averaging 122 might be expected to do somewhat better.

**Watch out**

- These numbers describe the past. They are not predictions, and sportsbooks already use the same stats when they set prices.
- Rankings move a lot from week to week and rest on small samples, especially for one position on one team.
- A projection ignores injuries, game script, weather, and who actually plays.

## Teams

One row per team with record and key stats. Click any column heading to sort.

**How to read it**

1. Pts/g and Pts allowed/g are average points scored and allowed per game.
2. EPA/play (expected points added) measures how much each play helps or hurts the offense. Offense: higher is better. Defense: lower (more negative) is better.
3. Off rank and Def rank: 1 is best of 32.
4. Pass/Rush yds are per game, for and against.
5. Select a team name to open its team card: logo, key numbers, and player cards for its top players (ordered by total yards per game). A player who changed teams only counts his games for this team. Close it with the ✕.

**Example.** Sort by Off rank to see the best offenses first. A team with a good Off rank and a good Def rank is strong on both sides of the ball.

**Watch out**

- Stats cover this season only, and some teams have played a game more or less than others.
- Good stats do not automatically mean good odds. The market already knows how good teams are.

## Report card

How accurate the model has been in past seasons, compared with Vegas moneylines. For each season the model is trained only on earlier seasons, so it is a fair test.

**How to read it**

1. Brier score measures prediction error. 0 is perfect and 0.25 is a coin flip. Lower is better.
2. Compare Model Brier with Vegas Brier. If the model's number is higher, the model is worse.
3. Accuracy is how often the higher-probability team won.
4. Calibration table: for games where the model gave the home team a certain chance, how often did the home team actually win? Blue dot = what the model said, orange dot = what happened. Dots on top of each other mean well calibrated.

**Example.** A summary like "Model Brier 0.22, Vegas Brier 0.21 over about 1,900 games" means the model's probabilities were about 5% less accurate than the betting market's.

**Watch out**

- One season is only about 270 games, so a single year can bounce either way.
- Small calibration rows (a few hundred games) wobble, so look for big, consistent gaps.

## Live ledger

A record of forecasts logged before kickoff that nobody can quietly change.

**How to read it**

1. Each forecast is stored with the Kalshi price at that moment and a fingerprint (hash) that includes the previous entry.
2. After the game, the model and the market are both scored against the result (Brier, lower is better).
3. The running gap below zero means the model is ahead of Kalshi.

**Example.** Chain verified means no past entry was edited or deleted.

**Watch out**

- A handful of games proves nothing; look again after a few weeks.
- The fingerprints only protect against edits if the ledger file is also saved somewhere you do not control, such as GitHub.

## Results

Finished games this season with scores, plus what the model and Kalshi thought beforehand.

**How to read it**

1. The header shows the final score. Each team card shows the chances the model and Kalshi gave before kickoff.
2. Model and Market columns are the home team's win chance before the game. If the home team won and the number was above 50%, the prediction was right.
3. The market number appears only for games where a Kalshi price was saved before kickoff.

**Example.** "KC 17 – LA 10, Model 58% (home)" means the model liked the home team, but the road team won.

**Watch out**

- One game proves nothing. A 70% favorite loses three times in ten.
- Use this page for spot checks. Use the Report card for the overall verdict.

## Paper trades

A pretend trade log. On finished games where the model and the Kalshi price disagreed by 5+ points, it pretends to buy the model's side and scores the result, including costs.

**How to read it**

1. A contract bought at price P pays $1 if it wins and $0 if not. Buying at 40 cents wins 60 cents or loses 40 cents. These are "units" (dollars per contract).
2. Trades are filled at the ask price (what you would really pay) and charged Kalshi's taker fee. "At midpoint, no fees" shows the same trades without those costs.
3. "Typical random swing" is how much the total moves from luck alone with this many trades. If your net result is smaller than twice that, it cannot be told apart from luck.
4. "Does a bigger gap do better?" splits trades by gap size. If the model had real information, bigger gaps would do better.
5. The chart shows the running total. The table below lists every trade.

**Example.** "80 trades, 40% won, average price 39%" means winning about as often as the prices implied, so no evidence of an edge.

**Watch out**

- This is not real money. Paper results ignore things like not getting filled at the quoted price.
- Wait for hundreds of trades before drawing conclusions, and never size a real bet from a short winning streak.

## Paper slip

A pretend bet slip. Pick a live Kalshi price (or type your own), enter a stake, and see what it would cost, what it would pay, and how often it has to win to be worth it. Nothing is ever placed.

**How to read it**

1. One bet: choose a market. The price in cents is also the market's chance (57¢ means about 57%). You pay the ask price plus Kalshi's fee, and each contract pays $1 if it wins.
2. Break-even chance is how often you must win just to come out even after the fee. Compare it with your own chance: if yours is lower, the bet loses money on average.
3. "My chance" is optional. Leave it blank to see what the bet is worth if the market is right, which is always a small loss.
4. Parlay: add legs and every one must win. The chance multiplies, so it shrinks fast, and the payout multiplies too. The table shows what each extra leg does.
5. With exactly two legs, use the relatedness slider. A team winning and its star scoring first tend to happen together, so the real chance is higher than multiplying. At 0 the legs are treated as unrelated.
6. Odds converter: turns sportsbook odds like +550 into a price you can type into a leg.

**Example.** A 57¢ side with a $10 stake buys 17 contracts for $9.99 including the fee. A win pays $17.00 (+$7.01). You must win 58.8% of the time to break even, even though the market says 57%.

**Watch out**

- Kalshi lists game winners here. First-touchdown and player markets are not pulled by this app, so type their price or odds yourself.
- A parlay's big payout is just a small chance in disguise. Fair payout is what it would pay with no fee and no gap; the real payout is lower.
- Your chance is only as good as your evidence. In backtests this model's chances were worse than the market's, so test an idea on past games before believing it.
- This is a calculator, not advice. It places no bets and Claude and this project do not recommend any.

## Parlay lab

Same-game combinations for one upcoming game, with the chance that every leg wins together, worked out by simulating the game thousands of times. Paper analysis only: nothing is placed.

**How to read it**

1. Pick a game, the most legs a combination can have, and how to rank the list.
2. "Chance" is how often all legs won together in the simulated games. "If independent" is what you get by multiplying each leg's chance, which is how many parlay calculators work.
3. "Linked" is the ratio of the two. Above 1 means the legs tend to win together, for example a favorite covering and winning outright. The simulator was checked on 2012 to 2025 games and was far closer to real results than multiplying.
4. Add player props by choosing a stat and typing a chance (from a line or your own view). The lab adds how that stat moves with the game's margin and total, measured on real games.
5. "Pays" assumes the legs are priced as unrelated. Books price the link, so real payouts are lower. Compare the chance with the fair payout rather than trusting that column.

**Example.** Say the model sees CLE as a 3-point favorite and the total at 40.5. "CLE ML + Under 40.5" might show a 31% chance against 22% if the legs were unrelated, because low-scoring games favor the team that leads. That is a x1.4 link. It says nothing yet about whether any price is good.

**Watch out**

- A high chance is not an edge. It only says how likely the legs are together; whether a price beats that chance is a separate question this tab does not claim to answer.
- Prop chances are inputs you supply. Only the relationship to the game is measured.

## Backtest

Simple betting rules replayed on ten seasons of closing prices, using the real price including the book's cut. Paper only: it shows what each rule would have done, not what it will do.

**How to read it**

1. Pick a rule to see its running profit in units, where one unit is one $1 bet.
2. "With the book's price" pays the real odds. "At a fair price" removes the book's cut. The gap between the curves is what the book keeps.
3. The 95% range under each rule is how much its return could move by luck alone. If the range includes zero, the data cannot tell the rule from chance.
4. "Luck" is the share of random bets, same count, that did at least as well.

**Example.** "Favorites 60-80%" wins about 69% of the time and loses a few percent a bet with the book's cut, but sits near zero at a fair price. That is what an efficient market looks like: the idea is fine, the price takes the edge.

**Watch out**

- A rule that looks good over 100 bets is usually luck. Look at the range, not the point estimate.
- All rules use closing prices, which are the sharpest. Real prices earlier in the week can differ.

## In-game model

A win-probability model that updates every play, logged next to Kalshi's price while games are in progress, to measure how quickly the market reprices after a score.

**How to read it**

1. Start the logger during a game with python -m nfl_market.live.logger. It saves a row every few seconds.
2. The chart shows this model (blue) and Kalshi (orange). Dashed lines mark scoring plays.
3. "Half the move took" is the time from our feed showing a score until Kalshi covered half its eventual move. Negative means the market moved first.
4. "Move left after 5s / 20s" is how much of the repricing was still to come that long after our feed showed the score.

**Example.** A touchdown moves the home team from 55% to 72%. If Kalshi has covered half of that 12 seconds after our feed shows it, and 8% of the move is left after 20 seconds, then any gap you see is mostly a delay in the data, not a mistake by the market.

**Watch out**

- A free feed trails the broadcast by several seconds, so early gaps can be the feed's lag, not the market's.
- This measures speed. It does not claim anyone could profit from it; fees and the bid-ask gap are part of the question.

## Glossary

- **Probability / chance**: A number from 0% to 100% for how likely something is. 70% means about 7 times in 10.
- **Kalshi price**: A Kalshi contract pays $1 if the team wins. The price (say 40 cents) is roughly the market's chance, 40%.
- **Ask / bid**: The ask is the price you pay to buy right now. The bid is what you would get selling. The ask is always a bit higher.
- **Taker fee**: A charge for buying right away at the posted price. Kalshi's is about 7% of price x (1 - price) per contract, so it is largest near 50 cents.
- **Gap**: Model chance minus market price for the same team, in percentage points.
- **Brier score**: Average squared error of probability forecasts. 0 is perfect, 0.25 is a coin flip, lower is better.
- **Calibration**: Whether stated chances match reality. If you say 70% many times, you should be right about 70% of the time.
- **Elo rating**: A team strength score that goes up after wins and down after losses. About 48 points of Elo stand in for home-field advantage.
- **EPA per play**: Expected points added: how many points a play gains or loses compared with an average play in the same situation.
- **Defense rank**: Where a defense sits among 32 teams. In the stats tabs, rank 1 is best. In defense-vs-position, rank 32 means it allows the most.
- **Naive projection**: A player's season average scaled by how much the opposing defense allows. A simple back-of-envelope number, not a forecast.
- **Paper trade**: A pretend trade tracked only for testing. No money moves.
- **Units**: Profit measured per $1 contract. +1 unit means one dollar gained per contract.
- **Typical random swing**: How far a total could move from luck alone. Results smaller than this are not evidence of skill.
- **Leakage**: Accidentally using information from after the event when testing a model, which makes results look better than they are. This site only uses prices from before kickoff.
- **Contract**: One unit you buy on Kalshi. It pays $1 if the side you picked wins and $0 if it loses. The price you pay is between 1 and 99 cents.
- **Break-even chance**: How often a bet has to win just to come out even after the fee. It is always a little higher than the price.
- **Parlay**: Several bets bundled so every one must win. The chance of winning shrinks with each leg and the payout grows. Higher payout comes from lower chance, not from extra skill.
- **Correlation (relatedness)**: How much two events tend to happen together. A team winning and its player scoring first are positively related, so both happening is more likely than multiplying the chances suggests.
- **Implied odds**: A price written the way sportsbooks do: +150 means a 40% chance, -200 means about 67%. Underdogs get a plus sign, favorites a minus.
- **Same-game correlation**: Legs from one game that rise and fall together. A team winning and covering a spread are almost the same event, so multiplying their odds understates how often both happen.
- **Linked (lift)**: Simulated chance of all legs divided by the product of each leg's chance. 1.0 means unrelated, 1.5 means they hit together half again as often as multiplying says.
- **Fair payout**: What a ticket would pay if priced exactly at its true chance, with no fee or margin. 1 divided by the chance.
- **Sharpe-style ratio**: Average return per bet divided by how much it swings, scaled to a season. Higher is steadier. Near zero or negative means no reliable return.
- **Drawdown**: The biggest drop from a previous high in running profit. It measures how bad the worst stretch was.
- **Win probability**: The chance a team wins from the current moment, given score, time left, field position and the pregame line.
- **Repricing lag**: How many seconds a market takes to move to a new fair level after something happens.

## Weekly routine

The site keeps its own data fresh while it is running; there is nothing to run by hand for prices, games, predictions, stats or news.

- Whenever you want to use the site: `double-click start.command (or: make start)`. Starts the site and opens it in your browser. While it runs, it keeps Kalshi prices (every 5 minutes), scores, injuries and schedules (every 10 minutes during games, else hourly), model predictions (whenever games change), settled markets and paper trades (hourly), team stats and player cards (every 6 hours) and team news (every 3 hours) up to date by itself. Opening or refreshing the page starts an update of anything out of date; the page fills in the new numbers on its own.
- Only if you want everything re-pulled right now: `click "Update now" at the bottom of the menu (or: make refresh)`. Re-pulls every source at once instead of waiting for its schedule.
- Before each kickoff day: `python -m nfl_market.ledger log`. Locks in the model's forecast and the Kalshi price before the game. The scheduled GitHub job does this for you.
- During a game (optional): `python -m nfl_market.live.logger`. Logs the in-game model beside Kalshi every 5 seconds for the In-game model page.

Start the site by double-clicking `start.command` in the project folder (or `make start`); it opens http://127.0.0.1:8000.
