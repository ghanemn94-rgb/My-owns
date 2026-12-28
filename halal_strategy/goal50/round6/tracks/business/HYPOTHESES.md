# Track business - hypotheses (written before any return was looked at; only coverage counts had been printed)

Definitions. x30[t] = the family's trailing 30-day sum/mean known at the close of t. GROWTH = log(x30[t] / x30[t-30]).
PRICE PART = log(mean close of the last 30 days / mean close of the 30 days before): what the same dollar series would do if use in coin units had not changed.
GROWTH IN COIN UNITS (cu) = GROWTH - PRICE PART. Used for everything measured in dollars. Counts (addresses, transactions, stablecoins) are used as they are.
Rank inside the coins that have the value (at least 8 that day), 0..1; missing = 0.5. Value ratios are ranked inside applications and chains separately (gas fees and application fees are different businesses; at least 5 in the group).
Growth below a floor of tiny business is noise: floor on the older window: fees/rev 10k USD a month, DEX volume, tvl, stables 1m USD, addresses 100 a day.

## Which coin (cross-section). Horizon 28 days first, 7 days second. Universe D.EL.
| id | signal | sign | reason |
|---|---|---|---|
| C1 | fees growth, coin units | + | customers pay more, price has not followed |
| C2 | revenue growth, coin units | + | as C1, what the owner keeps |
| C3 | DEX volume growth, coin units | + | turnover of the shop |
| C4 | tvl growth, coin units | + | deposits arriving, not repriced |
| C5 | tvl_exown growth (dollars, no own coin inside) | + | deposits without the own token |
| C6 | stables_chain growth | + | real dollars moved to the chain; cannot be faked by price |
| C7 | active address growth | + | number of customers |
| C8 | transaction count growth | + | number of orders (weaker than C7: spam) |
| C9 | ecofees growth, coin units (chains) | + | shops on the high street earn more |
| V1 | fees_30d / mcap | + | cheap per dollar of sales |
| V2 | rev_30d / mcap | + | cheap per dollar of profit |
| V3 | holders_rev_30d / mcap | + | cheap per dollar paid to owners (thin) |
| V4 | tvl / mcap | + | cheap per dollar of deposits |
| V5 | dexvol_30d / mcap | + | cheap per dollar of turnover |
| V6 | adr_act_30d / mcap | + | cheap per customer |
| V7 | mvrv | - | price far above what holders paid = expensive |
| D1 | supply growth over 90 days (supply_est) | - | dilution: new shares are sold to the market |
| G | mean rank of C1..C9 (missing left out of the mean, no value at all = 0.5) shrunk to 0.5 by n/(n+2) | + | growth composite |
| V | same for V1..V6 | + | value composite |
| B | G + V + rank(-D1), equal | + | the owner's score |
Second reading of every growth signal, to see whether it only repeats price: (raw) growth in dollars; (res) the rank of the signal minus its daily cross-sectional regression on ranks of the 7-, 30- and 90-day returns, volatility and dollar volume. A signal "adds over price" only if (res) also holds.
I expect weak results: IC of 0.02-0.05 at 28 days for growth, about 0 for value (cheap coins are often dying), D1 the most reliable because it covers most coins.

## When to own coins (time series). Target: next 7 and 28 days of BTC and of the equal-weight eligible basket.
| id | signal | sign | reason |
|---|---|---|---|
| M1 | log growth of stables_total, 30 days, above 0 | + | dollars come into crypto |
| M2 | M1 above its own mean of the past 180 days | + | the inflow speeds up |
| M3 | dexvol_total_30d growth over 30 days | + | activity |
| M4 | fees_total_30d growth over 30 days | + | paying customers |
| M5 | rev_total_30d growth over 30 days | + | as M4 |
| M6 | tvl_total growth minus ETH growth, 30 days | + | deposits beyond price |
| M7 | btc active addresses growth, 30 days | + | customers of bitcoin |
| M8 | eth active addresses growth, 30 days | + | customers of ethereum |
| M9 | breadth: share of coins with growing business (any of C1..C9 mean > 0) minus 0.5 | + | the whole industry grows |
| M10 | btc_mvrv | - | the market is expensive (slow; 28 days only) |
| M11 | fear_greed | - | crowd mood is contrary |
| M12 | votes: mean of signs of M1, M3, M4, M7 | + | composite |
Also tested against price: does the signal still help on days when BTC is above / below its 50-day mean.

## Strategy planned before the tests
Weekly. Own the top N (about 10) coins by B, equal weight, only those with a price above their own 50-day mean, only while the market gate is open; empty places stay in cash.
Market gate: BTC above its 50-day mean AND/OR money-in votes (M12) - whichever part has evidence. Falling market: cash. Rebound after a crash: BTC when btc_mvrv < 1 and M1 > 0 (dollars come in while holders are at a loss).
If B has no evidence, the parts with evidence replace it; if none has, say so and hand in the simplest honest version.
Controls: random picks among all eligible coins, random picks among coins that HAVE the data, "has the data" as the only rule, and the same book picked by price momentum only.
