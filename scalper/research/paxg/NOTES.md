# PAXG alone: what was tested and what is left

Owner's wish: trade PAXG and nothing else, 0.3 % a day. Main case: Binance spot, long or cash, own money, 7.5-15 bp a side.

**Result: no trading rule for PAXG alone passed its final test. 0.3 % a day: no.** One effect is real but small and comes in bursts (careless buyers on Kraken, rounds 5 to 7 below); it failed its test by one day and is watched on paper. What is left is holding PAXG with a constant share the owner can bear (Freeze 9, rule 4).

| test (period never used before) | rule | result |
|---|---|---|
| Freeze 7, 2025-07-01..2026-11-13 | sell 60 bp dear against gold, buy back at fair | FAIL: -27 % (-24 % with corrected fills), holding +17 %; -.086 to -.094 %/day against holding, t -2.7 to -2.8 |
| Freeze 8, same period | W, weekend | FAIL: -.014 %/day against holding |
| | P, premium with market orders | FAIL: -.059 |
| | F, Fed days | +.003 (9 bp) and +.001 (15 bp), t .3: passes by the letter, but 8 events and one of them (+464 bp) carries it; without it the mean is -22 bp an event. Not recommended |
| | J, size rule with pullbacks | Sharpe .559 against .556 at 9 bp, .546 at 15 bp: no gain |
| | B, size rule | +19 % against +17 %, fall -13 % against -30 %; nearly all of it from one 53-day rally |
| Freeze 9, gold 1975-2000 | B | FAIL: +0.4 %/yr, holding +1.8, constant share of the same mean +1.7; Sharpe .09 against .19; alpha t -.8 |
| | J | FAIL: +0.2 %/yr, Sharpe .08 |

## Why the premium rule died
To early 2025 PAXG followed gold with a delay (same-minute correlation .06 in 2023) and gaps of 45-60 bp closed within hours by PAXG moving. In 2025-07 this stopped at once: correlation .65 in 2025Q3, about .9 in 2026, gaps of 45 bp almost gone, and those left are closed by gold. The rule then sold into rising gold and bought into falling gold; about 87 % of the loss came on ten days, seven of them in January to March 2026.

## Error found after the test
`Account.minute` in core.py fills at the limit price even when the whole minute traded beyond it (16 % of fills). My rerun with possible prices (`research/freeze/fix7.py`): extra -.086 central, -.101 harsh; orders 1 minute old -.042 and -.051. The reviewer's version: -.076 and -.092. Old years hardly change. The verdict does not change.

## Round 3, all on opened data
* Seconds bot (trade data, delays 0-120 s): five rules fixed on January-June 2026 gave -.006 to +.003 %/day in July-November. Faster than 1-3 s adds nothing. No tight-quote setting reaches .3 % even with zero fees.
* High volatility only: 973 settings, none beats a shuffled null after costs in the check period. For .3 %/day in 2026 volatility a forecast must be right 78 % (every hour), 74 % (4 h) or 86 % (day) of the time; simple signs from past prices reached 50-52 % on hours.
* Leftover, not proven, no money: one far sell order 200 bp over fair, buy back at fair. +.013 %/day over holding since 2025-07 (t 1.65), 4 episodes, two of which make all of it; orders 5 minutes old +.005. It would take years to prove.

## Upper limits (`ceiling.py`, `results/paxg_ceiling.txt`)
Real PAXG 2020-09..2026-12, 9 bp a side. Perfect foresight: 1 day .30, 4 h .57, 1 h .97 %/day. Hit rate needed for .3 when every block is traded: 4 h 87 %, 1 h 92 % (2026 alone 77 and 83 %; round 3 gives 74 and 78 % because it leaves out weekends and the falling trend). An ideal selective forecaster would need 61-63 % in 2026. So on spot, long or cash, a daily decision cannot give .3 % in 2021-2024 or over the whole period; in 2025 and 2026 it would need 89 and 85 % right calls. Within the day, and on the perpetual, it is not impossible by arithmetic, but no tested signal comes near AFTER COSTS (round 4). Borrowing, even free: best growth of a held position .049 %/day at 3x with a fall of 79 %; 10x is ruin.

## Coin against contract (`carry.py`, `results/paxg_carry.txt`)
Own PAXG, sell the PAXGUSDT perpetual, collect funding: 2025-03-27..2026-11-30 sum 8.43 % on the short, positive in all 21 months (the first is partial); with a quarter of the account as margin 3.8 %/yr = .010 %/day before fees (about .2 % once to enter and leave) and before moving margin. Switching on and off by past funding only adds cost. The most it could give with perfect foresight on Binance is .014 %/day. Round 4: a minute path with fees and margin gives .0096-.0104 %/day on Binance; with the short on Hyperliquid about .018 and on Kraken .023 (2026-07..11, before gap changes, with more venue risk). With 10 % margin or less the October 2025 jumps close the short by force. `carry.py` itself does not model gaps and forced closing.

