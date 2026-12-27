# Protocol: 0.30% a day by any halal method

Written on 2026-12-27, before any price or event in this folder was looked at.

## Goal
An average of **0.30% net per day** by any style (scalping, swing, investing), on a $50,000 account.

## Rules that stay in force
Spot only, long only, own cash only. No shorting, futures, options, margin, leveraged funds or tokens. No interest, lending or staking; idle cash earns 0%. Permissible businesses and coins only.

## What was already tried in this repository (not repeated here)
Bitcoin rules, daily and minute crypto rules on price and volume, US stock rules (daily, minute, overnight, earnings, insiders), tokenised gold. None held 0.30% a day on years that were not used to build it. The nearest, 0.24% a day on such years, uses 3x funds, which break the rules above.

## Two new tracks
| | N: exchange-listing news | S: Saudi main market (TASI) |
|---|---|---|
| New because | the signal is a dated news item, not past prices | a market nobody here has tested |
| Design period | everything before 2025-01-01 | 2010-03 to 2020-12 |
| Sealed period | 2025-01-01 to 2026-12-26 | 2021-01-01 to 2026-12-24 |
| Day count | calendar days | exchange sessions |
| Cost per side | 0.20%, stress 0.40% | 0.20%, stress 0.40% |

### Fills
- **N:** the clock starts at the public time stamp of the post. The buy is filled at the volume-weighted price of the first full minute that starts at least 60 seconds after it; exits at the volume-weighted price of the minute after the decision. An order may take at most 5% of that minute's dollar volume; the rest stays cash. Faster entries (5 and 15 seconds) are reported for information and cannot pass the test.
- **S:** decide at a close, trade at the next open. No buy when the open is at the upper price limit, no sale when it is at the lower one; the order waits. An order may take at most 1% of the 20-session median value traded. Nomu (the parallel market) is left out: it is open to qualified investors only.

### Halal screen
- **N:** the function-based list in `halal_crypto_spot/universe.py`; new coins are classified by function before any return is computed. Memes, lending, derivatives, gambling, privacy, exchange tokens and tokenised stocks are out.
- **S:** conventional banks and all insurers are out. A researcher's screen, not a fatwa.

## Selection
At most two frozen candidates per track, chosen on the design period only. Each needs, in the design period: at least 0.30% a day at base cost, a positive result at double cost, a positive result without its best ten trades, and at least 0.15% a day in the median of its neighbouring settings. **If no candidate in a track meets this, the sealed period of that track is not opened for a pass claim.** It may then be opened once to report what the best design would have made, marked as information.

## Pass conditions on the sealed period, all required
1. Net compound growth of at least 0.30% a day.
2. Positive at double cost.
3. Positive without its best ten trades.
4. Positive in each calendar year of the sealed period.

The simple daily average is reported next to the compound figure, because a volatile account can show 0.30% on the first and lose money on the second. Meeting only the simple average is reported as exactly that, not as a pass.

One run per track. Every number, passed or failed, is reported.
