
### verdict
No. There is no real money left in trading PAXG spot against gold with a fast bot, and 0.3 %/day is out of reach even at zero fees.

(1) Speed cures the big loss but does not create a profit. I took Jan-Jun 2026 with trade-level fills, a 1-hour premium half-life, sell +45 / buy at fair. The extra over holding was -.212 %/day with orders 120 s old (t -3.0), -.039 at 10 s, +.008 at 3 s, +.020 at 1 s (t .9) and +.019 at 0 s. So nothing is gained by going faster than about 1-3 s.

(2) I froze five rules and opened Jul-Nov 2026 once. All five gave about zero: +.0013, +.0025, -.0056, +.0012 and -.0001 %/day, with t between -1.1 and +1.2. Gaps of 45 bp have almost vanished (2-4 trips in 5 months).

(3) Market orders are dead. After a 10-30 bp jump about 1-2 bp is left at 0.3 s, against at least 18 bp for the round trip.

(4) Cancelling quotes in fast markets does not help, because the little profit there is comes from fast markets.

(5) Fees: the best of 112 tight-quote settings (112 per period) earned +.19 %/day at zero fee in Jan-Jun and +.10 in Jul-Nov, both picked in hindsight. The median setting breaks even near 1 bp a side.

Two small leftovers are worth a paper test only. They are +15/-15 bp quotes around the PAXG perpetual at 0.3 s or faster (about +.01 to +.02 %/day in the recent market), and a standing far sell order at +200 bp (about +2 to +5 %/yr since Jul 2025, resting on two events).

### candidates
- PAPER TEST ONLY, needs no speed: FAR ORDER +200/0. Hold PAXG. Keep one sell limit at fair + 200 bp; after a sale, one buy limit at fair. Fair = gold price (24/7 perpetual while world gold is closed) x exp(average of ln(PAXG/gold), half-life 1440 open minutes). Orders at most 1 minute old. Extra over holding, central fills (60 % of volume, 7.5 bp): 2020-09..2025-06 +.0325 %/day (t 4.8, 47 episodes); 2025-07..2026-12 +.0129 %/day (about 4.7 %/yr, t 1.65, only 4 episodes). With orders 5 minutes old: +.0320 before and +.0046 (t .6) after. Orders 5 minutes old and harsh fills (15 % of volume, 10 bp): +.0239 before and +.0041 (t .5) after. The +300 version: +.0191 before, +.0124 after (t 1.9, 2 episodes). Since July 2025 it rests on 2025-10-16/17 and 2026-02-28; without them it is zero.
- PAPER TEST ONLY, needs a delay of 0.3 s or less: +15/-15 AROUND THE PAXG PERPETUAL. Fair = PAXGUSDT perpetual last price x exp(average of ln(spot mid/perp), half-life 1 h or 1 day). Post-only sell at fair +15 bp when holding, post-only buy at fair -15 bp when in cash. It sits in cash 30-37 % of the time. Against the same gold exposure: Jan-Jun 2026 +.039 %/day (t 5.4; harsh +.019), Jul-Nov 2026 +.018 (t 4.3; harsh +.008, t 3.1). Real account against full holding: +.040 (t .5) and +.015 (t .3), harsh -.014 and +.010, so not provable for an unhedged account. At a 1 s delay it falls to +.017 / +.011, harsh +.006 / +.002. I picked it AFTER seeing both periods; it was not one of the five frozen rules. On 10,000 USD it is about 1-2 USD a day before server cost.

