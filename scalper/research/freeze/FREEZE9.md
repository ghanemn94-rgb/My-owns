# Freeze 9: is the size rule worth anything? Gold 1975-2000, never used before

Written and pushed before any rule was run on this period. After Freeze 7 and 8 and three review rounds the only PAXG rule left is the size rule B (share = min(1, 10 % / 60-day volatility)); J is B plus full size in pullbacks. The reviewer showed that B's good result in 2025-26 (Sharpe 1.09) comes from one 53-day rally and that a constant share of the same mean falls just as little.

**Data:** London PM fix in USD, 1975-01-02..2000-08-31 (6,445 rows, an unofficial public copy of the withdrawn FRED series; private research input, not stored in this repository). Second file: Frankfurt fixing in DEM divided by USD/DEM (Bundesbank), to 1998-12-30. Only data quality has been looked at. Known to everybody: gold peaked at 850 USD in January 1980 and stood near 255 USD in 1999.

**Rules of the test:** the share decided with the fix of row d is bought at the fix of row d+1. 60 rows of log returns, times the square root of 252. Change only by .10 or more, or on reaching 1. Cost 9 bp a side. Cash earns nothing. The first 260 rows of 1970-74 onward are warm-up.

**Decisions, fixed now** (London file; the Frankfurt file must not contradict the sign):
1. "B has skill" (better than a constant share of the same mean) may be written only if its alpha over holding is positive with t > 1.65 in 1975-2000.
2. B is delivered as the size rule if its alpha is positive (any t) and its Sharpe ratio is not below that of holding. The text must then say that it is a size dial, not a source of profit.
3. J is delivered instead of B only if J has both the higher alpha and the higher Sharpe ratio.
4. If B fails rule 2, the delivered plan is a constant share of PAXG, nothing else.
