# Halal US equities at 0.30% a day: test result

**Verdict: the target was not met, and nothing tested came close.** Three strategies were designed on 2015–2020, frozen, and then run on 2021–2026. Net of costs they made between −0.028% and +0.032% a day. A halal index fund (SPUS) made about 0.056% a day over the same period with less than half the worst drawdown. I would not trade any of the three with the $50,000. A second search, of scalping and swing rules on minute data, gave the same answer: see section E. A third and deeper search found a method that made 0.336% a day in the years it was built on, then lost 78% on 2021–2026: see section F. A fourth search demanded that rules work in two separate periods. Its best rule made 0.12% a day on 2021–2026, still well short: see section G. A fifth search put scalping, day trading, swing, overnight, momentum and long-term rules in one cash account, against a target of 10% a month. It averaged 1.8% a month on years it was not tuned on: see section H.

![Growth of $50,000 out of sample, and the 48 parameter variants before and after 2021](results/oos_overview.png)

| 2021–2026, net of costs | %/day | CAGR | $50k becomes | Max drawdown | Sharpe |
|---|---|---|---|---|---|
| Target | 0.300 | 113% | $4,457,000 | | |
| SPUS, buy and hold | 0.056 | 15.1% | $115,000 | −28.2% | 0.82 |
| A Leaders | 0.032 | 8.4% | $80,832 | −66.0% | 0.40 |
| C Engine (named primary before the test) | 0.005 | 1.3% | $54,021 | −56.6% | 0.24 |
| B Pivot | −0.028 | −6.8% | $32,861 | −48.3% | −0.17 |

---

## A. Is 0.30% a day achievable long-only, with no leverage?

**Not as a sustained average.** The arithmetic is the problem before any signal is chosen.

- **What it compounds to.** 1.003^252 = 2.13, so +113% every year. $50,000 becomes about $4.5M in six years and about $94M in ten.
- **What it demands.** Growth is roughly return minus half the variance. At the 41% volatility Engine C ran at, you need about 84% a year of average return, a Sharpe ratio near 2.1. At 25% volatility you need about 3.1. The best Sharpe here out of sample was 0.40.
- **Per trade.** Engine C holds about 13 sessions and is 84% invested. To average 0.30% a day, each trade must earn about 5%. Out of sample the average trade earned 0.73% before costs.
- **For scale.** Renaissance's Medallion fund is usually quoted at about 66% a year before fees. It used leverage and short selling, which are both ruled out here.
- **Best case in-sample.** Of 315 daily-bar configurations tried on 2015–2020, the best made 0.171% a day. None reached 0.30%, even with the benefit of picking the winner afterwards.

**A realistic ceiling.** My judgement, not a test result: 0.04–0.08% a day (about 10–22% a year) is a good long-run outcome under these rules. Strong stretches of 0.10–0.13% a day do happen, and they come with 35–65% drawdowns. Single days above 0.30% are common (43% of days for Engine C); the average is what fails.

### Intraday and overnight ideas

I tested these on real minute bars for 2015–2020. The effects before costs are real. Trading costs are larger.

| Idea | Gain per trade before cost (bp) | Round-trip cost (bp) | Net result |
|---|---|---|---|
| Hold 6-month winners overnight | 11.0 | about 18 | about −19% a year |
| 5-minute opening-range breakout, high volume | 7.7 to 14.6 | 17 to 22 | −1% to −37% a year |
| 30-minute opening-range breakout | 0.4 to 6.8 | 12 to 18 | negative |
| Gap above 5%, buy 10:00, sell close | 11 to 15 | 27 | negative |
| Leaders gapping above 2%, same day | 29 to 30 | 27.5 | −0.9% to +0.4% a year; −6% to −20% at double cost |

---

## B. The three frozen architectures

**Common to all**

- **Universe:** US companies passing the halal screen on that date, 20-day median dollar volume of at least $20M, price of at least $5. About 507 names a day in 2021–2026.
- **Timing:** signals use the close of day t and fill at the open of day t+1. Stops trigger during the day and fill at the stop price, or at the open if the stock gaps through it.
- **Costs per side:** 5 bp for large liquid names (market cap ≥ $10B and volume ≥ $100M a day), 10 bp otherwise, plus 5 bp on stop exits. Positions are capped at 1% of daily volume.
- **Cash:** earns 0%. No leverage, shorts, options or gold.

### A Leaders: concentrated momentum

1. **Regime:** SPY closes above its 200-day average. If not, sell everything and block new entries.
2. **Eligible:** price at least 87.5% of its 52-week high, above its 50-day and 200-day averages, and a positive 6-month return.
3. **Rank:** average of the 126-day and 63-day return ranks.
4. **Entry:** at the week's last close, fill empty slots with the best-ranked names (top 8 only), bought at the next open. Four slots of 25% each.
5. **Exit:** at the weekly check the stock is no longer in the top 12 or no longer meets rule 2 (including the halal screen), or price falls 5 ATR(20) below its highest close since entry, or the regime turns off.
6. **Safe haven:** SPSK (sukuk) only while the regime is off; otherwise unused cash sits at 0%.

### B Pivot: earnings-style gap continuation

1. **Signal day:** opens at least 8% (and under 100%) above the prior close, volume at least 3× its 50-day average, closes in the upper half of the day's range and at least 6% above the prior close.
2. **Entry:** next open, ranked by relative volume. Five slots of 20% each. No regime filter.
3. **Exit:** the signal day's low, a 4-ATR trailing stop, or 20 sessions, whichever comes first. The halal screen is checked at entry only, so a stock that fails during the hold (20 sessions at most) is kept until its normal exit.
4. **Safe haven:** none; unused cash sits at 0%.

This uses the price and volume footprint of a surprise. It does not read the earnings figures themselves.

### C Engine: both sleeves sharing capital (primary)