### numbers
- All figures: %/day per calendar day, extra = strategy minus holding PAXG, 10k USD account, central = 60 % of volume beyond the limit and 7.5 bp a side, harsh = 15 % and 10 bp. Fair uses the XAU perpetual unless noted. Design = 2026-01-02..06-30 (180 days, holding -.031). Check = 2026-07-01..11-30 (153 days, holding -.059). December 2025 is only warm-up because the XAU perpetual was too thin.
- 'Gold-neutral' adds back the gold move while in cash. It shows the pure price edge, but a PAXG-only owner cannot lock it in.
- Clock: spot and futures are aligned within 100 ms (the 100 ms correlation peaks at lag 0 in every month from 2026-01). The XAU perpetual leads. 1 s correlation at lag 0 / +1 s / +2 s: Mar 2026 .63 / .23 / .10; Jun .39 / .19 / .11; Nov .38 / .18 / .11. In the other direction (spot leads by 1 s) only .02-.06.
- Question 1, 384 settings on the XAU perpetual (half-life 10 min / 1 h / 4 h / 1 day; delay .3/1/3/10 s; a 10-100; b -20/-10/0): best real extra +.109 (1 day, .3 s, +15/-20, t 1.37, 53 % of the time in cash while gold fell; harsh +.032, t .4). Best gold-neutral +.061 (1 h, .3 s, +45/0, t 3.2), but its real extra is only +.017 (t .9). Median real extra by delay: .3 s -.017, 1 s -.018, 3 s -.022, 10 s -.062.
- Delay curve for 1 h, +45/0 (real extra): 0 s +.019, .1 s +.021, .3 s +.017, 1 s +.020, 3 s +.008, 10 s -.039, 60 s -.135, 120 s -.212.
- Delay curve for the coordinator's failed rule (1 day, +60/0), Jan-Jun 2026: 120 s -.114 (t -2.2), 60 s -.079, 10 s -.013, 1 s -.020 (t -.9), .3 s -.026 (t -1.5), harsh .3 s -.043.
- Frozen check Jul-Nov 2026, design then check. R1 XAU perp, 1 h, +45/0, 1 s: +.0198 then +.0013 (t .8, 4 trips). R2 XAU perp, 4 h, +60/0, .3 s: +.0345 then +.0025 (t 1.15, 2 trips). R3 PAXG perp, 1 day, +30/0, .3 s: +.0192 (t 2.35) then -.0056 (t -1.1, 14 trips). R4 dear against both perps, 1 h, +45/0, .3 s: +.0252 (t 2.95) then +.0012 (t 1.2, 2 trips). R5 cash by default, buy -45, sell at fair, PAXG perp, .3 s: raw +.0258 (t 3.0) then -.0001 (3 trips). Pass line was t > 2 central and positive harsh; none passed.
- Question 2, cancel filter (300 settings; no quotes for 10/60/600 s after a perp move of 5/10/20 bp in 5 s): average gold-neutral extra falls from +.033 without filter to between +.002 and +.026. Average real extra moves only from -.019 to between -.016 and +.016, all noise. For +45/0 at 1 s the real extra stays about zero (-.017 to -.002).
- Question 3, market orders, Jan-Jun 2026. Jump of 10-20 bp in 1 s: 10.3 a day, PAXG has already moved 6.7 bp, 10 s later +1.7 bp is left after .3 s, +1.3 after 1 s, +1.0 after 3 s. 20-30 bp: .66 a day, +.9 / +.3 / 0. 30-50 bp: .19 a day, +3.3 / +3.3 / +.7. 50-100 bp: 4 events, negative. Exit is at mid, so half a spread is still to be paid. Cost is 18 bp (15 bp at 7.5 a side).
- Market orders, Jul-Nov 2026 (thinner spot market): 30-50 bp jumps, 15 events in 5 months, +20.2 bp at .05 s, +15.2 at .3 s, +6.4 at 1 s, -.5 at 3 s. 50-100 bp jumps, 6 events, +20.7 at .3 s, 0 at 3 s. That only just covers cost, about 4 times a month, and the first trade on offer had a median size of only 46-150 USD.
- Break-even fee (tight quotes, .3 s, 1 h). +5/-5 around the PAXG perp: turnover 16 times the account a day in design and 3.2 in the check, break-even .04 and .5 bp a side. +10/-5: 1.9 and .7 bp. +10/-10: 6.5 bp then -.5 bp. +10/-10 around the XAU perp: 3.1 and 6.0 bp. +15/-15 around the PAXG perp: 12 and 11 bp.
- Best real extra among 112 tight settings at a fee of 0 / 2 / 5 / 7.5 bp: design .193 / .150 / .087 / .067; check .096 / .072 / .055 / .043. Median: design .042 / -.017 / -.082 / -.145; check .011 / -.005 / -.027 / -.049.
- Question 4, days with a minute high at least x bp over fair (2020-09..2026-12, 24/7 gold where available), by year 2020 to 2026. 100 bp: 22/60/27/40/65/24/14. 150: 8/26/12/10/27/6/8. 200: 3/18/9/4/14/5/2. 300: 0/8/2/3/4/4/1.
- Standing far sell order, buy back at fair, whole 2020-09..2026-12, central (orders 1 min old) / harsh (2 min old). +100: +.053 (t 7.5, 272 episodes) / +.031. +150: +.031 (t 5.2, 95) / +.023. +200: +.028 (t 5.1, 51) / +.021. +300: +.018 (t 3.7, 19) / +.014.
- Far order +200, extra by year in %: 2020 +2.3, 2021 +16.5, 2022 +13.6, 2023 +.8, 2024 +18.8, 2025 +9.6, 2026 +2.9. +100: 2024 +37.6, 2025 +17.0, 2026 -8.2. +150: 2024 +28.2, 2025 +6.2, 2026 -.9.
- Far order +200, 51 episodes in 46 distinct days: mean pay-off +154 bp after fees, median +172, worst -159, 10 % losing, median 8 h in cash, longest 84 h. Mean +156 bp when gold was closed at the fill, +152 when open. With orders 5 minutes old: mean +126, worst -215 (2026-01-30), 18 % losing.
- Events and gold meanwhile. 2025-10-16 22:10 UTC: sold 4458, back 4380 after 2.8 h, +162 bp, gold +20 bp. 2025-10-17 08:49: +267 bp, gold -85. 2026-01-29: +0 bp, gold +29. 2026-02-28 (Saturday, gold closed, PAXG peak 481 bp over fair): sold 5450, back 5292 after 17.8 h, +284 bp. 2023-03-11 (+300 order): -9 bp because gold rose 208 bp. 2024-04-13 (+300 order): peak 4,127 bp over fair, +218 bp.
- Trade-level check of the far order, Jan-Jun 2026, delay 1 s: +100 +2.0 % in total, +150 +2.4 %, +200 +2.0 %, +300 +3.3 %. The +200 and +300 results are one trip each (28 February). With a 300 s delay +100 turns to -5.1 %.
- Volume: PAXG spot fell from 106 M USD a day in Feb 2026 to 16 M in Jun and 10-16 M in Jul-Nov. The XAU perpetual trades 0.9-2.2 billion a day.

