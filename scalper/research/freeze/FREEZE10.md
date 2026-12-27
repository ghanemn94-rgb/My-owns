# Freeze 10: forward test of PAXG alone, from 2026-12-28

Every PAXG price up to 2026-12-26 has been used. The only clean test left is on prices that do not exist yet. Script: `scalper/paxg/forward.py` (hash in HASHES10.txt). It needs no server: public files are read afterwards, always from the first day.

**Rules under test** (hold PAXG; one sell limit above fair value, one buy limit at fair value; coin only, own money):
* 60/0, the rule that worked in 2020-2025 and died in July 2025. Expected: a small loss against holding. It is watched in case the old market comes back.
* 200/0, the far order. Expected: 0 to +.013 %/day over holding, a few trades a year. Found on used data.

Fair value: XAUUSDT perpetual (day and night) times the slow premium (half-life 1440 open minutes). "careful" = 15 % of the volume that trades through the price, 10 bp a side, orders one minute older. A fill is only possible at a price that traded in that minute.

**Verdict**, fixed now, on the careful version and on the first 182 days only (2026-12-28..2027-06-27):
* "reached .3 % a day": mean at least .30 %/day, t of the mean above 2, and more than holding.
* "better than holding": extra over holding positive with t above 2.
* anything else: failed. Results before day 182 are information, not a verdict.

**What to expect:** neither rule is expected to reach .3 %/day. With so few trades the far order will probably stay unproven after 182 days. Two rules are tested, so one lucky t of 2 is weak evidence.
