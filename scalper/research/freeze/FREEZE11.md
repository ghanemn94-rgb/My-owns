# Freeze 11: PAXG alone, the far sell order on Kraken

Written on 2026-12-28 before anybody looked at Kraken's PAXG trades of 2019-11-01..2024-06-30 (the files were downloaded by a script that prints only counts and lie in a sealed folder; Kraken's PAXG prices of that time were never used in this project. Known from outside: Binance's PAXG price since 2020-08-28 and the gold price).

**Rule** (`rule11.py`, hashes in HASHES11.txt): the account holds PAXG and nothing else. Up to 3,000 USD of it rests as one sell order in PAXG/ETH, the rest as one sell order in PAXG/USD, both far above fair: fair x (1 + all fees of the round trip + 1.00 %). Fair comes from Kraken alone (highest PAXG/USD print of the last 300 s / last ETH/USD sell print), renewed every 10 s. When a careless buyer pays that price, the ETH is sold at once and the same ounces are bought back in PAXG/USD, for the first 10 minutes only without a loss. Seven numbers, all on flat ground; found on 2024-07..2026-12, about 450 settings tried there.

**How it was found:** round 5 found the fixed 2.5 % order (one clean look at 2026-07..12: passed; the design year fell apart on 10 October 2025). Round 6 repaired it on the same, used data. A second person rebuilt it from the text (137 of 138 fills the same) and found two faults of the code that would have flattered the old years; `rule11.py` is the repaired copy.

**Known data, 1,000 USD, extra over holding:** careful with fee tiers +.099 %/day, careful at the dearest fee +.051, central +.135.

**Fees:** Kraken's table of December 2026 for all years, because the question is what the rule pays from now on.

**Verdict, fixed now.** PASS only if BOTH main lines (1,000 USD, careful: 3 s delay, 15 % of the volume above us; once with fee tiers, once always at .40/.80 %) over the whole time have: mean above 0; t by week at least 2; still above 0 without the best 3 days; no day below -5 %; no fill left out ("missing" 0; if not, load more and run again). ".3 % a day reached" only if the careful line with tiers is at least .30. Everything else in the output is a side result and will not be chosen afterwards.

**What thin markets do to this test, fixed now:** in the old years Kraken had few PAXG/USD and ETH/USD prints. The same edge measured through such thin prints comes out at one half to one third (tested by thinning the known data). So a small positive number is what a working rule would show. A year counts as "not testable" if a fresh PAXG/USD price existed less than half of the time. Losing days of -2 to -3 % are expected there.

**My prediction:** careful with tiers +.01 to +.06 %/day, dearest fee 0 to +.03; t near 2, so it can fail. .3 % a day will not be reached.