### dead
- Sell-dear / buy-at-fair at 45-100 bp with a fast bot: about zero in Jul-Nov 2026 because such gaps no longer occur (99.9th percentile of the gap to the 1-hour premium is 8-13 bp).
- Tight quotes of +-3 to +-10 bp at a 7.5 bp maker fee: design -.03 to -3.6 %/day, check -.02 to -.66 (1-hour premium, .3 s).
- Cancelling quotes after fast perpetual moves: it removes the profit, not a loss, once quotes are 1-3 s fresh.
- Market orders after a jump of either perpetual at 9 or 7.5 bp a side, at any delay from .05 to 3 s.
- Cash by default and buying dips 45-60 bp under fair: +.026 to +.029 %/day in Jan-Jun 2026; the 45 bp version gave -.0001 in Jul-Nov.
- The crash-day dislocations of 2026-01-30/31 and 2026-02-02 as a big prize: at 1 s delay no +200 order filled on them. In minute data the +200 order lost 215 bp and 136 bp on 01-30 and 02-02 when it was 5 minutes old, so much of the visible gap was a stale fair value or a mispriced XAU perpetual.
- 0.3 %/day: no setting reached it in either period at 7.5 bp, and none of the 112 tight settings reached it even at zero fee.

### facts
- Large gaps between PAXG and the XAU perpetual in 2026 are closed mostly by the perpetual, not by PAXG. After PAXG was more than 60 bp dear (1-hour premium, Feb 2026, 8 episodes), in the next 10 minutes PAXG moved -5 bp and the perpetual +24 bp. After more than 30 bp in January, PAXG +19 and the perpetual +32. That is why the gold-neutral profit (+.06) hardly reaches a PAXG-only account (+.02).
- PAXG spot is tied to the PAXG perpetual: gap sd 1.1-1.6 bp (1-hour premium), 99.9th percentile 5-7 bp. In most months 60-80 % of the gap closes through PAXG spot within 60 s. It is a real pull, but far smaller than a 15 bp round-trip fee.
- The XAUUSDT perpetual was unusable until January 2026: 4 M USD a day and a same-second correlation with PAXG of .035 in December 2025.
- Could a retail owner do it? Technically I expect yes: .3 s should be reachable from a normal cloud server near the exchange with websocket feeds and post-only orders. I did not measure latency or price a server. Speed is not the obstacle for the wide rules (0 s is no better than 1 s). The obstacles are the fee and the missing gaps.
- The far sell order needs no fast server. A refresh every minute is enough; with orders 5-15 minutes old the 2025-07+ result at +200 falls to +.005 / -.002 %/day.
- Suggestion: a live far order should use a USDT-quoted gold price (Binance or OKX perpetual), not XAUUSD. If USDT lost its peg, PAXG/USDT would look dear and the bot would sell gold into a falling coin. I did not test this case separately.
- Truncation test passed: cutting all inputs at two times left earlier daily returns unchanged to 0.0. A deliberate 2-second peek raised a test rule from -.001 to +.047 %/day, so the test setup does react to look-ahead.
- Reduced data kept (781 MB, raw files deleted): /tmp/claude-0/s/079399616019/scratchpad/work/g3/fast/des and /tmp/claude-0/s/079399616019/scratchpad/work/g3/fast/hold. PAXG spot is every aggregated trade; both perpetuals are in 100 ms buckets (finer than the 1 s bars asked for, needed for the .3 s test).