1. Five shared slots of 20% each. B signals fill first, then A's ranked leaders.
2. The leaders sleeve is on only when more than 45% of liquid, business-compliant stocks are above their own 200-day average. The pivot sleeve ignores the regime.
3. Exits follow each sleeve's own rules.

C was named primary before any 2021+ number was computed. It had the widest design plateau: 48 random parameter sets, median 35% a year, worst 21%.

### Ideas tested and rejected on 2015–2020

- **Tight-base breakouts** (volatility contraction): median variant 10.6% a year, and 2% without its best five stocks.
- **Short-term mean reversion:** gains were consumed by costs.
- **Two positions instead of four or five:** no better, with more risk.
- **Smaller stocks** ($5M a day volume), a high-volatility tilt, and a revenue-growth filter: all worse.

---

## C. Scorecard

### Design window, 2015–2020 (in-sample)

| | %/day | CAGR % | $50k becomes | Max DD % | Sharpe | Calmar | Trades | Win % | PF |
|---|---|---|---|---|---|---|---|---|---|
| C Engine | 0.133 | 39.9 | 374,236 | −31.0 | 1.29 | 1.29 | 383 | 46.0 | 1.77 |
| A Leaders | 0.130 | 38.6 | 354,347 | −43.2 | 1.13 | 0.89 | 269 | 43.1 | 1.81 |
| B Pivot | 0.072 | 19.9 | 148,575 | −21.1 | 1.02 | 0.94 | 301 | 46.2 | 1.68 |

2020 alone gave Engine C +143%. Without that year its design return was about 25% a year.

### Locked test, 2021–2026

Each strategy is one continuous run; every window is rebased to $50,000. 2026 runs to 21 December.

**C Engine**

| Window | Net %/day | CAGR % | $50k becomes | Max DD % | Sharpe | Calmar | Trades | Win % | PF | CAGR at 2× cost % | CAGR ex top 5 stocks % | P&L ex top 5 trades $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021-2026 | 0.005 | 1.3 | 54,021 | −56.6 | 0.24 | 0.02 | 483 | 35.0 | 1.04 | −1.8 | −8.4 | −27,434 |
| 2022-2026 | 0.021 | 5.5 | 65,283 | −45.9 | 0.33 | 0.12 | 390 | 36.4 | 1.13 | 2.3 | −1.9 | −14,670 |
| 2024-2026 | 0.050 | 13.6 | 72,866 | −45.9 | 0.51 | 0.30 | 257 | 38.5 | 1.17 | 10.1 | 11.1 | −12,818 |
| 2021 | −0.075 | −17.3 | 41,375 | −38.5 | −0.14 | −0.45 | 93 | 29.0 | 0.83 | −20.1 | −34.6 | −38,429 |
| 2022 | −0.071 | −16.5 | 41,793 | −31.1 | −0.43 | −0.53 | 63 | 22.2 | 0.80 | −19.2 | −21.0 | −13,238 |
| 2023 | 0.028 | 7.2 | 53,593 | −19.6 | 0.38 | 0.37 | 70 | 41.4 | 1.20 | 4.2 | −15.9 | −9,909 |
| 2024 | 0.025 | 6.4 | 53,199 | −28.8 | 0.35 | 0.22 | 78 | 38.5 | 1.14 | 3.4 | 6.8 | −10,547 |
| 2025 | −0.023 | −5.5 | 47,261 | −38.9 | 0.06 | −0.14 | 89 | 37.1 | 0.70 | −8.7 | −11.5 | −17,115 |
| 2026 | 0.152 | 46.7 | 72,453 | −32.2 | 0.97 | 1.45 | 90 | 40.0 | 1.52 | 42.3 | 45.9 | −7,050 |

**A Leaders**

| Window | Net %/day | CAGR % | $50k becomes | Max DD % | Sharpe | Calmar | Trades | Win % | PF | CAGR at 2× cost % | CAGR ex top 5 stocks % | P&L ex top 5 trades $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021-2026 | 0.032 | 8.4 | 80,832 | −66.0 | 0.40 | 0.13 | 303 | 39.6 | 1.14 | 5.9 | −2.9 | −37,196 |
| 2022-2026 | 0.054 | 14.5 | 97,789 | −37.9 | 0.53 | 0.38 | 232 | 41.8 | 1.28 | 12.0 | 8.2 | −21,699 |
| 2024-2026 | 0.099 | 28.4 | 104,873 | −32.8 | 0.74 | 0.87 | 166 | 44.6 | 1.34 | 25.3 | 16.8 | −19,675 |
| 2021 | −0.076 | −17.3 | 41,330 | −52.5 | −0.04 | −0.33 | 71 | 32.4 | 0.83 | −19.9 | −43.1 | −49,219 |
| 2022 | −0.096 | −21.5 | 39,283 | −22.7 | −1.32 | −0.95 | 21 | 33.3 | 0.50 | −22.5 | −21.5 | −7,750 |
| 2023 | 0.069 | 18.8 | 59,342 | −21.5 | 0.73 | 0.88 | 45 | 35.6 | 1.14 | 16.1 | 18.8 | −9,625 |
| 2024 | 0.050 | 13.3 | 56,673 | −24.0 | 0.50 | 0.56 | 51 | 47.1 | 1.45 | 10.7 | 13.3 | −9,693 |
| 2025 | 0.143 | 43.2 | 71,399 | −29.8 | 0.98 | 1.45 | 54 | 46.3 | 1.20 | 39.7 | 33.3 | −11,172 |
| 2026 | 0.106 | 30.7 | 64,794 | −32.8 | 0.74 | 0.93 | 61 | 41.0 | 1.37 | 27.3 | 5.1 | −36,337 |

**B Pivot**

