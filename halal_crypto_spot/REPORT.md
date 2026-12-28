# Halal spot-only crypto: can it make 0.30% per day?

**No. The best rule that held up made about 0.04–0.05% per day out of sample, and a one-line BTC trend rule earned more, with twice the drawdown.**
Test period 1 Jan 2021 to 20 Dec 2026, net of costs, long-only spot, cash earning zero.

Scalping on 1-minute bars was tested separately and also misses the target: see [SCALPING_REPORT.md](SCALPING_REPORT.md) (Arabic).

A later Bitcoin-only study, including 2012–2016 prices, misses it as well: see [btc/REPORT_BTC.md](btc/REPORT_BTC.md) (Arabic). So does a 30-method Bitcoin system with self-learning allocators (0.036% per day in 2022–2026): see [brain/REPORT_BRAIN.md](brain/REPORT_BRAIN.md) (Arabic). The latest attempt, a Bitcoin system with a different play for each of seven market phases (snowball, scalps, crash buying), made about zero in 2022–2026: see [allweather/REPORT_ALLWEATHER.md](allweather/REPORT_ALLWEATHER.md) (Arabic).

Two routes outside price-only crypto rules, exchange-listing news and the Saudi stock market, miss it too: see [../halal_hunt/REPORT.md](../halal_hunt/REPORT.md) (Arabic).

![Equity](results/oos/equity.png)

## 1. Reality check

- **0.30% per day turns $50,000 into $34 million in the six test years.** The strategies here ended between $148,000 and $320,000. BTC buy-and-hold ended at $80,000.
- **The maths rules it out without leverage.** 0.30% per day is 109% log growth a year. At 60% volatility that needs a net Sharpe ratio of about 2.1. The best full-period out-of-sample Sharpe here was 0.99.
- **A realistic ceiling is about 0.07–0.10% per day**, with drawdowns around 50% or worse. Growth cannot exceed Sharpe² ÷ 2, so a Sharpe of 0.8–1.0 caps out at 0.09–0.14% per day at a position size nobody could sit through; half that size gives roughly 0.07–0.10%.
- **For planning, use 0.03–0.05% per day (12–20% a year)** with a 25–30% drawdown. The 95% range for the winner still includes zero.
- **0.30% per day did happen, in 2021 only.** S1 made 0.50% per day and S2 made 0.41% that year. Since then S1 is roughly flat and S2 has lost money.

## 2. The three frozen architectures

All three were designed on 2017–2020 data only and pushed in commit `5a326cd` before any 2021+ result existed.

**Shared rules**

| Item | Rule |
|---|---|
| Timing | Decide at the daily close (UTC). Trade at the next daily open. |
| Cost | 0.15% per side; stress test at 0.30% |
| Trade filter | Adjust a holding only when it is off target by more than 5% of equity. Full exits always trade. |
| Eligible coin | On the halal allow-list, at least 200 daily bars of history, 30-day median volume above $2M |
| Trend score of a coin | Average of five on/off switches, one per n in 10, 20, 30, 60, 90. A switch turns on when the close is the highest close in n days, and off when it is the lowest close in n/2 days. |
| Market regime **G** | BTC's own trend score: 0, 0.2, 0.4, 0.6, 0.8 or 1 |
| Bear-rally cap | Halve every position while BTC is below its 200-day average |
| Cooldown | None in any strategy. A 10-day cooldown reduced returns in-sample. |
| Top-lock | S1 only (step 5). S2 and S3 exit on trend score alone. |

**S1 Regime Rotator (cash, BTC or altseason leaders)**

1. Altseason share A = average of two yes/no tests: more than 50% of eligible alts are above their own 50-day average *priced in BTC*; ETH/BTC is above its 50-day average. A is 0, 0.5 or 1.
2. Rank eligible alts by average percentile of 7, 14, 28, 56 and 90-day return. A candidate must also be in the top 30 by volume, up over 28 days, and above its 50-day average against BTC.
3. Hold up to 4 alts, each at A ÷ 4. Fill an empty slot only with a coin ranked 1–4. Keep one until it falls below rank 10, fails a candidate test, or A or G reaches 0.
4. Everything not in alts goes to BTC. Multiply all weights by G, then apply the bear cap.
5. Top-lock: once a coin closes above 2.5× its 50-day average, sell it on a close 20% below its highest close since entry.