### errors_found
- No coding error found in the parts of the coordinator's work I touched. On trade data the failed rule (1 day, +60/0) gives -.114 %/day (t -2.2) at 120 s delay for Jan-Jun 2026, in line with the reported -.094 for 2025-07..2026-11.
- The explanation 'the loss came from orders 2 minutes old' is only mostly right. With 1 s orders the same rule still gives -.020 %/day (t -.9), and -.043 at .3 s with harsh fills. Staleness explains about 80 % of the loss; the edge itself is also gone for a PAXG-only account.
- Small brief errors: XAUUSDT trade files run from 2 MB (Dec 2025) to 215 MB (Nov 2026), not 60-120 MB. December 2025 cannot be used as a design month for this question because the perpetual was too thin.

### trials
1620

### doubts
- No order book history is available for PAXG spot. Best bid and ask are inferred from the last taker trades, so post-only rejections and the taker entry price are approximate. The taker results are more likely too good than too bad, because a 10k order would walk the book.
- Jul-Nov 2026 was a calm period. In a new crash like Jan-Mar 2026 the fast rules could again earn +.02 to +.05 %/day, but even in design the wide XAU-perp rules' real extra had t below 1.7.
- The +15/-15 rule was chosen after seeing both periods, from 112 settings. Its t of 4-5 is for the gold-neutral figure, which assumes a free hedge the owner may not use. For the real account t is .3-.5.
- For very tight quotes the gold-neutral figure overstates badly (+5/-5 at zero fee: +.51 neutral, +.006 real), so it should not be quoted as income.
- The far sell order: since July 2025 there were 4 episodes and practically all profit comes from two of them. Its older results come from years in which PAXG was much less efficient, and those years had been studied before.
- Far-order results before 2026 use minute bars. Fills inside a spike minute depend on the volume-share assumption, though harsh fills keep about three quarters of the result.
- On weekends the fair value rests on frozen gold or on a perpetual whose weekend price is itself uncertain. A real gold gap at the Sunday open would hit the far order; the worst seen was -159 bp with 1-minute orders and -215 bp with 5-minute orders, but larger is possible.
- I left the working folder's data in place for the other researchers. Delete it if disk space is needed.

### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g3/fast/code
dl.py: download, reduce, delete raw. prep.py des|hold: arrays for the simulators (deleted again to save disk; run prep.py first, then the matching script, one set at a time).
lead.py: clock and lead-lag. ecm.py, ecm_h.py: who closes the gap.
sim.py: trade-level simulator with delay, post-only, trade-through and partial volume. t1.py: 384 quote settings. t2.py: cancel filter. t3.py: PAXG perpetual as fair. t4.py: delay curve and harsh fills. t5.py: both perps, and the dip buyer.
frozen.py with frozen.sha: the five frozen rules, written before Jul-Nov 2026 was opened. jump.py: market orders after jumps. fee.py (fee_des.txt, fee_hold.txt): break-even fees. pm15.py: +15/-15, post hoc. trunc.py: truncation test.
far.py, far2.py, far3.py: far limit order on minute data 2020-2026. far4.py: trade-level check of the far order and the 2026-02-28 event.
