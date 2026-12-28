# Freeze 12: forward test of the far sell order for PAXG on Kraken, from 2026-12-29

Written on 2026-12-28, before the result of Freeze 11 was known. Script: `scalper/paxg/kraken.py`, rule: `rule11.py`, unchanged (hashes in HASHES12.txt). Kraken's public trades are read afterwards, always from the first day. No orders, no account.

**Two main lines**, 1,000 USD, careful (3 s delay, 15 % of the volume above our price): once with Kraken's volume tiers, once always at .40/.80 %.

**Verdict**, extra over holding, on the first 182 days (2026-12-29..2027-06-28):
* passed: both lines have a mean above 0, t by week of at least 2, still above 0 without the best 3 days, no day at or below -5 %, no trade left out for missing data;
* failed: one of them has a mean of 0 or less, or a day at or below -5 %;
* anything between: unclear, judged once more by the same rule on the first 365 days (to 2027-12-28). Then everything but "passed" is failed. Later days never count.

**What to expect:** the auditor's estimate for 1,000 USD is +.03 to +.07 %/day, 10-20 USD a month, with one month in three without any trade. A half-year with no sweep at all would be a mean of 0 and counts as failed: March to July 2026 was such a time. .3 %/day is not expected.

**What it cannot show:** whether our order would really have stood first in the book, whether Kraken takes the pair out of its order book (it did that to 176 thin pairs in November 2026), and what happens when the exchange stops. If PAXG/ETH stops trading, the test ends as failed.

**Note, 2026-12-28, after Freeze 11 was known and before the first day of this test:** the running time in the help text was corrected and a harmless warning for very short periods was silenced; the hash of `kraken.py` was renewed. Rule, lines and verdict are untouched. Tried online on 2026-12-03..05: same trades as the stored data.