**S2 Trend Leaders (volatility-sized breakouts)**

1. Pool: the top 30 eligible coins by volume, BTC included. Alts must be above their 50-day average against BTC.
2. Rank by trend score, then by 28-day return. Hold up to 5, filling an empty slot only with a coin ranked 1–5. Drop a coin when its score hits 0 or its rank passes 10.
3. Weight = trend score × 50% ÷ the coin's 20-day annualised volatility, capped at 34% per coin and 100% in total.
4. Multiply by G, then apply the bear cap.

**S3 Majors Core (BTC and ETH only)**

1. BTC weight = G × min(1, 80% ÷ BTC's 20-day annualised volatility).
2. If ETH/BTC is above its 50-day average, ETH's own trend score is above 0 and G is above 0: halve the BTC weight, and hold ETH at 0.5 × ETH trend score × min(1, 80% ÷ ETH volatility).
3. Apply the bear cap. The rest stays in cash.

**Ideas that failed in-sample and were dropped:** volume-surge filters, new-high-against-BTC filters, crash-washout and deep-Mayer buying (only 1–4 BTC trades in four years, too few to prove anything), 4-hour bars (tested on BTC and ETH; no better than daily after 0.20% costs), ATR trailing stops (no consistent benefit), and holding a single coin. The top-lock barely mattered, in-sample or out.

## 3. Scorecard (out of sample)

**2021–2026**

| Strategy | Net/day (geo) | Net/day (avg) | CAGR | $50k becomes | Max DD | Sharpe | Calmar | Trades | Win | 2× cost net/day | Ex-top-3 alts net/day |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| S3 Majors Core | +0.050% | +0.060% | +19.9% | $147,904 | -28.2% | 0.79 | 0.71 | 110 | 27% | +0.041% | +0.040% |
| S1 Regime Rotator | +0.085% | +0.106% | +36.4% | $319,640 | -47.8% | 0.99 | 0.76 | 546 | 34% | +0.072% | +0.067% |
| S2 Trend Leaders | +0.066% | +0.095% | +27.0% | $208,663 | -63.4% | 0.75 | 0.43 | 797 | 30% | +0.052% | +0.045% |
| BTC > SMA50 | +0.078% | +0.098% | +32.8% | $272,099 | -58.5% | 0.93 | 0.56 | 60 | 25% | +0.069% | – |
| BTC Buy & Hold | +0.022% | +0.066% | +8.2% | $80,165 | -76.6% | 0.42 | 0.11 | 1 | 100% | +0.022% | – |

**2022–2026**

| Strategy | Net/day (geo) | Net/day (avg) | CAGR | $50k becomes | Max DD | Sharpe | Calmar | Trades | Win | 2× cost net/day | Ex-top-3 alts net/day |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| S3 Majors Core | +0.036% | +0.043% | +13.8% | $95,275 | -22.6% | 0.67 | 0.61 | 89 | 27% | +0.027% | +0.036% |
| S1 Regime Rotator | +0.002% | +0.016% | +0.8% | $52,078 | -47.8% | 0.18 | 0.02 | 452 | 35% | -0.010% | +0.019% |
| S2 Trend Leaders | -0.003% | +0.021% | -1.2% | $47,129 | -63.4% | 0.18 | -0.02 | 648 | 28% | -0.016% | -0.026% |
| BTC > SMA50 | +0.049% | +0.063% | +19.5% | $121,270 | -51.2% | 0.71 | 0.38 | 51 | 24% | +0.040% | – |
| BTC Buy & Hold | +0.000% | +0.036% | +0.1% | $50,245 | -66.9% | 0.26 | 0.00 | 1 | 100% | +0.000% | – |

**2024–2026**

| Strategy | Net/day (geo) | Net/day (avg) | CAGR | $50k becomes | Max DD | Sharpe | Calmar | Trades | Win | 2× cost net/day | Ex-top-3 alts net/day |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| S3 Majors Core | +0.045% | +0.054% | +18.0% | $81,839 | -22.6% | 0.80 | 0.80 | 46 | 35% | +0.038% | +0.035% |
| S1 Regime Rotator | -0.015% | +0.000% | -5.2% | $42,695 | -47.8% | 0.00 | -0.11 | 267 | 33% | -0.027% | +0.011% |
| S2 Trend Leaders | -0.033% | -0.009% | -11.3% | $35,056 | -63.4% | -0.07 | -0.18 | 388 | 29% | -0.045% | -0.048% |
| BTC > SMA50 | +0.067% | +0.081% | +27.5% | $102,916 | -26.8% | 0.91 | 1.03 | 34 | 26% | +0.057% | – |
| BTC Buy & Hold | +0.009% | +0.041% | +3.2% | $54,918 | -65.4% | 0.31 | 0.05 | 1 | 100% | +0.009% | – |

"Net/day (geo)" is the compounding rate and is the one to compare with 0.30%. For S3 the only alt is ETH, so its ex-top-3 test is BTC alone.

![By year](results/oos/by_year.png)

### Year by year (2026 runs to 20 Dec)

| Strategy | Row | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|--:|--:|--:|--:|--:|--:|
| S3 Majors Core | Net/day | +0.121% | -0.040% | +0.082% | +0.122% | +0.011% | +0.001% |
|  | Return | +55% | -14% | +35% | +56% | +4% | +0% |
|  | Max DD | -17% | -14% | -16% | -21% | -18% | -8% |
|  | Sharpe | 1.23 | -1.55 | 1.15 | 1.51 | 0.30 | 0.10 |
|  | 2× cost | +0.110% | -0.043% | +0.067% | +0.111% | +0.004% | -0.003% |
|  | Ex-top-3 | +0.059% | -0.047% | +0.124% | +0.137% | -0.034% | +0.001% |
| S1 Regime Rotator | Net/day | +0.498% | -0.060% | +0.114% | +0.079% | -0.063% | -0.061% |
|  | Return | +514% | -20% | +52% | +34% | -21% | -20% |
|  | Max DD | -22% | -22% | -29% | -37% | -26% | -20% |
|  | Sharpe | 3.18 | -1.74 | 1.22 | 0.89 | -0.61 | -0.95 |
|  | 2× cost | +0.481% | -0.064% | +0.094% | +0.062% | -0.075% | -0.070% |
|  | Ex-top-3 | +0.305% | -0.049% | +0.108% | +0.103% | -0.045% | -0.025% |
| S2 Trend Leaders | Net/day | +0.408% | -0.056% | +0.137% | +0.101% | -0.158% | -0.042% |
|  | Return | +343% | -18% | +65% | +45% | -44% | -14% |
|  | Max DD | -23% | -22% | -59% | -54% | -47% | -18% |
|  | Sharpe | 2.68 | -1.54 | 1.15 | 0.93 | -1.39 | -0.47 |
|  | 2× cost | +0.390% | -0.059% | +0.116% | +0.086% | -0.169% | -0.053% |
|  | Ex-top-3 | +0.398% | -0.061% | +0.078% | +0.020% | -0.166% | +0.002% |
| BTC > SMA50 | Net/day | +0.222% | -0.193% | +0.238% | +0.154% | +0.008% | +0.036% |
|  | Return | +124% | -51% | +138% | +76% | +3% | +14% |
|  | Max DD | -25% | -51% | -11% | -27% | -16% | -18% |
|  | Sharpe | 1.64 | -2.30 | 2.53 | 1.52 | 0.25 | 0.64 |
|  | 2× cost | +0.214% | -0.202% | +0.233% | +0.146% | -0.002% | +0.028% |
| BTC Buy & Hold | Net/day | +0.128% | -0.281% | +0.257% | +0.217% | -0.018% | -0.179% |
|  | Return | +60% | -64% | +156% | +121% | -6% | -47% |
|  | Max DD | -53% | -67% | -20% | -26% | -32% | -56% |
|  | Sharpe | 0.98 | -1.29 | 2.35 | 1.76 | 0.05 | -1.08 |
|  | 2× cost | +0.128% | -0.281% | +0.257% | +0.217% | -0.018% | -0.179% |

### Where the money sat

| Strategy (cash / BTC / alts, % of capital) | 2021–2026 | 2022–2026 | 2024–2026 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| S3 Majors Core | 65/26/8 | 67/26/7 | 65/26/9 | 58/28/14 | 91/6/3 | 48/47/5 | 54/38/9 | 64/25/11 | 78/14/8 |
| S1 Regime Rotator | 65/20/15 | 67/21/12 | 66/21/13 | 56/16/28 | 91/4/5 | 48/37/16 | 55/31/14 | 65/21/14 | 78/10/12 |
| S2 Trend Leaders | 66/4/30 | 68/4/28 | 66/4/29 | 56/3/40 | 91/1/8 | 48/6/45 | 55/4/41 | 66/6/27 | 78/2/20 |

### Robustness

| Test | S3 Majors Core | S1 Regime Rotator | S2 Trend Leaders |
|---|---|---|---|
| Plateau 2021–2026: net/day min / median / max | 0.040 / 0.050 / 0.057 | 0.058 / 0.081 / 0.119 | 0.051 / 0.064 / 0.126 |
| Plateau 2022–2026: net/day min / median / max | 0.027 / 0.034 / 0.043 | -0.014 / 0.005 / 0.031 | -0.024 / -0.002 / 0.021 |
| Plateau 2024–2026: net/day min / median / max | 0.035 / 0.043 / 0.052 | -0.030 / -0.013 / 0.012 | -0.063 / -0.035 / -0.015 |
| Plateau 2021–2026: neighbours profitable | 15 of 15 | 20 of 20 | 20 of 20 |
| Plateau 2022–2026: neighbours profitable | 15 of 15 | 17 of 20 | 7 of 20 |
| Plateau 2024–2026: neighbours profitable | 15 of 15 | 6 of 20 | 0 of 20 |
| Beats random timing, 2021–2026 | 98% of runs | 100% of runs | 99% of runs |
| Beats random timing, 2022–2026 | 98% of runs | 92% of runs | 94% of runs |
| Beats random timing, 2024–2026 | 98% of runs | 67% of runs | 70% of runs |
| Beats random selection, 2021–2026 | n/a | 97% of runs | 93% of runs |
| Beats random selection, 2022–2026 | n/a | 12% of runs | 82% of runs |
| Beats random selection, 2024–2026 | n/a | 7% of runs | 80% of runs |
| 95% bootstrap range, 2021–2026 | -0.009% to +0.113% | -0.020% to +0.210% | -0.050% to +0.190% |
| 95% bootstrap range, 2022–2026 | -0.021% to +0.100% | -0.070% to +0.085% | -0.110% to +0.116% |
| 95% bootstrap range, 2024–2026 | -0.037% to +0.137% | -0.107% to +0.094% | -0.168% to +0.128% |
| Chance true rate ≥0.30%/day (bootstrap, 2021–2026) | 0.0% | 0.1% | 0.0% |
| P(Sharpe > 0) / deflated for all in-sample trials | 0.97 / 0.27 | 0.99 / 0.45 | 0.97 / 0.24 |
| Worst single day | -11.3% (2021-09-07) | -15.5% (2024-12-09) | -18.9% (2025-10-10) |
| Top-3 alts removed | ETH | XRP, FTM, SOL | FET, XRP, FTM |

- **Coin picking stopped working.** After 2021, S1's momentum ranking did worse than picking eligible coins at random in 88% of simulations.
- **It isn't one lucky coin.** Removing the top three alts trims S1's full-period result from 0.085% to 0.067% per day. The real dependence is on one *year*, 2021.
- **Weekday luck is large.** In-sample, the same weekly momentum rule made between 0.02% and 0.23% per day in 2018–2020 depending only on which weekday it traded. Treat any single weekly-rebalance backtest with suspicion.

### Liquidity

| Account size | S3: p95 order as % of daily volume / extra slippage per day | S1 | S2 |
|---|---|---|---|
| $50,000 | 0.002% / 0.000% | 0.045% / 0.005% | 0.071% / 0.007% |
| $100,000 | 0.005% / 0.001% | 0.090% / 0.007% | 0.141% / 0.010% |
| $250,000 | 0.012% / 0.001% | 0.225% / 0.010% | 0.353% / 0.016% |
| $500,000 | 0.024% / 0.002% | 0.451% / 0.015% | 0.706% / 0.023% |
| $1,000,000 | 0.048% / 0.002% | 0.902% / 0.021% | 1.412% / 0.033% |
Extra slippage uses a square-root impact model and comes on top of the 0.15% per side. Size is not the constraint at $50k–$500k.

### In-sample against out-of-sample (net per day)

| Strategy | 2017–2020 | 2018–2020 (without the 2017 mania) | 2021–2026 | 2022–2026 |
|---|--:|--:|--:|--:|
| S3 Majors Core | 0.261% | 0.151% | 0.050% | 0.036% |
| S1 Regime Rotator | 0.419% | 0.170% | 0.085% | 0.002% |
| S2 Trend Leaders | 0.405% | 0.167% | 0.066% | -0.003% |

## 4. The winner and how it fails

**S3 Majors Core** is the only candidate that passed the winner rule fixed in advance: profitable at double cost in both 2022–2026 and 2024–2026, with a drawdown better than -50%. All 15 nearby parameter sets were also profitable in every window.

**It is not proven better than the simple benchmark.** Holding BTC only above its 50-day average earned more in all three windows and had a slightly higher Sharpe. S3's advantage is drawdown: -28% against -58%. With the benchmark cut to 38% size so the drawdowns match, S3 earns more (0.050% against 0.035% per day), but that sizing uses hindsight and S3's Sharpe is still lower.

| How it fails | What the test showed |
|---|---|
| Sideways chop | 27% of trades win. In 2022, 1 of 19 trades made money and the account fell 14%. |
| Long flat stretches | +4% in 2025 and about 0% in 2026. The worst rolling 12 months lost about 26%. |
| Missing a few big days | Without its 20 best days in six years, the return turns negative. Skipping signals is fatal. |
| Flash crash | It acts only at the daily close, so there is no intraday protection. Worst day: -11.3%. |
| Altseason | It holds no alts except ETH, so it made 55% in 2021 against 514% for S1. |
| BTC trend premium fading | Returns fell by about three-quarters from 2018–2020 to 2022–2026. That may continue. |

## 5. What to distrust in this study

- **The test set is not truly blind.** The code never saw post-2020 data before the freeze, but the brief described the later regimes and the researcher knows crypto history. If anything, this flatters the results.
- **Statistical support is thin.** S3's 95% range is -0.009% to +0.113% per day. After adjusting for all 297 logged in-sample backtests, the confidence that its Sharpe beats luck drops from 0.97 to 0.27.
- **2017 coverage is weaker.** Binance data includes every delisted USDT pair, but some 2015–2018 history comes from Poloniex survivors and close-only Coin Metrics prices. This affects the design period only.
- **Dead coins stay in.** The original LUNA is included up to its collapse. LUNA's reused ticker and the STRAX and VIDT redenominations are handled explicitly.
- **Not modelled:** taxes, exchange failure, a USDT depeg, and trading halts.
- **The halal screen is a researcher's category filter, not a fatwa** (`universe.py`). S3 needs a ruling on only BTC, ETH and the stablecoin you trade against.

## Reproduce

```
pip install -r requirements.txt
python download_data.py daily && python download_data.py legacy && python data.py
python test_engine.py && python is_report.py
python evaluate.py core && python evaluate.py plateau && python evaluate.py random:S1 && python evaluate.py random:S2 && python evaluate.py random:S3
python audit.py && python posthoc.py && python make_tables.py
```

`data.py` refuses to load anything after 2020 unless the strategy files match a commit. `audit.py` checks prices against Coinbase and recomputes S3 without the engine: it matched within 0.5%. This is research, not financial advice.