| Window | Net %/day | CAGR % | $50k becomes | Max DD % | Sharpe | Calmar | Trades | Win % | PF | CAGR at 2× cost % | CAGR ex top 5 stocks % | P&L ex top 5 trades $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021-2026 | −0.028 | −6.8 | 32,861 | −48.3 | −0.17 | −0.14 | 378 | 33.1 | 0.88 | −9.0 | −16.1 | −41,271 |
| 2022-2026 | −0.015 | −3.6 | 41,698 | −48.3 | −0.03 | −0.07 | 312 | 32.4 | 0.95 | −5.8 | −12.6 | −29,786 |
| 2024-2026 | −0.052 | −12.3 | 33,910 | −48.3 | −0.45 | −0.25 | 205 | 31.7 | 0.81 | −14.5 | −19.8 | −36,003 |
| 2021 | −0.094 | −21.2 | 39,404 | −30.2 | −0.76 | −0.70 | 66 | 36.4 | 0.59 | −23.4 | −31.2 | −21,725 |
| 2022 | −0.018 | −4.4 | 47,794 | −23.1 | −0.01 | −0.19 | 58 | 25.9 | 0.91 | −6.5 | −11.2 | −11,575 |
| 2023 | 0.101 | 28.9 | 64,320 | −15.8 | 1.42 | 1.83 | 49 | 42.9 | 1.84 | 26.6 | 11.0 | −2,324 |
| 2024 | 0.014 | 3.5 | 51,732 | −22.6 | 0.27 | 0.15 | 63 | 36.5 | 1.07 | 1.1 | −12.4 | −12,261 |
| 2025 | −0.074 | −17.0 | 41,569 | −30.9 | −0.71 | −0.55 | 75 | 30.7 | 0.76 | −19.2 | −28.0 | −21,787 |
| 2026 | −0.097 | −21.8 | 39,422 | −34.9 | −0.79 | −0.62 | 67 | 28.4 | 0.69 | −23.7 | −18.2 | −21,571 |

**Benchmarks (total return, no trading costs)**

| Window | SPUS CAGR % | SPUS max DD % | SPY CAGR % | SPY max DD % | Equal-weight halal universe CAGR % |
|---|---|---|---|---|---|
| 2021-2026 | 15.1 | −28.2 | 13.5 | −24.5 | 7.5 |
| 2022-2026 | 11.3 | −27.8 | 10.6 | −24.5 | 6.1 |
| 2024-2026 | 18.2 | −22.8 | 17.1 | −18.8 | 13.2 |
| 2021 | 35.6 | −8.2 | 28.7 | −5.1 | 14.4 |
| 2022 | −22.8 | −27.8 | −18.2 | −24.5 | −23.3 |
| 2023 | 34.5 | −10.7 | 26.4 | −10.0 | 21.5 |
| 2024 | 26.5 | −11.5 | 24.9 | −8.4 | 7.6 |
| 2025 | 19.9 | −22.8 | 17.9 | −18.8 | 12.9 |
| 2026 | 8.5 | −16.3 | 8.7 | −11.6 | 19.4 |


### Robustness, 2021–2026

| Test | Result |
|---|---|
| **Double cost** | A 5.9%, C −1.8%, B −9.0% a year |
| **Remove the best 5 stocks** | A −2.9%, C −8.4%, B −16.1% a year. All three lose money. |
| **Remove the best 5 trades** | Total P&L turns negative for all three |
| **Random stocks, same dates and holding periods** | Average net trade: A 1.40% vs 0.22% random (p = 0.04); C 0.56% vs 0.13% (p = 0.17); B −0.20% vs −0.21% (p = 0.48). Only A's selection beats chance, and weakly given three tests. |
| **Parameter plateau** | The same 48 Engine C variants: median went from +35% a year to −1.2%. The best made 11.4%. A lucky or unlucky setting does not explain the failure. |
| **Allowing for 345 trials** | Probability the design Sharpe was better than luck: C 82%, A 69%, B 59%. All are below the usual 95% bar. |
| **Uncertainty on daily return** | 90% interval: A −0.075% to +0.120%, C −0.094% to +0.097%, B −0.093% to +0.040%. No resample reached 0.30%. |
| **Entry delay** | One day later: A 17.8%, C 9.8%, B −2.9% a year. Results that move this much on a one-day shift are mostly noise. |
| **Survivorship** | Restricting to stocks still listed today lifts A from 8.4% to 18.5% a year, but barely changes C (1.3% to 0.5%) and hurts B (−6.8% to −11.9%). |
| **No halal screen** | Worse in every case: A −5.9%, C −23.8%, B −25.6% a year. The screen is not what held returns back. |
| **Turnover** | A 11.9×, B 12.4×, C 15.4× the portfolio a year |
| **Liquidity** | At $50k–$500k returns are unchanged; a typical position at $500k is about 0.1–0.16% of daily volume. The 1% cap starts to bind between $1M and $5M. |

---

## D. The winner, and where it breaks

**There is no winner to trade.** Engine C was the pre-declared choice and it failed. A Leaders did best of the three, but picking it now would be hindsight. It also trailed SPUS over the full period, and lost 66% on the way.

**What went wrong**

1. **Momentum crash.** A peaked on 16 February 2021, fell 66% by 9 May 2023, and did not recover until January 2026. C fell 57% and took until March 2026.
2. **The gap edge disappeared.** B's win rate fell from 46% to 33%, and its average trade from +2.3% to about zero. It did no better than buying random stocks on the same days.
3. **Regime filters whipsawed.** The breadth filter flipped 14 times in 2022 and 14 times in 2023, and stayed on through all of 2021 while the leaders fell.
4. **A few stocks carry everything.** The typical trade loses money. Miss one or two big winners and the year is negative.
5. **Design was flattered by 2020.** That year was unusually kind to this style.

**Where it would break live**

- **Overnight gaps through stops.** The worst single day was −15.1% for A and −13.1% for C. A stop does not cap that loss.
- **Openings.** The model assumes the opening price plus 5–10 bp. Fast, news-driven names can cost more, most of all in B.
- **Broker fees are extra.** At Abyan's rates ($0.0075 a share, $0.945 minimum) I estimate $190–$270 a year on top of the modelled costs. If the standard rate after the first month is double, that is about $385–$535. I could not confirm the later rate.
- **Compliance can change after purchase.** A stock can fail the next quarterly screen, which forces a sale on the screen's schedule and not the strategy's.
- **Behaviour.** Few people keep following rules through a five-year, 66% drawdown.

