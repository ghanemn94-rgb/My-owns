# PAXG alone: what was tested and what is left

Owner's wish: trade PAXG and nothing else, 0.3 % a day. Main case: Binance spot, long or cash, own money, 7.5-15 bp a side.

**Result: no trading rule for PAXG alone survived. 0.3 % a day: no.** What is left is holding PAXG with a constant share the owner can bear (Freeze 9, rule 4).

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
Real PAXG 2020-09..2026-12, 9 bp a side. Perfect foresight: 1 day .30, 4 h .57, 1 h .97 %/day. Hit rate needed for .3 when every block is traded: 4 h 87 %, 1 h 92 % (2026 alone 77 and 83 %; round 3 gives 74 and 78 % because it leaves out weekends and the falling trend). An ideal selective forecaster would need 61-63 % in 2026. So with a daily decision .3 % is out of reach for anybody; within the day it is not impossible by arithmetic, but no tested signal comes near. Borrowing, even free: best growth of a held position .049 %/day at 3x with a fall of 79 %; 10x is ruin.

## Coin against contract (`carry.py`, `results/paxg_carry.txt`)
Own PAXG, sell the PAXGUSDT perpetual, collect funding: 2025-03-27..2026-11-30 sum 8.43 % on the short, positive in all 21 months (the first is partial); with a quarter of the account as margin 3.8 %/yr = .010 %/day before fees (about .2 % once to enter and leave) and before moving margin. Switching on and off by past funding only adds cost. The most it could give with perfect foresight is .014 %/day. Not modelled: gaps between coin and contract, forced closing of the short in a jump.

## Data notes
* No clean data are left for PAXG. Any new idea can only be proven forward on paper.
* The London fix series 1970-2009 is an unofficial public copy of a series FRED withdrew. It is not stored here. One researcher first pulled about 10,700 daily values from the World Gold Council chart service, then read that this history needs a licence, deleted them and used them for nothing.
* Holding table: `results/paxg_hold.txt` (`hold.py`). Reports of all researchers: `round1_*`, `round2_*`, `round3_*`. Round 1 and 2 texts were written before Freeze 7: their good numbers for the premium effect describe a market that no longer exists.
* The scripts read data from a temporary folder and are kept as a record, not as a product.
