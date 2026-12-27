# Freeze 7: PAXG and nothing else

Written and pushed BEFORE the sealed period (2025-07-01 to 2026-12-26) was opened for any strategy result.

## The idea
PAXG is a token for one ounce of gold, but its price wanders 20-100 bp away from world gold and comes back within hours. The account holds PAXG. When PAXG is dear against gold it is sold with a resting limit order, and bought back with a resting limit order at fair value. Long or cash, own money only, no short sale, no other market is ever traded. World gold is only information.

## The rule (scalper/paxg/core.py, no change allowed after this commit, hashes in HASHES7.txt)
* slow premium = exponential average of ln(PAXG last / gold last), half-life 1440 minutes, updated once a minute when gold is open and PAXG traded. fair = gold * exp(slow premium). Gold keeps its last price while it is closed; orders stay on 24/7.
* holding PAXG: sell limit at fair + 60 bp. holding cash: buy limit at fair. The orders of minute i use the fair value of the end of minute i-2. No stop, no time limit.

## Fills and costs, calibrated on all 14.7 million trades of 2020-09..2025-06
A limit fills only when the price trades at least one tick THROUGH it, and only a share of the volume that came the right way. Account 10,000 USD, put back to that size every day.
* CENTRAL: 60 % of that volume, 7.5 bp a side. HARSH: 15 % of that volume, 10 bp a side.

## What the development years say (all of them seen, so optimistic)
%/day, 10k account: 2020-09..2022: central .109, harsh .052, holding -.006. 2023-01..2025-06: central .158, harsh .121, holding .069. Extra over holding in 2023-25H1: central +.090 (t 6.8), harsh +.052 (t 4.5).

## Sealed test, opened once with `open7.py open`
* A (primary): gold = XAUUSD minute file (same source as development), 2025-07-01..2026-11-13 (the file ends there). 501 days. An extra of .036 %/day is needed for t = 2.
* B: gold = the OKX XAU perpetual (what a bot can read live for free), frozen while gold is closed, own premium average, whole period to 2026-12-26.
* C, D: other levels (45/0, 80/0, 40/-20), account sizes, slower reaction, live weekend gold, the adaptive rule A. For information only.

## Rules, fixed now
1. PASS: in A the extra over holding is positive with t > 2 (central) AND positive with harsh fills.
2. WEAK: in A central is positive with t between 1 and 2 and harsh is positive. Then it is delivered as a paper test only, with the words "not proven".
3. FAIL: anything else. Then the answer is "the effect has died" and nothing is recommended for money.
4. The word "steady" needs a positive central extra in both halves of A.
5. Rule A replaces 60/0 only if it beats it in D with t > 2 with both fill sets. None of the C variants can replace 60/0.
6. The live gold source may be OKX alone if B (same days as A) keeps at least 80 % of the central extra of A and stays positive with harsh fills. Otherwise Swissquote first, OKX as reserve.
7. "0.3 % a day" may be written only if central AND harsh average at least .30 %/day in A. Otherwise the answer to the owner's target is no.
8. The numbers given to the owner are those of A, central and harsh side by side, next to holding PAXG.

## What was already known about the sealed period
* I saw the PAXG price of 27 December 2026 (about 3,618 USD) and live quotes of that day while testing feeds.
* One researcher read PAXGUSDT and PAXG/U trades of 2026-03..07 to test market making on PAXG/U and reported the monthly volume of PAXGUSDT (2,652 / 856 / 570 / 473 / 302 M USD). This rule was not run on them.
* About 1,900 settings of PAXG rules were tried on 2020-25 in two rounds (round 1 about 1,500, round 2 about 400), plus about 1,300 checks of fills, feeds and size. The level 60/0 was preferred after seeing all of 2020-25.
* The sealed gold file of 2004-2009 is not used: the token did not exist.