## Round 4: the PAXG perpetual (long and short, maker 2 bp, taker 5 bp)
Design to 2026-06, rules hashed, one look at 2026-07..11 (months already used for spot rules, so not fully clean).
* Quoting bot (`round4_maker.md`): 9 frozen rules, none passed. Plain quoting 5 bp around the price -.88 %/day; best rule +.044 (t .8), -.034 with careful fills. The best of the design grid, +.295, turned into -.131. Close-in quoting loses even with zero fees, because waiting orders are filled when the price moves against them.
* Learned forecasts (`round4_learn.md`): rank correlation with the next move .02-.03 from 5 min to 1 h, 0 at 4 h and a day. For .3 %/day it takes .12-.17 at 2 bp and .21-.31 at 5 bp. Ten frozen rules: mean -.034 %/day. A planted signal of the needed size was found, so the method can see one. One rule (R1) meets its own pass line by the letter, but it made no trade: it was a short that collected funding. Not a pass.
* Attack on the claim (`round4_refute.md`): not refuted in practice, three statements corrected above. A frozen 5-minute forecast made +.396 %/day at ZERO cost on unseen months, but it breaks even at .19 bp a side; the cheapest venue found costs 1.6-2.5 bp. .3 %/day needs a yearly Sharpe ratio of 5.9 at 1x (3.8 in 2026 volatility), 2.2 at 3x. Best after-cost Sharpe on unseen data: 1.09, .09 on 1975-2000. Chance of losing half in a year with holding-like skill: 14 % at 3x, 86 % at 10x.

What this does and does not show: no rule tested here, and nothing found in the published record, gives .3 %/day on PAXG after costs. It is not a proof that nobody can.

## Round 5: other venues, pairs and contracts (design to 2026-06, rules hashed, one look at 2026-07-01..12-26)
* Large venues (`round5_liquid.md`: Kraken, Coinbase, OKX, Binance USDC): 13 frozen rules, none passed. The gaps shrank after February 2026.
* Small venues (`round5_thin.md`): HTX is a trap (PAXG withdrawals prohibited, spread about 280 bp, all prints in the middle by a bot). Indodax +.048 %/day over holding, t 1.6-2.3 with nine looks, at most about 1 USD a day, fading: not proven. Bitso: a few spikes.
* Pairs (`round5_pairs.md`): a sell order 250 bp over fair in Kraken's PAXG/ETH passed (+.058 careful, +.083 central %/day on 1,000 USD, t 3.0), confirmed by a second program. KuCoin PAXG-BTC also passed by the letter and was dropped: EU ban on its operator since 2026-12-18, half of the gain on three days.
* Contracts (`round5_perps.md`): no frozen rule passed. A funding pair between two venues gave .0365 %/day in the look, realistic .02-.035, small capacity, venue risk.

## Round 6 and 7: the careless-buyer order on Kraken
* Repaired on used data (`round6_design.md`): fair price from Kraken itself instead of Binance (10 October 2025 turned from -8.3 % into a gain), margin = fees + 1 %, up to 10 minutes of patience for the buy-back. Known data 2024-07..2026-12, 1,000 USD: careful +.099 (tiers) / +.051 (dearest fee) %/day.
* How Kraken works (`round6_market.md`): post-only orders and re-pricing are allowed, volume counts at once, market buys are cut 5 % above the price, 176 thin pairs lost their order book in November 2026, terms allow undoing trades made in error (no case found for a bad price).
* Independent rebuild (`round6_rebuild.md`): 137 of 138 fills the same; two faults that would have flattered old years were repaired before the freeze.
* Freeze 11, 2019-11..2024-06 opened once: **FAIL** by one day (-5.43 %, limit -5 %); mean +.164 / +.089 %/day, but nearly nothing from April 2022 to June 2024. Details and the attack on the result: `../freeze/RESULT11.md`, `round7_count.md`, `round7_regime.md`, output `results/paxg_open11.txt`.
* Freeze 12: forward test `scalper/paxg/kraken.py` from 2026-12-29.
* About 11,500 further settings were tried in rounds 5 and 6 together (4,600 + 3,700 + 509 + 2,300 + 450).

## Forward test of the Binance rules
`scalper/paxg/forward.py`, rules and verdict in `../freeze/FREEZE10.md`, counted from 2026-12-28, judged on the first 182 days. It repairs the fill defect of core.py.

## Data notes
* No clean data are left for PAXG. Any new idea can only be proven forward on paper.
* The London fix series 1970-2009 is an unofficial public copy of a series FRED withdrew. It is not stored here. One researcher first pulled about 10,700 daily values from the World Gold Council chart service, then read that this history needs a licence, deleted them and used them for nothing.
* Holding table: `results/paxg_hold.txt` (`hold.py`). Reports of all researchers: `round1_*` to `round7_*`. Round 1 and 2 texts were written before Freeze 7: their good numbers for the premium effect describe a market that no longer exists.
* The scripts read data from a temporary folder and are kept as a record, not as a product.
