# HYPOTHESES (track crowd, family positioning) - written before any return was looked at
Conventions: all signals known at the close of t. "rank" = percentile among eligible coins that day; a missing value = 0.5. Sign = expected sign of the correlation of the SIGNAL AS WRITTEN with the forward return. trend28 / trend7 = the coin's own return over 28 / 7 days. All tests on EL coins, horizons 7 and 28 days, open t+1 to open.

## A. Coin choice (cross-section)
A1  funding_7d level, sign -. Longs who pay for leverage are weak hands; the payer is the crowded side. (Known counter-force: funding follows price, so it also proxies momentum.)
A2  funding_7d with trend taken out (residual of its rank on the ranks of trend7 and trend28), sign -. Same reason, without the momentum part: "more funding than this trend deserves" = rented by leverage.
A3  cheap trend: rank(trend28) * (1 - rank(funding_7d)), sign +. A rising coin with low funding is bought in the spot market, shorts still pay; a rising coin with high funding is fragile. Must beat trend28 alone.
A4  among coins with trend28 > 0 only: funding_7d, sign -. The conditional form of A3.
A5  funding jump: funding_7d/7 - funding_30d/30, sign -. Fresh leverage arrives late in the move.
A6  open interest growth in coins 7d, sign -. New contracts at a coin faster than usual = leverage build-up, liquidations follow.
A7  crowded advance: rank(trend7)*rank(oi_coins_chg_7d)*rank(funding_7d), sign -. All three high = late, leveraged longs.
A8  spot-led advance: rank(trend28)*(1 - rank(oi_coins_chg_7d)), sign +. Price up without new contracts = shorts closing or spot buying, no leverage debt to repay.
A9  flush: trend7 in the lowest third AND oi_coins_chg_7d in the lowest third (value 1, else 0), sign + (7 days). Forced sellers are done.
A10 oi_to_spotvol level, sign -. A lot of leverage on a thin spot market.
A11 fut_qv_to_spot (7d mean) against its own 90-day mean (log), sign -. Trading moves from owners to gamblers.
A12 ls_all (7d mean), sign -. Small accounts all long = the crowd; they average down into falling coins.
A13 ls_top_pos rank minus ls_all rank, sign +. Large positions against the small accounts.
A14 spot taker-buy share minus futures taker-buy share, 7d mean, sign +. Owners lift offers while gamblers do not.
A15 premium_mean_7d, sign -. The same as A1, faster, and without the exchange's fixed 0.01% base rate which hides small differences in funding.
A16 squeeze fuel: trend7 > 0 AND funding_7d < 0 (1/0), sign +, 7 days. Shorts pay and lose; they must buy back.
A17 change of ls_all over 7 days, sign -. Small accounts are piling in.
A18 young perpetual (listed < 90 days, 1/0), sign -. Shorts can finally act and the listing news is spent. (Only descriptive: it depends on having a perpetual.)
Composite written in advance:
AC  uncrowded trend = rank(trend28) + 0.5*[(1-rank fund_7d) + (1-rank premium_mean_7d)]/... in words: average of trend rank and an equal-weight "uncrowded" rank U, U = mean rank of (-A2, -A6, -A10, -A11, -A12, +A14), missing = 0.5. Sign +. Must beat trend28 alone to count.

## B. Market timing (when to be out). Target: equal-weight return of the eligible coins, and bitcoin, next 7 / 28 days
B1  fund_7d_median, level, as percentile of its own last 365 days, sign -. Everybody pays to be long.
B2  fund_share_neg (7d mean), sign +. Most coins shorted = capitulation, no longs left to sell.
B3  premium_median (7d mean), sign -; below zero = capitulation.
B4  oi_total_ex_btc_eth over total spot volume (30d), change over 30 days, sign -. Leverage outgrows spot.
B5  oi_chg_7d_median, sign -; a fall of more than 15% = flush, good for 7 days.
B6  fut_qv_to_spot_total (7d) against its 90d mean, sign -.
B7  ls_all_median (7d) against its 90d mean, sign -. Small accounts turn long into falling markets.
B8  the interaction I trust most: market trend up AND funding not in its top fifth = own; trend up AND funding in the top fifth = fragile, smaller or out; trend down AND funding negative broad = watch for rebound; trend down AND funding still positive = longs not yet washed out, stay out. Expected order of the next 28-day return: up/cool > up/hot ~ down/washed > down/hopeful.
B9  rebound: fund_share_neg above half or premium_median < 0 within the last 14 days AND the market back above a short average (10 days), sign +, 14-28 days.
B10 bitcoin funding minus coin median funding, sign +. When altcoins are dearer to be long than bitcoin, greed is at the far end of the risk scale.

