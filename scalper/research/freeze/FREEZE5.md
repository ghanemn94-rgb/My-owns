# Freeze 5 (round 3): tail control, scheduled events, small Bitcoin trend sleeve

Written and pushed BEFORE any sealed set was opened for these candidates. Design data: 2016-2024 only.

## What was already seen
The shipped system ("base") was seen on all of 1999-2026 for TQQQ/SOXL. So T1, T2, T3 are a *reused* holdout: clean for the new parts (size, stop, events, Bitcoin), not for base itself.
V1 and V3 (UPRO, TNA, TECL, FAS, UDOW with their inverse funds) were never used for anything; only row counts and day counts were looked at.
Bitcoin's rough path in 2025-2026 is public knowledge, so step 3 is not fully blind.

## Candidates (no change allowed after this commit)
* C2 = base signals; dip size per sleeve min(1, 4 % / vol20); total dip exposure at most 60 % of the account; stop at 1.5 x 20-day sigma below yesterday's fill, checked every 30 minutes from the 10:00 close, filled one full minute later, then cash until 15:57; momentum unchanged.
* A = C2 + events: a sleeve without a dip holds UPRO from the 15:57 fill to the next day if that day is the last before a scheduled NYSE holiday or an FOMC statement day (sold at the first momentum entry, or 13:55 on FOMC days, or the normal fill).
* F0 / F = the same with 6 % instead of 4 % and no 60 % cap, without / with events ("full" profile).
* BTC = A or F on (1-b) of the account, b = trend share x min(25 %, 0.5 %/sigma30) in Bitcoin.

## Sets
T2 1999-2010 synthetic 3x, T1 2010-03..2015-12, T3 2025-01..2026-03 (TQQQ/SOXL); V1 2010..2015 and V3 2025-01..2026-03 (five new pairs).

## Rules, applied in this order. "Equal volatility" = base shrunk to the volatility of the candidate in that set
1. Risk layer (C2 against base): adopt if the 1 % CVaR is better in at least 4 of 5 sets, the worst day is better in at least 4 of 5 sets, the average Sharpe difference over the 5 sets is at least -0.05, and at most one set is worse than -0.15. The same rule decides F0 for the "full" profile; if F0 fails, "full" stays base.
2. Events: adopt if the extra return is positive in 1999-2015 and in 2025-2026, the holiday part and the FOMC part are both positive over all sealed years, and the Sharpe gain of A over C2 over all sealed years is at least +0.05. If this fails, C2 is shipped without events.
3. Bitcoin: offer as an option if the leg is positive after cost over 2025-01-01..2026-12-23 and the Sharpe of A in T3 does not fall. Otherwise leave it out.
4. Cost check: A at 2x cost must not have a lower Sharpe than base at 2x cost over all sealed years.

Not a goal of this round: a higher daily return. The unlevered system holds less, so the average daily return falls.

## Expected from 2016-2024 (in sample)
base 0.310 %/day, Sharpe 1.67, DD -36.6, worst -15.8 | C2 0.198, 1.75, -23.6, -6.7 | A 0.221, 1.91, -22, -7.0 | F 0.297, 1.78, -36, -10.2 | A+BTC 0.249, 2.22, -19, -7.0

## SHA-256 of the files in research/us3
    c8fe278521475b8094f3924098c69188be7d5d5d27904100eda26a1d221f3e2b  bv.py
    d5cd889d3195d6aa95072759158459ceb80c9edca5efe07881c477e51c876962  bx.py
    7d4066a86d0a8866e07b2d29057f40696103b332aa07279b414336326ee6706a  cal.py
    4ff4dfa59f3c234aab68ca2c45c556eb1f7307dcc00104eb0b771cc2552bb61e  comb.py
    c7894ea90a9e8c9475f569869fbc7e4222bb645a7a5f41c4ff3ac467f45c627f  comb2.py
    692d16d76b2ae271d8fd9fc191e5efdf617db6602f191474fc403217f1b8e718  day_only.py
    5c9dce59288a56ee1109fde2e4856064ea75b588b6010b5a5c5508bb499eb391  e3.py
    e63c8e6abef5e34791b7a44255eae6648363f29386c04daeaf46458ceb6b6904  fomc.py
    967942b2629110b4a58d862e347fc7cd894cdf0a614fe91fb5583638a2b3db81  fomc_vol.py
    613b625c0685ec13d0500b29cc18f7dbf04b6da6a9490f97188aa8873e2d0a1c  open5.py
    a8c1c46a92991b1e384fa1e7197bcb98a910bdbe8e25c0f71e2d041fff2f9511  sm.py
    3b2e4e528a8df4b6ac94e51ec036e514d8bc75f8c2b278b2a9b97cee290a65e2  strat_anatomy.py
    bffd8bffd8f5541f81b7336a1f3f491dfefd3c02e810ff039c4902b37079c225  strat_calendar.py
    f0695c917ee0132bc4c5974b69216bff6a09ddc7559e59223d02b8589c035e34  strat_diversify.py
    488f41f5cc83dce1238affac7aaae48d114951d17f38480e478acea307396e99  strat_model.py
    5afa2c4a5ecdca584c72e91afcbb7bb1584b179c4445a9a52718052a30230eac  strat_risk.py
    e8316bc75fb4bd67da0de4fde22c99d26b7a9f067386534478f593440c8e548e  strat_smooth.py
    d7f4edb7dd46ee4a712f735ef386eb67c0ced368a8a2ad38bd6ed599a2355a3a  v3.py
    a39bdb4a7901338afcdc9605ead6b16d02376f2cfdf2b763576fd2309d3fde65  world_ibs.py

## Correction added on 2026-12-24, after the opening (nothing above was changed)
* The five "new" pairs were not untouched: older versions of the dip rule had been tried on these funds in 2016-24 and 2025-26. Only V1 (2010..2015) was unopened.
* Rule 4 names A. A had failed rule 1, F was shipped in commit 06b1bda without this check, and F fails it (Sharpe at 2x cost 0.34, base 0.42). See `../us3/NOTES.md` for what replaced it.