**Bottom line.** 0.30% a day is not a realistic target for halal, long-only, unlevered stocks. If you want this exposure, a low-cost halal index fund is the benchmark to beat, and none of these beat it over the full 2021–2026 period. A Leaders did beat it from 2022 on (14.5% against 11.3% a year) with a deeper drawdown, but skipping 2021, when it lost 17%, is hindsight. SPUS has its own risks: it fell 28% in 2022 and is heavy in large technology companies. If you still want to explore momentum, paper trade A unchanged for at least a year before risking money, and judge it against SPUS.

---

## E. Second question: is there a scalping or swing rule that makes 0.30% a day?

**No rule I tested does.** I searched 838 same-day and swing rule variants on 2015–2020 daily and one-minute bars, wrote down the best ones, then ran them on 2021 to March 2026. The best variant made 0.150% a day in the design years. On the unseen years the chosen rule lost 0.043% a day.

![Nine of ten rules lost money after 2021, and none came near the target. Labels are in Arabic](results/scalp/design_vs_unseen_ar.png)

### Results, net of costs

$50,000 start, 1,316 trading days, one cash account. Sale money can be reused only the next day. "Low cost" uses the best realistic spreads; "double" is twice the base cost. The 2015–20 figure for machine learning is from one seed.

| Rule | 2015–20 %/day | 2021–26 %/day | Low cost | Double cost | CAGR | Max drawdown | $50k becomes |
|---|---|---|---|---|---|---|---|
| **Swing: buy sharp dips** (main choice) | 0.128 | −0.043 | −0.030 | −0.061 | −10.3% | −60% | $28,279 |
| **Swing: market leaders** | 0.150 | −0.050 | −0.041 | −0.071 | −11.8% | −76% | $25,946 |
| **Scalp: buy deep same-day drop** | 0.058 | −0.025 | −0.004 | −0.045 | −6.0% | −52% | $36,164 |
| Swing: volatile five-day losers | 0.089 | 0.046 | 0.059 | 0.027 | 12.4% | −48% | $92,003 |
| Swing: dip bounce, 1.75% target | 0.073 | −0.005 | 0.008 | −0.019 | −1.4% | −37% | $46,571 |
| Swing: dip bounce, 3% target | 0.095 | −0.006 | 0.005 | −0.017 | −1.5% | −48% | $46,213 |
| Swing: machine learning, mean of 4 seeds | 0.096 | −0.017 | 0.006 | −0.051 | −4.1% | −45% | $40,212 |
| Scalp: buy gap down | 0.019 | −0.021 | −0.012 | −0.031 | −5.1% | −36% | $37,958 |
| Scalp: opening breakout, mid-caps | −0.038 | −0.103 | 0.008 | −0.250 | −22.8% | −78% | $12,936 |
| Scalp: published 5-minute breakout | −0.326 | −0.327 | −0.088 | −0.643 | −56.2% | −99% | $672 |
| SPUS halal index, buy and hold | | 0.053 | | | 14.3% | −28% | $100,580 |

- **The first three rows were frozen as candidates.** The first was named as the main choice before the test. The rest are the best of each other family, run for completeness, and cannot be promoted on the strength of this test.
- **The only clearly positive rule is not usable evidence.** "Volatile five-day losers" made 0.046% a day, below SPUS, with a 48% drawdown. Take away its best five days and it made −0.003%.
- **Ranges.** Resampling the main rule's daily returns 10,000 times gave a 95% range of −0.143% to +0.057% a day. No resample of any rule reached 0.30%.

### Even with hindsight

I then ran whole rule families on 2021–2026 and picked the best variant afterwards. That is cheating on purpose, to see what the ceiling was.

| Family | Variants | Share that made money | Best %/day | Best: CAGR | Best: drawdown |
|---|---|---|---|---|---|
| Swing dip buying and rebounds | 420 | 43% | 0.107 | 30.8% | −30% |
| Hold 1 to 5 momentum leaders | 256 | 20% | 0.143 | 43.5% | −84% |
| Tight-range breakout approved in your own lab | 24 | 12% | 0.008 | 2.0% | −21% |
| Opening-range breakouts | 216 | 12% | 0.013 | 3.2% | −14% |
| Passive limit-order scalps | 84 | 23% | 0.013 | 3.3% | −19% |
| Gap-down and opening rules | 90 | 3% | 0.009 | 2.4% | −7% |

Nothing reached 0.16% a day, let alone 0.30%.

### Why it fails

1. **The edge needed is too big.** A cash account can turn its money over about once a day. Netting 0.30% a day then needs roughly 0.34–0.54% before costs on every trade, every day. The best same-day rule made 0.51% per trade in the design years but had capital in use only about a quarter of the time. On unseen data it made 0.02% per trade before costs.
2. **A 0.3% target does not help.** Entering at random with a +0.3% target and a −0.3% stop won 45% of the time. After costs, breaking even needs 67%.
3. **Costs beat small moves.** The published five-minute opening-range breakout traded 11,058 times and made about nothing before costs. The account fell 98.7%, almost all of it costs.
4. **Edges fade.** Every rule that made money in 2015–2020 made less after 2021, and all but one of them lost.

**It can look like it works for a while.** The main rule averaged 0.30% a day or more in 7 of 63 months and still lost money overall. The market-leaders rule did so in 17 months and lost about half the money.

### Who does make 0.30% a day?

I found no audited, long-only, unlevered US-stock record at 0.30% a day for three years or more. Not finding one is not proof that none exists.