## C. Strategy idea these serve
Own the K strongest coins whose trend is not rented (A3/AC), only while the market trend is up and not overheated (B8), sell when crowding or trend breaks; after a washed-out market (B2/B3/B9) enter earlier than the trend gate allows; otherwise cash.
Controls fixed now: (1) trend28 alone with the same gate; (2) picks by "has a perpetual" alone; (3) 200 random picks with the same gate; (4) random time shifts of the information.

---
# ROUND 2 (written AFTER the first test tables ic.txt / mkt.txt, before the tests below; so these are weaker evidence)
What the first look said: A6, A11, A18 have the written sign; A16 is wrong (negative-funding risers fall), "hot funding in an uptrend is fragile" (B1, B8) is wrong in every year (I had no reason for the opposite before, so by the protocol it is reported, not flipped); B8's lower half is right (falling + washed-out beats falling + still-positive funding in all years).
C1  spot-led riser = rank(trend28) + rank(-A11), sign +. A11 said futures trading below its own norm is good; joined with trend it is "price rises on owners' volume".
C2  A11 purified: A11 after taking out trend7, trend28 and the coin's own spot-volume surge (7d/90d). Sign -. Needed because the ratio falls whenever spot volume jumps: if nothing is left, it is price/volume information, not positioning.
C3  own-history overheating: mean of the coin's own 180-day percentiles of funding_7d and fut/spot ratio (needs no cross-section), sign -; as an exit for held coins.
C4  pressing: share of coins whose open interest (coins) rose over 7 days while the price fell, sign - (7 days, market). Longs average down or shorts press; the longs are trapped.
C5  the rally nobody believes: market trend7 > 0 while ls_all_median (7d) falls below its 30-day mean, sign + (7, 28 days, market). Small accounts short the rise and must buy back.
C6  early return: trend gate OR (fund_share_neg above 0.5 within the last 14 days and the market above its 10-day mean), against the trend gate alone.
C7  young perpetuals (listed < 90 days) out of the book, sign -.

---
# ROUND 3 (after ic2.txt and mkt2.py)
C5 came out with the written sign (disbelieved rises went on, believed rises did not: 2022 -0.2% vs -6.7% a week, 2023 +4.5% vs -0.2%). C4, C6 failed. Before anything is built on C5:
C5a the same rule read from BITCOIN's all-account ratio, which exists from 2020-09: period 2020-10..2021-12 was not used to find C5, so it is a small honest second sample. Expected sign +.
C5b is it only price? The ratio falls mechanically when price rises. Regress the forward market return on trend7, trend28, distance to the 50-day mean AND the ratio gap; the gap must keep its sign.
C5c without the "rise" condition: gap alone, sign -.

---
# ROUND 4 (after c5.py, rnd.py, tim.py)
Seen: no pick signal beats random picks clearly in the staggered book (best C1+premium, 80th-90th percentile); the crowd flag (small accounts' long ratio above its own month = the rise is believed) is at the 93rd-97th percentile of its own time shifts in 2022-23, but the bitcoin version adds nothing in 2020Q4-2021 (44th-58th).
E1  washed-out entry: market below trend, funding negative on more than about a third of the coins (7d mean), and the small accounts NOT leaning in (C5 flag off): own a part. Sign +. Reason: B8 lower half + C5: longs are gone, nobody believes.
E2  the crowd flag as size in an uptrend: full when not believed, half when believed.
E3  coin exclusions instead of coin choice: hold the broad basket but leave out coins with top-third premium/funding or top-third fut/spot heat or a young perpetual. Sign +. Reason: an avoid-list needs less precision than a top ten.

---
# ROUND 5 (after e1.py, e3.py, e4.py, g5.py)
E1 has the written sign and beats price-only fear rules; E2 likewise; E3 adds little. Untouched so far: 2020-01..2020-06 (funding exists, the small-account ratio does not).
F1  hold-out for E1: in 2020-01..2020-06, days with bitcoin below its 50-day mean and the 7-day share of negative-funding coins above 0.4 (ramp 0.3-0.5) should earn more than the other days below the mean, and more than zero. Written before looking.
F2  relative form: the share's percentile in its own last 365 days above 0.8 instead of a fixed 0.4 (protects against a drift of the funding regime). Expected: same direction.
F3  the same washed-out rule at coin level instead of market level: a coin below its own 50-day mean with negative funding_7d AND falling ls ratio, against other falling coins, sign + (28 days).
