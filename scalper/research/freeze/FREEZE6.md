# Freeze 6 (round 4): stocks for the nights on which the two funds are not bought

Written and pushed BEFORE any sealed stock panel was opened. Design data: 2016-2024 only. On the sealed panels only the names in the pool, coverage and volume ranks were looked at, never a return.

## The idea
The shipped system (TQQQ/SOXL after a weak close) holds nothing on about 62 % of the nights. On exactly those nights the money buys 10 of the 100 most traded US stocks shortly before the close and sells them in the next opening auction. Long only, no borrowing, no short sale, never more than 100 % invested. The fund rule itself is unchanged.

## Candidates (no change allowed after this commit; code in research/us4, hashes in HASHES6.txt)
* V1 (first choice): `night_core.py`. 18 facts per stock known at 15:45, ranked inside the pool of 100, one linear score, ridge penalty 1000, refit every 21 sessions on all past days up to 5 days ago. Weights 10:9:...:1 (18 % ... 2 %).
* V2: the same facts ranked inside the 300 most traded stocks plus six facts about the whole market, LightGBM (3 seeds, fixed settings in `v2.py`), refit every 126 sessions on the last 756, picks from the 100 most traded, same weights.
Night is "idle" when neither fund nor SPY is below 0.30 of its day range at the 15:57 decision (1-minute data; test C: at the close, hourly data).

## Cost
Buy with a market order at the price of 15:55: 0.8 bp + 1.2 bp + 0.35 cent a share. Sell in the opening auction: 0.8 bp + 0.35 cent a share. Also reported: 3 x this cost, and buying in the closing auction. Dividends are not included (they would add a little).

## Sealed sets, each opened once with `open6.py H`, `open6.py N`, `openC.py`
* H: 2005-2015, 4522 tickers with delisted ones, trained inside that panel (walk-forward). First trade about June 2005.
* N: 2025-01..2026-03. V1 with `night_coef.json`, V2 with three model files, both fitted on data up to 2024-12 and never refitted.
* C: 2026-04..2026-12-24, official Yahoo opens and closes, facts from hourly bars. Same fixed coefficients. Only the volume ranks were looked at.
Already seen: the fund system on all of these years. Clean: the stock part.

## Rules, fixed now
1. V1 is adopted if all of these hold:
   a. H, every night: mean after cost > 0, Sharpe > 0.5, and the extra return against the same 100 stocks (beta adjusted) has t > 2;
   b. H from 2010-04-09, together with the shipped system: higher mean and higher Sharpe than the shipped system alone, drawdown at most 5 points deeper;
   c. N, together with the shipped system: higher mean and higher Sharpe than the shipped system alone, and the stock part is positive.
   C is reported, whatever it shows, and must not be negative by more than chance (t > -1).
2. V2 replaces V1 only if its stock part has both the higher mean and the higher Sharpe in H (every night) and in N (idle nights).
3. If V1 fails and V2 passes a-c, V2 is adopted. If both fail nothing is added.
4. The 0.3 % claim. "Reached 0.3 % a day on average in the recent years" may be written only if the combined system (first choice after rules 1-3) has a mean of at least 0.30 %/day over the sealed 2025-01..2026-12 AND over 2017-07..2026-12. "Reliable" may be written only if 2010-2015 also reaches 0.30. The 2010-2015 number is always shown next to it.

## Expected from 2017-07..2024 (V1 / V2, walk-forward but chosen on these years)
shipped 0.21 %/day, Sharpe 1.25, DD -39 | with V1 0.336, 1.82, -34 | with V2 0.358, 1.94, -35. Stock part alone on idle nights 0.126 / 0.149. I expect about half of the stock part in the sealed years.

## Looked at and left out before this freeze
Shorting the weakest stocks (earns nothing, needs margin), an opening-hour fade (dies after 2021), a slow crypto book (Sharpe about 1, needs perpetual futures), pre-FOMC volatility, stocks in play, filters on the market trend (no clear gain), 5 or 15 names instead of 10 (same picture: fewer names earn more and swing more).