- **Contest winners** can borrow, short and use options. [One well-known winner](https://marketwizardstudy.com/studies/martin-luk-strategy) reported returns up to +2,115% with peak exposure of 200–350%.
- **The published breakout paper** reports 41.6% a year with [up to 4× leverage, short sales and no slippage](https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content). An [independent tick-level replication](https://zenodo.org/records/25454712) lost money every year.
- **In Taiwan,** [less than 1% of day traders](https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:1-24) were reliably profitable after costs.

### Checks and limits

- **A data error was found after the first run.** GUSH and CWEB are leveraged funds, but the SEC ticker table linked them to unrelated companies, so they passed as halal stocks. I removed them and reran the same rules. The table shows the corrected run for every rule except machine learning, which takes half an hour to run and had 19 such trades in 8,763. They gained 7.6% on average, so they did not cause its loss. The first run is in `results/scalp/locked_oos.csv`. The main rule moved from −0.038% to −0.043% a day. No rule, setting or cost was changed.
- **A second program agreed.** A separately written simulator ran the main signal at +0.088% a day in 2015–2020 and −0.025% in 2021–2026. The signal faded; it is not a coding fault.
- **It did no better than chance.** 87 of 100 random stock pickers using the same order rules matched or beat the main rule (measured on the first run).
- **Minute data ends on 31 March 2026.** Fills are inferred from one-minute bars: a buy limit counts only if the price traded through it.
- **The swing test is weaker than the same-day test.** The 2021–2026 daily prices were already used once for the first report. The minute bars were not.
- **This is not proof that no such method exists.** It covers rules that can be written down and tested on price, volume and company data. It does not cover news reading, order-book data or personal judgement.

**Reproduce.** `python3 scalp/locked.py oosfix STACK F12 S1 …`, then `… oosfix table`, `scalp/hindsight.py FAMILY` and `scalp/after.py`. The frozen rules are in `FROZEN_INTRADAY.json`. Every unseen-data run is logged in `results/scalp/oos_log.csv`.

---

## F. Third search: smaller companies, insiders, earnings nights, machine learning

**One method passed 0.30% a day in the years I searched. It then lost 78% of the account on the years I had locked away.** Eight new families were searched on 2015–2020, 14,523 variants in all. The best stock rules were re-coded by separate reviewers, and three were combined in one cash account. That account made 0.336% a day after costs. On 2021 to March 2026 the same code lost 0.114% a day and turned $50,000 into $11,177.

![The combined method grew $50,000 to $7.95M in 2015–2020 and shrank it to $11,177 in 2021–2026. Labels are in Arabic](results/deep/book_ar.png)

### What was frozen before the test

The rules, sizes and code were pushed in commit `5e2fc32` before any of them read a 2021+ price, filing or insider row.

- **Earnings nights.** Buy at 15:50 before an after-close release in names that tend to jump on results, and sell at the next open.
- **Crash dips.** In volatile names that have already fallen hard, buy when the price is 10% below the previous close. Sell at +20% or after about a month.
- **New-high breakouts.** Buy volatile names up 8–10% on the day and above every earlier close. Hold ten sessions.

The main account trades all three. A second adds purchases that follow company insiders. A third swaps in a machine-learning version of the earnings rule.

### Results, net of costs

$50,000 start, 1,316 trading days. Sale money can be reused only the next day. Costs are charged on the real order size.

| | 2015–20 %/day | 2021–26 %/day | Double cost | CAGR | Max drawdown | $50k becomes |
|---|---|---|---|---|---|---|
| **Main account: all three rules** | 0.336 | −0.114 | −0.204 | −24.9% | −87% | $11,177 |
| Second account: adds insiders | 0.336 | −0.202 | −0.222 | −39.9% | −95% | $3,493 |
| Third account: machine-learning earnings | 0.325 | −0.147 | −0.224 | −30.9% | −93% | $7,235 |
| SPUS halal index, buy and hold | | 0.053 | | 14.3% | −28% | $100,580 |

Each rule alone, shown only to explain the result:

| | 2015–20 %/day | 2021–26 %/day | Before costs, per trade: 2015–20 | 2021–26 | Max drawdown 2021–26 |
|---|---|---|---|---|---|
| Earnings nights, machine learning | 0.211 | 0.064 | 1.26% | 0.67% | −46% |
| Earnings nights, simple score | 0.156 | 0.047 | 1.12% | 0.40% | −50% |
| Insiders' purchases | 0.163 | −0.055 | 18.6% | 1.8% | −70% |
| Crash dips | 0.188 | −0.069 | 7.9% | 0.8% | −85% |
| New-high breakouts | 0.172 | −0.181 | 6.0% | −2.5% | −94% |

- **The earnings nights kept part of their edge.** They made about what SPUS made, with a deeper drawdown, and at double cost they made nothing.
- **Range.** Resampling the main account's daily returns 10,000 times gave a 95% range of −0.275% to +0.055% a day. No resample reached 0.30%.
- **It can look like it works.** The main account averaged 0.30% a day or more in 17 of 63 months.

### Even with hindsight

I then picked mixes, sizes and slot counts after seeing 2021–2026, to find the ceiling. The best was 0.085% a day with a 40% drawdown. Only 2 of the 23 mixes of these rules made money.

### Outside the stock-only mandate: Bitcoin and Ethereum

One spot rule was frozen as a separate line. It buys BTC and ETH on a breakout and holds while the price is above the 20-day average. It made 0.271% a day in 2018–2020 and 0.057% in 2021 to November 2026, with a 56% drawdown. Holding BTC made 0.049% and ETH 0.055%.

### Why a good backtest failed

Checks on the design years did not reveal it: 60 random nearby settings made 0.19–0.32% a day, and doubling the costs still left 0.266%. All of those checks reuse the same six years. They cannot show whether the market will keep behaving that way.

### Checks and limits

- **It is not a coding fault.** The same code on the same data files gives 0.337% a day for 2015–2020. The account simulator matches a second, separately written version to nine digits.
- **Traded names were audited.** I found no fund, no wrong company link among the largest winners and losers, and no missed split while holding. One betting company, Elys Game Technology, passed the halal screen and was bought once by the insider rule. It lost 23% and is not in the main account.
- **Two guards changed after the freeze.** One now drops filings dated after 31 March 2026 where it used to stop with an error. The other raised a limit on the length of the crypto test. No trading rule changed.
- **These years are not fully fresh.** Their prices were used in the two earlier tests, though never by these rules.
- **The earnings rule uses the actual release date.** Live trading would need a calendar of announced dates.

**Reproduce.** `python3 deep/book.py trades`, then with `DEEP_MODE=oos`: `deep/kit.py build oos`, `deep/insider.py oos`, `deep/filings_earnings.py get`, `deep/oos_run.py build`, `deep/oos_run.py run`, `deep/hindsight.py`. The frozen rules are in `FROZEN_DEEP.json`. Every variant tried is in `results/deep/`.

---

## G. Fourth search: a different way of looking

**The target was missed again, but one rule kept most of its edge.** It buys one stock at 15:50 and sells it at the next open. On the years I had locked away it made 0.12% a day after costs, against 0.05% for holding SPUS. That is 40% of the target. The gain came from five stocks: without them the rule lost money.

![What each plan made a day in the years it was chosen on, and on 2021–2026. Labels are in Arabic](results/deep/fourth_ar.png)

### What changed in the method

The third search failed because its rules only suited 2015–2020. This time a rule had to work with one set of parameters in two separate periods, 2005–2013 and 2015–2020, and was ranked by the worse of the two. That needed a new price panel for 2003–2013: 6,532 stocks, of which 3,524 later disappeared.

About 1,250 variants were tried in five families: earnings reactions, trend leaders, machine learning, tiny companies and calendar effects. I also tried using the same money twice a day, once overnight and once during the session. A separate reviewer re-coded the five leading rules and found no look-ahead.

### The locked test, 2021 to March 2026

The rules were pushed in commit `fd175f6` before they read any price after 2020. They were run once. $50,000 start.

| | Chosen on: 2005–13 / 2015–20 | 2021–26 %/day | Double cost | Max drawdown | $50k becomes |
|---|---|---|---|---|---|
| **A. Night and day with the same money** (primary) | 0.189 / 0.237 | 0.056 | −0.133 | −73% | $104,072 |
| **B. Night and day in a cash account** | 0.172 / 0.152 | 0.035 | −0.061 | −65% | $78,999 |
| **C. Half earnings gaps held, half night** | 0.150 / 0.155 | 0.083 | 0.028 | −34% | $149,399 |
| Night rule alone | 0.152 / 0.146 | 0.120 | 0.040 | −46% | $241,889 |
| Earnings gaps held up to 40 days, alone | 0.138 / 0.153 | 0.035 | 0.007 | −39% | $79,229 |
| Earnings gaps sold the same day, alone | 0.117 / 0.122 | −0.067 | −0.128 | −76% | $20,781 |
| SPUS, buy and hold | | 0.053 | | −28% | $100,580 |

### The night rule: real, but fragile

Eight models learn each year from all earlier data. At 15:50 the rule buys the one liquid halal stock whose expected overnight gain most exceeds its trading cost, and sells at the opening auction.

- **The edge is measurable.** Over 1,161 nights the pick beat the average liquid halal stock by 0.23% a night (t = 3.2). It was ahead in every year except 2021.
- **It leans on a few names.** NVDA, LITE, SNDK, CRWV and MRVL made the profit. Without the best five stocks it lost 0.018% a day.
- **It leans on early 2026.** Without those three months it made 0.089% a day.
- **It needs exact fills.** Selling at 09:35 instead of the opening auction cuts it to 0.053%, the same as SPUS.
- **Range.** Resampling gives a 90% range of 0.006% to 0.230% a day. Only 0.3% of the resamples reached 0.30%.
- **Settlement.** It spends each morning's sale money the same afternoon. Whether a cash account allows that every day is a question for the broker.

I name this rule after seeing the locked result. The plan named primary beforehand was A. It made about what SPUS made, with a 73% drawdown.

### The third search's rules on two more unseen periods

The rules from section F were run unchanged on years nobody had tuned them to.

| %/day after costs | 2005–2013 | April to December 21, 2026 |
|---|---|---|
| Earnings nights and crash dips together | −0.001 (with breakouts) | −0.393 |
| Earnings nights, simple score | −0.002 | 0.030 |
| Earnings nights, machine learning | 0.011 | −0.156 |
| Crash dips | −0.066 | −0.479 |
| SPY, buy and hold, price only | 0.015 | 0.069 |
| SPUS, buy and hold | not launched yet | 0.074 |

**Crypto, outside the stock-only mandate.** A spot rule across all coins made 0.314% a day in 2018–2020. It then made 0.057% in 2021 to November 2026, with a 63% drawdown.

### Is 0.30% a day possible at all?

I found no checked record of anyone, with or without borrowing, holding 0.30% a day for five years.

| Record | A year | A day |
|---|---|---|
| Target | 113% | 0.300% |
| Sean Ryan, US Investing Championship, seven years, borrowing and shorting allowed, not audited | about 81% | 0.235% |
| Firsthand Technology Value Fund 1995–1999, long only, then −18% a year for five years | 58% | 0.18% |
| Medallion fund, net, with heavy borrowing | about 39% | 0.13% |
| Best long-only funds over ten years or more | 28–29% | 0.10% |

Making $150 a day at SPUS's pace of 0.053% takes about $283,000 of capital. With $50,000, the same pace is about $26 a day.

### Checks and limits

- **These years are not fully fresh.** Their prices were used in three earlier tests, though never by these rules.
- **The halal screen for 2005–2013 covers business type only.** Debt and cash ratios are not available that far back. The later years use the full screen.
- **Two traded names fail today's screen.** Abyan now rates SMCI and VST not halal. Both were inside the limits on the dates they were traded. I could not check CRWV, LITE or SNDK there.
- **April to December 2026 has daily prices only.** The night rule needs intraday prices, so it could not be tested there.

**Reproduce.** `deep/old_panel.py` builds 2003–2013, `deep/two_*.py` hold the families, `deep/stack.py` the shared account, `deep/lock4.py run` the locked test and `deep/lock4_after.py` the checks on it. The frozen rules are in `FROZEN_FOURTH.json`.

---

## H. Fifth search: one account that mixes every style, against 10% a month

**The 10% a month target was missed by a wide margin.** The hybrid averaged 1.8% a month after costs over 132 months its rules were not tuned on. SPY averaged 0.6% over the same months. Doubling the assumed trading costs cuts the hybrid to 0.3% a month, and removing its five best stocks in each period cuts it to 0.2%. I would not trade it with the $50,000.

![Average month of the hybrid and of SPY in the two periods it was built on and the three it was not, against the 10% target. Labels are in Arabic](results/hybrid/hybrid_ar.png)

### What was built

One plain cash account: long only, no borrowing, no options, no interest on idle money. Money from a sale cannot fund another same-day round trip until it settles the next day. No order is larger than 1% of a stock's daily dollar volume, and no purchase takes a stock above half the account. In 2021–2026 one stock was about half the account on at least a quarter of all nights.

| Style | Rule |
|---|---|
| Scalping | After a weak open, five hard-hit large names from 09:35 to 10:30. After a strong open, five active names from 15:30 to the close |
| Day trading | Results-day gaps near the 52-week high, plus two model picks, from 09:35 to 15:50 |
| Swing | Large results gaps near the high, held up to 40 sessions with a trailing stop |
| Results burst | The morning's largest results gap, 09:35 to 15:30 the next day |
| Overnight | One model pick bought at the close and sold at the next open |
| Momentum | Five leading stocks in leading groups. Buys only while SPY is above its 200-day average |
| Long-term | Twelve of the most traded halal companies that beat SPY over the past year, reviewed twice a year |

**How money moves between them.** Each month the account compares 210 ways of splitting the money and leans towards those that have grown most so far. Money idle in the evening goes to the overnight style. I also tried moving money by market conditions such as trend and volatility. That raised the average month in the design years only by putting most of the money in one stock. With the half-account limit it did worse than the simple method, so it was dropped. Market conditions still decide some trades: momentum waits for SPY to be above its 200-day average, the careful overnight version waits until most stocks are rising, and scalping needs an unusually weak or strong open.

### The locked test

The rules were chosen on 2005–2013 and 2015–2020 and pushed in commit `831f4cd`. Each other period was then run once. $50,000 start in each.

| Average month, net of costs | Built on: 2005–13 / 2015–20 | 1998–2002 | 2021–Mar 2026 | Apr–Dec 2026 | All months not tuned on |
|---|---|---|---|---|---|
| **Hybrid** (primary) | 3.6% / 4.1% | 1.3% | 2.2% | 2.4% | **1.8%** |
| Hybrid, careful overnight | 3.0% / 3.5% | 1.0% | 1.9% | 1.8% | 1.5% |
| Four styles, fixed quarters | 3.0% / 2.8% | 1.0% | 0.0% | 0.1% | 0.5% |
| Equal split of all styles | 3.3% / 3.2% | 0.6% | 0.9% | 1.4% | 0.8% |
| SPUS, buy and hold | launched Dec 2019 | not launched yet | 1.2% | 1.7% | |
| SPY, buy and hold | 0.4% / 1.1% | 0.0% | 1.1% | 1.6% | 0.6% |

| Primary hybrid | 1998–2002 | 2021–Mar 2026 | Apr–Dec 2026 |
|---|---|---|---|
| $50k becomes | $97,599 | $155,937 | $60,595 |
| The index fund | $45,507 (SPY) | $100,580 (SPUS) | $57,642 (SPUS) |
| Max drawdown | −45% | −53% | −24% |
| Average month at double cost | 0.4% | 0.1% | 1.3% |
| Average month, trading one step later | 0.9% | 0.9% | not comparable |
| Average month without its best five stocks | 0.5% | 0.1% | −1.5% |

SPY is shown without dividends in 2005–2013 and 1998–2002, which understates it by roughly 0.1–0.2% a month there. In April to December 2026 the delay test moved only the 09:35 purchases, not the overnight trades that made most of the profit.

- **Range.** Resampling the 132 months gives a 95% range of 0.3% to 3.3% a month. None of 10,000 resamples averaged 10%.
- **It can look like it works.** 13% of the months made 10% or more, and 42% lost money. The twelve months to August 2026 averaged 10.3%. No calendar year averaged more than 4.6% a month.
- **Before the test I expected about 1.5% a month, between 0 and 3%.** That estimate is in the frozen file.
- **The 1998–2002 figure is not a history anyone could have traded.** Its models learned from 2003–2020, so it tests whether the patterns carry over to another era. I named it the main version before the test.
- **A version that learned only from earlier years did better.** It averaged 4.7% a month in 1999–2002, still under half the target, and 0.5% at double cost. All of the gain came in 1999 and 2000. It then lost 28% in 2001 and 39% in 2002. Using it instead would lift the overall average to 3.2% a month.

### Which styles held up

| Average month alone, net | Built on: 2005–13 / 2015–20 | 1998–2002 | 2021–Mar 2026 | Apr–Dec 2026 |
|---|---|---|---|---|
| Results burst | 2.1% / 3.2% | could not trade | 3.7% | could not trade |
| Long-term | 1.0% / 1.9% | 0.9% | 1.9% | 4.9% |
| Overnight | 3.3% / 2.6% | 3.1% | 1.5% | 3.1% |
| Swing | 3.1% / 3.2% | could not trade | 0.8% | 3.6% |
| Momentum | 3.1% / 3.0% | 0.3% | 0.1% | −2.5% |
| Scalping | 0.3% / 0.7% | 1.6% | 0.1% | −0.1% |
| Day trading | 2.6% / 3.0% | 1.1% | −0.5% | −1.2% |

- **In practice it was not a mix in 2021–2026.** Results bursts and overnight trades made all of the profit up to March 2026. The hybrid never placed a scalping or long-term trade, because their shares of about 1% and 3% fell under the $500 minimum order.
- **Scalping has made almost nothing since 2005.** It earned 1.6% a month in 1998–2002, when daily swings were large.
- **Day trading lost money after 2020.** Momentum averaged 0.1% a month in 2021–March 2026 but ended with less than it started, after an 80% drawdown.
- **Results bursts did best in 2021–2026,** with a 46% drawdown. One trade in AAOI gained 44% and made two fifths of the profit this style added.
- **The long-term style is a basket of large technology names.** It rose and fell with them, and was down 78% at the worst in 1998–2002.

### Why 10% a month is out of reach here

10% a month compounds to 214% a year. The hybrid's return was 0.8 times its risk (Sharpe ratio). At that ratio, even unlimited borrowing at the ideal size could compound at only about 38% a year, near 2.7% a month. Reaching 10% needs a ratio of at least 1.5, kept up in years nobody has seen.

The search logged 3,228 variants on the design years. With the most generous cost assumption, the best averaged 5.3% a month in its weaker period.

### Checks and limits

- **Look-ahead.** A separate reviewer re-derived most styles on the design years and re-ran them on data cut off at chosen dates. The timing faults it found in the account were fixed before the freeze. The final scalping rule and the 09:35 results gaps were covered only by my own cut-off tests. The reviewer's account simulator, run on the locked trades, ends within 4% of mine in every period.
- **Halal status is my screen, not a ruling.** Every 2021–2026 purchase passed it at the previous close. Abyan's current ratings disagree on 9 of the 24 stocks that made the most money: PL, CRWV, AXTI, FROG, ACMR, GWRE, ITRI and REAL are rated not halal, and LASR doubtful. Leaving those out, with SMCI and VST, cuts 2021–2026 from 2.2% to 1.0% a month, below SPUS at 1.3%. This check is harsh, because I looked up mostly winners.
- **1998–2002 is a partial test.** There is no results calendar that far back. The swing and burst styles could not trade, and day trading ran only on its model picks. Debt ratios do not exist either, so only the business screen applies.
- **April to December 2026 is short and partial.** The account still set aside about 60% of its money for the burst style, which could not trade. That money went to the overnight style at night, which made 80% of the profit. Without that allocation the average is 2.8% a month. Before October, 09:35 prices are estimated from the opening price.
- **2021–2026 is not fully fresh.** Earlier tests used these years, and close versions of the overnight, swing and day-trading styles had already been scored on 2021–March 2026. I knew roughly how they did when I built the hybrid. The frozen file calls April–December 2026 "never touched", which is wrong: sections A to D and part of G had used it. Only 1998–2002 had never been opened.
- **Survivorship.** Prices include companies that later disappeared. From April 2026 they are closed at their last price, and 30% below it if they had already collapsed. Many of them lack intraday prices in those months, so the overnight style could rarely pick them. Companies listed after March 2026 are missing.
- **Settlement is today's.** I assume next-day settlement in every year. Until May 2024 it took two or three days, so a cash account could not have reused money this fast.
- **Dividends on individual stocks are ignored,** and purification is not modelled.

**Reproduce.** `hybrid/panel.py` loads the data, `hybrid/s_*.py` hold the styles and the allocator, `hybrid/account.py` the cash account, `hybrid/lock_hybrid.py ERA` the locked test and `hybrid/lock_after.py` the checks on it. The frozen rules are in `FROZEN_HYBRID.json`; every logged variant is in `results/hybrid/`.

---

## Method and limits

**Data.** Minute bars for 2013-10 to 2026-03 including delisted stocks, rolled up to daily; Yahoo daily prices after that; SEC filings by acceptance time for the halal ratios. The panel has 3,326 sessions and 6,106 securities. Prices matched Yahoo closely: median daily difference 0.0 bp across 1,759 names. A check of 997 out-of-sample trades against Yahoo found two that differed by more than 2%, both reused tickers.

**Halal screen.** Debt ≤ 30% of market cap, cash plus interest-bearing securities ≤ 30% of market cap, interest income ≤ 5% of revenue, plus business exclusions by industry code and a named list. I spot-checked names against Abyan's Sharia status.

**The test was run twice, and both are logged** in `results/oos_runs.log`.

| 2021–2026 CAGR | A | B | C |
|---|---|---|---|
| Run 1 | 13.1% | −7.5% | −0.4% |
| Run 2 (reported above) | 8.4% | −6.8% | 1.3% |

After run 1, I found stocks that should not have passed the screen, such as Sezzle and GameStop, and a bank linked to the wrong company. Run 2 fixes only that. The trading rules in `FROZEN.json` never changed. The verdict is the same in both.

**Known limits**

- **The screen is not a fatwa.** It uses industry codes and judgement. Some exclusions rely on today's status and are applied to the whole history. MVIS and AXTI, two of A's five best stocks, passed my screen when traded but are rated not halal by Abyan today.
- **Prices from April 2026 cover surviving stocks only.** Results to March 2026: A 11.2%, B −3.3%, C 0.8%, SPUS 14.3% a year.
- **Dividends on individual stocks are ignored,** while SPUS and SPY include them. This slightly understates the strategies. Purification is not modelled.
- **The test is not perfectly blind.** I had general knowledge of how markets behaved after 2020 when choosing which ideas to test.
- **The minute-bar archive has no stated licence.** It was used for private research and is not included here. Confirm with a paid source such as Norgate before relying on any figure.

**Reproduce.** Run `01`–`05` to build the data, `evaluate.py "note"` for the scorecard, `robustness.py PART` for each check, `diagnose.py` for the failure analysis and `figures.py` for the chart. `test_engine.py` holds 9 tests, including a look-ahead check; all pass. Every trade is in `results/trades_*.csv`.
