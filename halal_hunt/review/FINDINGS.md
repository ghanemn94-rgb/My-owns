# Independent reviews, full findings

Two audits before the sealed periods were opened, three reviews after. Everything the three later reviews varied was run after seeing the result: those are checks, not rules.

## Before opening: listing news

I assumed a mistake and found several, but none changes the outcome. Both candidates fail the design gate by a wide margin, and the errors I found made them look better than they are, not worse.

My own simulator gives the same results as the designer's to the cent: every trade, every daily account value, and all of the main report-card numbers I recomputed.

**The three points that matter**
1. **Stamps before mid-2020 are not public times.** For Binance listings from 2018 to June 2020, the site stamp lies 1 to 5 minutes before the news was public. The rule therefore started buying before or while the news came out.
2. **The FIL opening time was read wrongly.** The table says 14:45; the announcement prints 17:00.
3. **The fill rule is looser than the protocol.** The code buys for 5 minutes; PROTOCOL.md allows one minute, then the rest stays cash.

**After fixing points 1 and 2**
| | 5-minute fill | One minute (protocol) | Gate |
|---|---|---|---|
| N1 per day | 0.051% | 0.028% | 0.30% |
| N2 per day | 0.068% | 0.047% | 0.30% |
| N1 median of neighbours | 0.047% | 0.025% | 0.15% |
| N2 median of neighbours | 0.062% | 0.043% | 0.15% |

These are in-sample numbers and no evidence of future profit.

**The claim that no choice among these events reaches 0.30% holds, and I tested it more strictly.** I gave a $50,000 account perfect knowledge of the winners, the best exit minute within 7 days, cash never tied up and no cap on sales. It still makes only 0.239% a day with 5-minute fills and 0.295% with 30-minute fills. This covers only the events with price data. The track fails because too few dollars can be bought and there are too few events, not because of the exit settings.

**Clean checks:** no look-ahead in the rule code, no sealed data read by the design code, Gate volumes exact, and no sign that coins were reclassified after seeing results.

By the protocol, the sealed period should not be opened for a pass claim. If the lead wants the one-time information run, first settle the open points listed under findings.

My simulator uses a global minute clock and a buy/hold/sell state per order. It was written from the protocol and the rule text and imports nothing from lib.py or candidates.py. It covers 2018-01-01 to 2024-12-31, 2,557 days, $50,000.

**N1_binance_listing (57 trades)**
| | Designer | Mine |
|---|---|---|
| Per day | 0.054% | 0.0542% |
| Simple average | 0.059% | 0.0592% |
| Max drawdown | -8.4% | -8.39% |
| Double cost | 0.053% | 0.0527% |
| Without 10 best (by dollars) | 0.008% | 0.0083% |
| Neighbour median (25) | 0.051% | 0.0514% |
| One-minute fill | 0.029% | 0.0285% |
| No volume cap | 0.23% | 0.2298% |

Final value is $200,056 in both. All yearly results and trade counts are the same.

**N2_listing_plus_strong_reaction (92 trades)**
| | Designer | Mine |
|---|---|---|
| Per day | 0.072% | 0.0716% |
| Simple average | 0.077% | 0.0771% |
| Max drawdown | -7.0% | -7.01% |
| Double cost | 0.069% | 0.0685% |
| Without 10 best | 0.037% | 0.0365% |
| Neighbour median (162) | 0.066% | 0.0663% |
| One-minute fill | 0.048% | 0.0478% |
| No volume cap | 0.34% | 0.343% |

Final value is $311,648 in both.

- **Best grid variant:** designer 0.080%, mine 0.080%. I count 124 trades against 125 because I also apply the broken-price check. Its drawdown is -28%, which the report does not mention next to the 0.080%.
- **Event study:** all eight rows of the main table match to the printed decimal.

**With the relay stamp before 2020-06-15 and the FIL opening at 17:00**
| | N1, 5 min | N1, 1 min | N2, 5 min | N2, 1 min |
|---|---|---|---|---|
| Per day | 0.0509% | 0.0276% | 0.0683% | 0.0469% |
| Double cost | 0.0491% | 0.0267% | 0.0650% | 0.0445% |
| Without 10 best | 0.0021% | 0.0012% | 0.0330% | 0.0157% |
| Max drawdown | -13.4% | -3.2% | -9.7% | -5.4% |

Without a volume cap, the corrected figures are 0.126% for N1 (reported 0.23%) and 0.239% for N2 (reported 0.34%).

**Leg 2 of N2 alone:** 0.039% a day over 35 trades. It is negative (-0.006%) without its ten best trades, and the median of its 54 neighbours is 0.033%.

**Look-ahead test**

**Result: no look-ahead in the rule code or in the event table.** The only future-like information is the wrong public stamp before mid-2020, which is a data problem.

**A. Nonsense after the entry.** For every event, all bars from the first fill minute on were replaced by random values. The order tables of both candidates stayed identical (59 and 94 orders). As a control, starting one minute earlier did change leg 2, so the test can detect a problem.

**B. Cut at 13 moments.** I cut the data at 13 times between 2018-06-01 and 2024-12-05, several of them in the middle of a trade, and replaced everything after the cut with nonsense. That is 26 runs for the two candidates. Orders, buy fills, decided exits, closed profits and daily account values before the cut never changed.

**C. Event table rebuilt from old posts only.** I rebuilt it from posts dated before 2019-07, 2021-05, 2021-12, 2023-01 and 2024-06. All allowed rows older than 31 days before the cut had the same stamp, kind, opening time and flags. Only the name of the source differed in up to 8 rows, where two relays share the same second.

**Sealed data in the design code.** No design script reads the _sealed folder. The only sealed call is a test that the lock refuses, and it does.

**Dry run of candidates.py**
- I moved the 2021-2022 design data forward by 1,461 days into a scratch folder and ran the unchanged code with sealed=True. Trades (28 and 41) and final values equal the design run.
- For the real sealed files I checked structure only: same columns and types, 1,997 rows, 439 usable, no missing or non-finite bars for the 11 N1 rows and 161 leg-2 rows.
- I also read the stamps and printed opening times of the 11 N1 rows, and the airdrop text of one of them. I saw no sealed price, return or outcome.

My code is in news/audit/ (mysim.py is the simulator, corrected.py the corrected report card). I committed nothing and changed no designer file.

- **fatal.** Neither candidate meets the design gate of PROTOCOL.md. The designer states this openly and I confirm it with independent code. The upper-bound test shows that these events cannot reach the target for a $50,000 account at 5% of volume. **Effect:** Best candidate 0.072% a day (0.068% corrected, 0.047% with the protocol's one-minute fill) against 0.30%. Best neighbour median 0.066% against 0.15%. The upper bound with perfect foresight is 0.239% with 5-minute fills. No pass claim is possible for track N.
- **serious.** Binance site stamps from 2018 to about 2020-06-15 are not public times. Every relay came 54 to 300 seconds later. In 11 of these events (AE, ZIL, GNT, CVC, THETA, IOTX, NAS, TFUEL, XTZ, NKN, ARPA) the market showed no reaction before the first buy minute began. For example, CVC was stamped 08:22:59, the first relay came at 08:24:07, and the price first moved in minute 08:25. The rule thus started buying before or while the news became public. From 2020-06-22 on, the relays agree with the site within about 5 seconds, apart from two slow relays in 2024 where the market itself moved at the stamp. The designer disclosed the weak stamps and ran one stress test, but left the main figures and the event study uncorrected. **Effect:** With the volume cap the effect is small, because almost nothing traded before the news: N1 0.0542% to 0.0516%, N2 0.0716% to 0.0690%, and N1 in 2018 turns from +4.3% to -8.6%. Without the cap, N1 falls from 0.230% to 0.145% a day. The raw effect is overstated: the 1-hour average for Binance listings is 5.0% instead of 8.9%, the median 2.2% instead of 6.4%, and the gain to the opening 9.6% on average (median 6.0%) instead of the reported 13% (9.6%). For the 19 stored listings before mid-2020, the 1-hour average with relay stamps is -0.1%.
- **serious.** The fill rule in lib.simulate does not follow the binding protocol. PROTOCOL.md allows 5% of the first full minute's dollar volume and leaves the rest in cash. The library keeps buying for 5 minutes. The designer disclosed this but used the library version for the headline numbers. **Effect:** With the protocol's rule, N1 is 0.0285% and N2 0.0478% a day; with corrected stamps as well, 0.028% and 0.047%. The headline numbers are 1.5 to 1.9 times too high by the protocol. The rule must be fixed before any sealed run.
- **serious.** The opening time of FIL (2020-10-15) is parsed wrongly. The parser took 14:45, which is the estimated mainnet block time. The announcement prints the opening of trading as 17:00 UTC. The report wrongly explains this as 'the first announced time'. I read the opening times in the announcement text of all 58 N1 events from 2018 on, and this is the only wrong one. OP really was delayed (printed 04:00, opened 08:00). **Effect:** The FIL trade becomes -45.7% instead of -12.1%. N1 falls from 0.0542% to 0.0536% a day and its drawdown grows from -8.4% to -11.2%. N2 falls from 0.0716% to 0.0710%. Without the cap, N1's drawdown goes from -20% to -51%.
- **serious.** The sealed set holds a different kind of event for N1, seen from row counts and times only. The rule can look at 11 rows (7 in 2025, 4 in 2026), and 8 of them are HODLer Airdrop listings. All 58 design events are ordinary listings; none is a HODLer event. One sealed row (2026-06-30) also has a parsed 'opening' of 2026-06-22 00:00, which is the airdrop snapshot date, because the text prints no opening time. **Effect:** The code would silently skip the 2026-06-30 event, while the rule text says to assume the stamp plus 240 minutes. A sealed run of N1 would rest on at most 11 trades and would mostly test a type of event the design never saw. It could give no reliable answer either way.
- **serious.** Price coverage has a survivorship gap that the report does not mention. Of 125 allowed first Binance listings of kind 'list' since 2018, 64 are marked 'no earlier market found'. KuCoin's public API refuses pairs it no longer lists: I tested FTM, VIDT and AERGO and got 'Unsupported trading pair'. Several others (NANO, XEM, STEEM, SYS and more) traded elsewhere earlier, by my general knowledge, not by a check. Bittrex, Poloniex and Huobi are not covered either. **Effect:** The figure of 8.4 N1 events a year is too low, and N1 is measured on roughly half of the listings. The direction of the bias is unknown. Because the hold is at most a day, it should be moderate. It cannot be repaired from the stored data, so the ceiling statements apply only to events with price data.
- **minor.** Leg 2 of N2 (reaction 15% to 30%, 60 minutes, 10% trail) was chosen after about 1,150 grid runs. The designer says so. **Effect:** Alone it makes 0.039% a day over 35 trades, and -0.006% without its ten best. The median trade is +1.3% with the cap. Its setting ranks 12th of 54 neighbours (median 0.033%), so it is not an extreme pick, but it adds little that can be relied on.
- **minor.** The profit is concentrated in 2021 and in a few trades. **Effect:** The three best trades make 50% of N1's profit and 32% of N2's in the corrected run. Without the ten best trades, N1 makes only 0.002% a day. In 2024, N1 lost about 1% to 2% in every 5-minute-fill version.
- **minor.** For N1 events whose text says trading is already open (AE, GNT) or prints no opening time (ZIL, DATA), the rule assumes an opening 240 minutes after the stamp. DATA, for example, opened on Binance after 82 minutes, so the coin was held through the opening. **Effect:** Four thin trades in 2018. It is not look-ahead, but it does not match the stated reason for the rule (sell before the opening).
- **minor.** candidates.n1() crashes with KeyError('event_id') if no order qualifies, because an empty table without columns goes to simulate(). N2 handles this case. **Effect:** No effect on design. The sealed set has 11 rows to look at, so a crash is unlikely, but it is a one-line fix.
- **minor.** classify.py says it was written before any price was downloaded. In fact the first price files were saved at 23:00 and the file was last changed at 23:24. The first script that computes returns dates from 00:21. **Effect:** I found no sign that coins were reclassified after seeing results. 56 of the 58 N1 coins get their status from halal_crypto_spot/universe.py (2026-12-21) or are plain layer-1 coins; NU and KEEP were added in this track. The wording should be corrected.
- **minor.** Checks that found no problem. (1) Gate minute volumes equal Gate's own daily candles on all 8 days tested (ratio 1.000), so trades are not counted twice. (2) Time zones are right: from mid-2020 prices jump in the minute of the stamp, and printed openings match the bot's sighting within 1 minute in 51 of 53 cases. (3) 31 of the 35 leg-2 events were seen by at least two relays, mostly within seconds. (4) The only listing removed for a wrong coin is STX on Gate. (5) Shared cash and the 5% cap are respected on both sides. Gap: Upbit's notice site refused automated access (403), so I compared Upbit stamps between relays only. **Effect:** No effect on the numbers.

## Before opening: Saudi market

NO CANDIDATE PASSES. The designers' numbers are correct, but all four rules make about 0.09-0.11% net a session in design against the 0.30% required. The sealed period of track S should not be opened for a pass claim.

I rebuilt all four rules and the account from the protocol and the rule texts, without using lib.py. All four reproduce to within 0.0004% a session. No look-ahead or impossible fill was found in any of them. The errors I did find move the results by about 0.01% a session at most; heavier fill and holding assumptions move them more, but never near 0.30%.

GATES (design period, my numbers, % a session)
| Gate | a1 | a2 | b1 | b2 |
|---|---|---|---|---|
| Base cost, at least 0.30 | 0.103 FAIL | 0.091 FAIL | 0.107 FAIL | 0.109 FAIL |
| Double cost, positive | 0.091 pass | 0.085 pass | 0.089 pass | 0.085 pass |
| Without best 10 trades, positive | 0.070 pass | 0.051 pass | 0.089 pass | 0.094 pass |
| Median of 60 neighbours, at least 0.15 | 0.082 FAIL | 0.080 FAIL | 0.101 FAIL | 0.105 FAIL |

In 2,000 resamples of 20-session blocks per rule, none reached 0.30%. The 95% range is about 0.04 to 0.17 for every rule.

RECOMMENDATION
1. Freeze nothing for a pass claim.
2. If the lead uses the protocol's single information run, use b2_ml_buffer_market (highest design figure) and a1_wide_range. a1 is the best rule built on a different idea: it uses no model and no outside data, and it is the only one of the two that stays positive under the pessimistic fill. b1 has the same scores as b2, and a2 has the same market phase as a1, so neither adds a separate test. Neither recommended rule meets the gates, and the result must be marked as information.
3. For that run, pass an `end` row. The sealed panel runs to 2026-12-27 and the protocol's period ends on 2026-12-24.
4. Count trades still open at the end when removing the ten best trades. The trade list of lib.py leaves them out.
5. Do not repair the small bugs after the sealed data has been opened.

What a user could expect, judged on design data only: with settings chosen each year from the past alone, family A made 0.060% a session and family B 0.132% in 2012-2020, with fresh money each year. Even this flatters the rules, because the ideas themselves were found with the whole period in view.

Figures are net % a session, compounded, 0.20% a side, $50,000, 2010-03-01 to 2020-12-31. Order: designer / mine.

**a1_wide_range**
- Base 0.1029 / 0.1029. 2010-16 0.100 / 0.0999, 2017-20 0.108 / 0.1080.
- Simple average 0.1117 / 0.1117. Drawdown -29.1 / -29.1. Double cost 0.0908 / 0.0908.
- Without best ten 0.0709 / 0.0697. The gap is trades still open at the end, which lib.py leaves out.
- Neighbour median 0.0837 / 0.0820. Trades 1083 / 1095 (12 still open).
- Every calendar year is the same.

**a2_cheap_beta**
- Base 0.0916 / 0.0913. Simple average 0.0999 / 0.0997. Drawdown -35.0 / -35.0. Double cost 0.0858 / 0.0854.
- Without best ten 0.0564 / 0.0513. The trades open at the end hold gains worth 54% of the account.
- Neighbour median 0.0846 / 0.0803. Trades 668 / 679. The rest of the gap probably comes from the order in which equal scores are taken.

**b1_ml_buffer**
- The frozen file was run again and gave exactly the designer's saved scores. My account on them: base 0.1074 / 0.1074, simple average 0.1147 / 0.1147, drawdown -38.1 / -38.1, double cost 0.0886 / 0.0886, without best ten 0.0888 / 0.0888.
- Neighbour median 0.101 / 0.1007. Fresh $50,000 in each part 0.121 and 0.178 / 0.1205 and 0.1784.
- With my own rewrite of all 96 facts, corrected outcomes and my own training: 0.1071.
- Five other random seeds: 0.105 to 0.110.

**b2_ml_buffer_market**
- Base 0.1093 / 0.1093, simple average 0.1147 / 0.1147, drawdown -32.4 / -32.4, double cost 0.0847 / 0.0847, without best ten 0.0936 / 0.0936.
- Neighbour median 0.1082 / 0.1046. My grid is wider and also moves the market-state strength and the entry level.
- With my own facts and training: 0.1050. Five other seeds: 0.102 to 0.111.

**Comparisons (mine)**
- Random halal shares in a1's market phase, 12 places, 30 seeds: median 0.065, best 0.082 (designer: 0.067 and 0.081).
- Random halal shares without the phase: 0.010.
- On an invented sealed set, my account and lib.py agree exactly for a1, b1 and b2. For a2 they differ by at most 1.3% of the account.

**Look-ahead test**

PASSED, no look-ahead found in any of the four rules.

1. **Files cut at a date.** I cut the panel, the TASI file and the outside data themselves, then ran the unchanged candidates files on the cut files. Every score and exit up to the cut was compared with the full run, not only the last day.
   - a1 and a2: 8 cuts (2010-05-26, 2011-08-07, 2012-06-16, 2014-12-01, 2016-10-19, 2018-06-10, 2020-03-09, 2020-08-20). 0 values changed.
   - b1 and b2, with full retraining: 3 cuts (2012-06-16, 2016-10-19, 2020-03-15). 0 of up to 528,766 values changed.
2. **Longer gap before each yearly refit** (60 sessions instead of 12): b1 0.1086, b2 0.1080. So the result does not come from training outcomes that overlap the traded days.
3. **Oil and US data in b1 and b2.** Only bars dated before the session are used. Six known closes, such as the S&P 500 on 2020-03-16 and Brent on 2020-03-09, sit on the right dates. Without any outside data b1 makes 0.1088 and b2 0.1049.
4. **Price unit changed at random for each share,** which would expose use of later bonus issues. a2 does not change, a1 changes in 1 exit value, and b1 and b2 move only through rounding in tied ranks (see findings).
5. **Design rows of the sealed panel.** All rows before 2021 equal the design panel, except one dividend of a property fund that no rule trades. So the models retrained in the sealed run see the same past.
6. **Dry run on an invented sealed set** (random walks for 2021-2026, 84 new codes, missing index rows, dead shares). Both candidates files run unchanged. All equity values are finite, and the design-row scores are identical to the design run. The rules lose 0.016-0.043% a session at base cost and 0.037-0.092% at double cost, as random prices should. The real _sealed folder was blocked by a hook during this test.

Code: saudi/audit/ (aud.py account, rules_a.py, feats_b.py, lookahead.py, dry_sealed.py, stress.py, stress_b.py, seeds.py, nested.py, data_checks.py, events.py, ext_timing.py, rawlevel.py, unit.py, same_design_rows.py, last.py, cmp_b.py, acc_b.py).

- **fatal.** No rule meets the selection gates. All four fail the 0.30% gate and the neighbour gate (at least 0.15%). **Effect:** Base results are 0.091 to 0.109% a session and neighbour medians 0.080 to 0.105%. None of the 594 settings tested for family A or the 240 for family B passed 0.15%. The best were 0.103 and 0.119. Under PROTOCOL.md the sealed period cannot be opened for a pass claim.
- **serious.** Fragile execution. b1 and b2 lose money when each trade is filled at the worse of the open and the day's average price. That fill costs about 0.50% more for a buyer and 0.42% more for a seller, on each trade. **Effect:** Under that fill: a1 0.067, a2 0.072, b1 -0.032, b2 -0.040. With one full tick lost on each side: 0.089, 0.082, 0.076, 0.071. With half a tick: 0.095, 0.087, 0.097, 0.095. With the signal used one session late: 0.089, 0.080, 0.079, 0.079. At the day's average price a1 makes 0.098 and a2 0.087. The edge is real on paper but close to the cost of trading it.
- **serious.** Best-variant selection. A tried about 87,700 comparisons and B about 2,580 settings, and all four rules were picked with both parts of the design period in view. **Effect:** Choosing the setting each January on past data only, then trading one year with fresh money, 2012-2020: family A 0.060% a session, family B 0.132% (2017-20: 0.095 and 0.115). The median of A's 594 settings is 0.036. One choice on 2010-16 gives 0.117 (A) and 0.129 (B) in 2017-20. The B figure confirms the designer's own 0.129. The ideas themselves were still found with the whole period in view, so these remain flattering.
- **serious.** A few months carry most of track A. Most of a1 and a2 is market timing around panics and the 2020 rebound. **Effect:** Without the best 12 months: a1 0.020, a2 0.024, b1 0.057, b2 0.058. In 2017-19, a1 made -2.8%, +28.5% and +0.8% a year. Random halal shares in the same phase already make 0.065 of a1's 0.103.
- **minor.** Rights issues. The panel gives a holder the full value of the rights. a1 held 4061 through a rights issue in October 2020 (67% of the holding's value) and 6050 in September 2011 (50%). b1 and b2 held no share through one, and a2 held one small one. **Effect:** If the rights had been worth nothing to the holder: a1 falls from 0.103 to 0.095 (2017-20 from 0.108 to 0.094), a2 from 0.0913 to 0.0909, b1 and b2 do not change.
- **minor.** Bug in design_b/feat.py, target(): the running sum of dividends starts with a missing value for every share listed after January 2009. Dividends are therefore left out of the training outcome for those shares. **Effect:** 1,214 of 342,945 training outcomes are too low by 2.3% on average (41 shares, which make up 21% of the universe rows). Account profits are not affected, because the simulator pays dividends correctly. With my own facts and corrected outcomes: b1 0.1071 instead of 0.1074, b2 0.1050 instead of 0.1093, which is within the spread of random seeds.
- **minor.** Bug in candidates_b.py, forecast(): the logarithm is taken twice when the market index for b2's state is built, so the code differs slightly from the rule text. **Effect:** The market state differs on 8 days in the design period. With the state as written in the text b2 makes 0.1096 instead of 0.1093.
- **minor.** b1 and b2 are not exactly reproducible when the price unit of a share changes. Returns that should be equal differ in the 15th digit, so ties in the daily ranks break differently and the trees change. The sealed panel uses another price unit than the design panel. **Effect:** Not a leak: the raw facts move by less than 1e-10. After a random change of unit b1 makes 0.1036 and b2 0.1143, about the same as a change of seed. Rounding returns to nine digits before ranking would cure it, but it should only be done before the freeze.
- **minor.** Designer A's oil files are dated wrongly. In design_a/get_ext.py the current winter clock offset is applied to summer bars, so 66% of the Brent and WTI bars are dated one day too early (every bar from April to September except a few in July). That is one day of look-ahead. The S&P 500, VIX and EEM files, and all of designer B's outside data, are not affected or were found correct against known closes. **Effect:** a1 and a2 use no outside data, so their numbers do not change. A's oil studies and the boosting model that was fed Brent (reported 0.110 at base cost and 0.150 at zero cost, called the ceiling) used leaked data and may be too high. I did not rerun them. With correct dates the correlation of the previous oil move with the opening gap is 0.27-0.30, not 0.32-0.36, and with the open-to-close move about -0.08. The negative conclusion gets stronger.
- **minor.** The trade list of lib.py leaves out positions still open on the last day, so 'without the best ten trades' misses them. **Effect:** a1 0.0697 instead of 0.0709 and a2 0.0513 instead of 0.0564. a2's twelve open trades hold gains worth 54% of the account. The sealed run must count open trades in pass condition 3.
- **minor.** The sealed panel ends on 2026-12-27, but PROTOCOL.md ends the sealed period on 2026-12-24. Also, the sealed TASI file has no row for 61 of the panel's sessions, all from 2026-10-04 on or at that end of the period as far as I checked. **Effect:** Pass end = first row after 2026-12-24 to run(). One of B's 96 facts (TASI against its 200-session mean) will use a carried value for about three months.
- **minor.** Order size against value really traded. The 1% rule uses a 20-session median, and on a few days the real value was far lower. **Effect:** b1 has 6 of 2,032 buys above 10% of that day's value (largest 64%), b2 has 3, a1 and a2 none. Also limiting each order to 2% of the trading day's own value changes nothing that matters: b1 0.1073, b2 0.1091, a1 0.1039, a2 0.0911. No rule bought at an upper-limit open. a1 has 2 buys at an open 9% or more up, still below the limit.
- **minor.** Survivorship. Every company with trades since 2010 in the official Tadawul file (to 2020-04-23) is in the panel, dead ones included. No rule held a share on the day it stopped trading for good. **Effect:** Making all six dead, merged or long-suspended halal shares worth 0 changes nothing. Random deaths at 0.4% of shares a year (roughly the historic rate) cost up to 0.001 on average. At 2% a year: a1 0.098, a2 0.088, b1 0.105, b2 0.106.
- **minor.** Halal screen. No conventional bank, insurer, property fund or closed-end fund is traded. There is no check of interest-bearing debt or interest income, which the protocol does not ask for. Twelve names with doubtful or mixed activity are kept (media, advertising, cinemas and hotels, holdings), and Tihama (4070) is among the best trades of a1 and a2. **Effect:** Without those twelve names: a1 0.102, a2 0.093, b1 0.109, b2 0.110. A scholar's list would be needed before real use.
- **minor.** Corporate actions, opens and calendar were checked and are clean. **Effect:** The exchange's own percent change agrees with the panel on 291,038 of 291,053 share-days. Four of the 15 differences are bonus issues that the official file did not adjust and the panel did. Prices drop on ex-dates by about 60-90% of the dividend. Opens differ from the official file on 1,255 of 316,609 share-days, mostly 2009-2012. Sessions number 248-251 a year with no Friday trading. The as-traded price level is on the tick grid for 90-99% of prices, and a random 20% error in it changes a2 only from 0.091 to 0.082-0.091 or so.
- **minor.** Access to _sealed. The design folders and candidates files contain no read of sealed data without the HUNT_UNLOCK guard, and the designers' scratch folders show only a mock built from 2019-2020 data. The data builder reads bonus and split ratios dated after 2020 from _sealed to restore as-traded prices, and one of its scratch scripts printed the product of those ratios per share. Designer B wrote the sealed outside-data file and printed counts and the last date. B also disclosed reading scout/NOTES.md, which quotes published 2021-26 outcomes of IPOs and token sales. **Effect:** No effect on any rule found. File access times cannot prove that nobody looked, because this disk records only the first read after a write. My own access: column names, shapes, dates and finite counts, and the pre-2021 rows of the full panel. I saw no sealed price, return or outcome.
- **minor.** My own slips. A text-format error and a column-type error stopped two scripts and were fixed. The first random-death table showed only the median, which hid that most runs met no death, so I added the count and the mean. During the selection test three of my processes ran at once for a short time, above the limit of two. **Effect:** None on the results reported here. My tests added 594 + 240 settings, 240 neighbours, 5 other seeds, one longer training gap and one model without outside data. None was used to choose a rule.

## After opening: replication of the Saudi rules

The arithmetic holds; the case for future profit does not. With the lead's scores, a separate account engine gives exactly his figures: b2 0.0859% a session (3.60x) and a1 0.0283% (1.53x), with no day different.

I found no look-ahead in the model and no price fault behind the big trades. The ranking beat 100 of 100 placebo runs.

What knocks it down:
1. All of b2's gain came in 2021-2023. From 2024 to the end the account loses 0.0067% a session.
2. The figure depends partly on the random draw inside the trees. Six draws gave 0.046% to 0.092%, and only four of the six stay above zero at 0.40% a side.
3. It needs the exact opening price. At the day's average price it halves to 0.043%.
4. The halal screen looks at activity only. Three traded names were on Al Rajhi Capital's non-compliant list. Without the names missing from one stricter scholar's list the result is 0.046%.

b2 fails pass conditions 1 (0.30% a day) and 4 (every year positive), as the lead said. It meets all four of his 'worth following on paper' points, but the third (positive at 0.40% a side) is not robust. In a1 only the market phase works; its share ranking adds nothing.

Period 2021-01-03 to 2026-12-24, 1,492 sessions. Figures are % a session, compound, at 0.20% a side unless stated. Items marked * are extra checks made after seeing the result.

**A. Replication (lead | mine)**
| | b2: lead's scores, my account | b2: my facts + my training + my account | a1: my rules, my account | Equal-weight halal basket, my code |
|---|---|---|---|---|
| Compound | 0.08592 / 0.08592 | 0.08592 / 0.07376 | 0.02831 / 0.02831 | -0.0100 / -0.0091 |
| Simple average | 0.09252 / 0.09252 | 0.09252 / 0.08082 | 0.03151 / 0.03151 | -0.0057 / -0.0048 |
| Maximum fall % | -24.62 / -24.62 | -24.62 / -30.42 | -21.98 / -21.98 | -42.61 / -42.03 |
| Multiple | 3.602 / 3.602 | 3.602 / 3.004 | 1.526 / 1.526 | 0.861 / 0.873 |
| Trades | 1392 / 1392 | 1392 / 1369 | 622 / 622 | - |
| Without best ten trades | 0.0577 / 0.0577 | 0.0577 / 0.0400 | 0.0057 / 0.0057 | - |
| Cost 0.30% a side | 0.0535 / 0.0535 | 0.0535 / 0.0367 | 0.0213 / 0.0213 | - |
| Cost 0.40% a side | 0.0150 / 0.0150 | 0.0150 / -0.0063 | 0.0143 / 0.0143 | not published / -0.0102 |
| Largest gap between the two accounts | 0.0000% | 21.7% (daily correlation 0.895) | 0.0000% | 1.4% |

By year, %:
| | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|
| b2, lead = mine | 79.8 | 32.7 | 58.7 | 6.0 | -6.2 | -4.4 |
| b2, own training | 62.3 | 24.3 | 49.3 | 25.4 | -15.0 | -6.4 |
| b2 at 0.40% a side | 47.9 | 9.7 | 38.6 | -6.5 | -22.4 | -23.3 |
| a1, lead = mine | 7.3 | 5.4 | 45.3 | -11.6 | 17.4 | -10.5 |
| Basket, lead | 20.5 | -20.0 | 29.1 | 9.5 | -22.8 | -18.1 |
| Basket, mine | 20.5 | -20.2 | 29.8 | 9.9 | -22.8 | -17.7 |

At 0.40% a side b2's maximum fall is -53.7%.

**B. Other random draws of the same b2 model***
| Seed | 11 | 1 | 2 | 3 | 4 | 5 | Lead |
|---|---|---|---|---|---|---|---|
| Base cost | 0.0738 | 0.0457 | 0.0916 | 0.0870 | 0.0828 | 0.0867 | 0.0859 |
| 0.40% a side | -0.0063 | -0.0234 | 0.0200 | 0.0158 | 0.0161 | 0.0255 | 0.0150 |

2025 and 2026 are negative in all six.

**C. Fills, b2***
- Day's average price on both sides: 0.0428.
- Average price for buys only: 0.0421. For sales only: 0.0856.
- Worse of open and average: -0.1835 (lead -0.1835).

**D. Start date, b2**
| From | Same account | Fresh $50,000 | Fresh, 0.30% cost | Fresh, 0.40% cost | Basket |
|---|---|---|---|---|---|
| 2021 | 0.0859 | 0.0859 | 0.0535 | 0.0150 | -0.0091 |
| 2022 | 0.0559 | 0.0630 | 0.0171 | -0.0214 | -0.0260 |
| 2023 | 0.0414 | 0.0347 | -0.0022 | -0.0375 | -0.0098 |
| 2024 | -0.0067 | -0.0226 | -0.0553 | -0.0882 | -0.0481 |
| 2025 | -0.0220 | -0.0478 | -0.0780 | -0.1083 | -0.0914 |

- 2021 alone: 0.2350 a session.
- Excess over the basket after its market exposure: t = 3.9 from 2021, 0.9 from 2024.
- Gain of the five best scores over the average share in the next session, before costs: 0.44 / 0.36 / 0.28 / 0.18 / 0.10 / 0.11 points for 2021 to 2026. A round trip costs 0.40.

**E. Concentration, b2**
- Share of the log gain by year: 2021 45.8%, 2022 22.1%, 2023 36.0%, 2024 4.6%, 2025 -5.0%, 2026 -3.5%.
- Best shares: 7040 Etihad GO, 4180 Fitaihi, 2370 MESC (24% of the gain together).
- Without the best 3 shares: 0.0653 with the places left in cash, 0.0757 when other shares take them. Without the best 10: 0.0318 / 0.0390.
- Best months: 2021-06 +23.4%, 2022-08 +16.7%, 2021-02 +15.8%, 2021-05 +14.1%, 2023-04 +13.9%, 2023-12 +13.5%.
- Without the best 6 months: 0.0256 over all sessions. Without the best 12: -0.0149.
- Without the best 50 of 1,392 trades: -0.0089.
- a1: best 3 shares left in cash 0.0137, best 6 months out -0.0102.

**F. Halal, b2***
| Left out | b2 | b2 at 0.40% | a1 |
|---|---|---|---|
| Nothing | 0.0859 | 0.0150 | 0.0283 |
| 2380, 4011, 4210 (published non-compliant) | 0.0747 | 0.0036 | 0.0307 |
| 18 names of doubtful activity | 0.0885 | 0.0162 | 0.0286 |
| 61 names: no mark in Dr. Al-Osaimi's column (2026-10-26), plus 4011 | 0.0463 | -0.0215 | 0.0266 |
| Both of the last two groups (72 names) | 0.0522 | -0.0122 | 0.0275 |
| 20 random sets of 61 names | median 0.0814, range 0.0488 to 0.1036 | - | - |

**G. Blocked share-days**
- 233 in the panel from 2021 on, 185 of them halal shares.
- Opened again for fills: 0.0867. No buying for five sessions after one: 0.0867.

**H. Placebo, b2:** mine, 100 runs: median -0.0318, 95% point 0.0020, best 0.0144. Lead, 40 runs: -0.0326, -0.0002, 0.0070.

- **clean.** Replication. With the lead's scores my own rule code and account reproduce b2 and a1 to the last digit on all 1,492 sessions, including costs, best-ten removal, worst fill and every year. My own basket code gives -0.0091 against his -0.0100. **Effect:** No arithmetic or account error in the reported figures.
- **clean.** Look-ahead. I cut the panel, index and outside data at 2022-08-15, 2024-03-12 and 2026-05-20 and ran the lead's files on the cut data. No score, buy or sell signal changed (up to 395,890 values per table). In every yearly refit the last training outcome ends before the refit date, even with a reopening ten sessions late (for 2021: 2020-12-31 against 2021-01-03). **Effect:** The model does not see the future through its rows or its training.
- **clean.** Trade prices. 1,298 of the 1,392 b2 trades could be compared with a second source (Yahoo, or Argaam where the panel is Yahoo). Eight differ by more than 0.5 points and five by more than 2. Four of those five are faults of the comparison source (Yahoo not adjusted for a capital change in 1201 and 2140, a repeated row in 1830 and 2200). In the fifth, 4017, the panel is stale and understates the trade by 6 points. Of the 25 best and 15 worst trades, 38 match. For 1320 and 7040 the Yahoo daily row on the exit day is empty; Yahoo's hourly open confirms 1320, and 7040 rests on Argaam alone. **Effect:** No unadjusted bonus issue, rights issue, capital cut or code change lies inside any of the 40 largest trades. The gains are not made by bad data.
- **clean.** Limit opens and blocked days. Only one of 1,392 buys opened within 1.5 points of the upper limit, and it lost (4061, -27.5%). No buy decision was taken on a blocked day. Opening the blocked days, or avoiding the shares after them, gives 0.0867 both ways. **Effect:** The rule does not depend on the blocked share-days. Leaving out all 101 shares that ever had one gives 0.0187, but those shares carry 999 of the 1,392 trades, so that is a cut of the rule itself, not a data fault. It is still below the range of 20 random cuts of the same size (0.0318 to 0.0854).
- **serious.** The gain stops after 2023. The years 2021 to 2023 give 104% of the log gain. From 2024 on the same account makes -0.0067 a session and a fresh $50,000 makes -0.0226. The gross edge of the five best shares over the average share in the next session fell from 0.44 points in 2021 to about 0.11 in 2025-2026, while a round trip costs 0.40. **Effect:** The six-year average hides a fading edge. In the latest three years the rule only lost less than the market (basket -0.0481), and the excess over the basket has t = 0.9.
- **serious.** Luck of the random draw. The model uses random row and column samples. With six other draws and my own facts, b2 ranges from 0.0457 to 0.0916, and at 0.40% a side from -0.0234 to 0.0255. **Effect:** 0.086 is a typical draw, not a lucky one, but 'positive at double cost' holds in only four of six draws. That is the third condition the lead set for following the rule on paper.
- **serious.** Dependence on the opening price. With the day's average price on both sides b2 falls to 0.0428, almost all of it from the buy side. The lead's 'one session late' figure of 0.027 points the same way. **Effect:** About half of the result needs a fill at the exact open with no price effect of the own order.
- **serious.** Concentration in time and trades. Removing the best 6 of 72 months leaves 0.0256; removing the best 12 leaves -0.0149. Removing the best 50 of 1,392 trades leaves -0.0089. Removing the best 3 shares leaves 0.0653 to 0.0757. **Effect:** The gain is spread over 174 shares but bunched in a few strong months, mostly in 2021 and 2023.
- **serious.** The halal screen covers activity only and never checks interest-bearing debt or forbidden income. Al Rajhi Capital's non-compliant list for Q2 2020 names Petro Rabigh (2380), L'azurde (4011) and SRMG (4210). Its Q1 2024 list names 2380 and 4011, and 4011 still has no mark on 2026-03-31. b2 made 43 trades in the three. Sources: argaam.com/ar/article/articledetail/id/1416669, .../id/1751741 and argaam.com/company/shariahcompliantcompanies. In the stricter column of Dr. Al-Osaimi on that page (2026-10-26), 60 of the rule's halal names have no mark; 53 of the names in this group were traded, in 484 trades. **Effect:** Without the three names b2 is 0.0747, and 0.0036 at 0.40% a side. Without the unmarked names it is 0.0463, and -0.0215 at 0.40%, slightly below the worst of 20 random removals of the same size. A missing mark may mean 'mixed' rather than forbidden, and the 2026 list is applied to earlier years.
- **serious.** Pass conditions of the protocol. b2 meets 2 (positive at double cost, 0.0150) and 3 (positive without the best ten, 0.0577). It fails 1 (0.0859 against 0.30) and 4 (2025 -6.2%, 2026 -4.4%). a1 meets 2 and 3 (0.0143, 0.0057) and fails 1 and 4. **Effect:** Not a pass, as the lead reports.
- **minor.** a1's ranking adds nothing. The lead's own table shows random shares in the same market phase at a median of 0.0360 and the simple basket in that phase at 0.0370, both above a1's 0.0283. **Effect:** Whatever a1 earned comes from being out of the market in falling phases, not from choosing shares.
- **minor.** The as-traded price level after 2020 is wrong for 28 halal shares because Yahoo's list lacks some capital cuts, rights issues and bonus issues. Example: Savola is carried at SAR 6.84 at the start of 2021; the tick grid suggests about SAR 24, itself uncertain. The facts 'price' and 'tick' and the limit prices for these shares therefore contain later capital changes. **Effect:** A real leak in construction, with no visible benefit. Without the 28 shares b2 is 0.0855; retrained without the two facts it is 0.0773, within the range of the random draws. It should be repaired before any forward use.
- **minor.** For shares listed after 2020 the panel uses Yahoo only. Argaam has 8 to 93 trading days per share that the panel lacks (for example 2025-12-17 to 2026-03-05 for 6017, 4324 and 4145), and on days such as 2026-03-30 Yahoo repeats the previous row. Over the whole halal universe 0.82% of daily moves differ by more than 0.5 points between the sources. **Effect:** Noise, not a one-sided gain. Without all shares listed after 2020 b2 is 0.0854.
- **minor.** The universe file was made in 2026. All 196 codes that traded in the official 2020 file are in it, including four halal shares that ended in 2021-2026 (2002, 2210, 3001, 4010), and b2 held none of these at its end. Halal flags and sectors are one fixed 2026 judgement for all years. A company listed after 2020 and gone before 2026 would be missed; I found none but could not rule it out. **Effect:** No sign of survivorship profit. The halal flags are not what a careful buyer would have known in each year.
- **minor.** My facts differ from the lead's in only three of 96 columns (ov5, in5, m_ma, all tiny), and my training outcomes include the early dividends his lack. The scores correlate 0.986, yet the accounts drift apart by up to 21.7%. **Effect:** Small details move the result by about 0.01 to 0.04 a session, so the figure should be quoted as roughly 0.05 to 0.09, not to three digits.

## After opening: could the Saudi result be earned

No, not at the size shown. The lead's 0.086% a session reproduces exactly (0.085919%, all 1,392 trades identical), but a retail account could not have earned it.

- **Realistic result.** With sales in the opening auction, buys in the auction only as far as cash is already there, the rest bought later the same day, and real costs of about 0.30% a side, b2 makes about 0.020% a session over 2021-2026 (95% range -0.044 to +0.093). That is 1.4 times the money, not 3.6.
- **By period.** Nearly all of it came in 2021-2023 (roughly 0.09%, range 0.02 to 0.14). In 2024-2026 a new $50,000 account loses about 0.07% a session, against a loss of 0.053% for the halal basket.
- **What holds.** A market order does get the official opening price. b2 does not live on freak opens that snap back within minutes. The ranking still had a small positive value in 2024-2026.
- **What does not hold.** The 0.20% cost was too low until 2026. About a third of the buying needs money from sales in the same auction, which is only usable after they execute. Orders at the 1% limit are about as large as the whole opening minute.
- **The lead's -0.183% stress is far too harsh.** It takes the worse price every time. Taking the better one every time gives +0.200%. The plain day average gives +0.043%.
- **From now on.** Expect about zero, roughly -0.06% to +0.07% a session at today's lowest fees, and about 0.05 less with a full-commission broker. The 0.30% target is out of reach.

All my variants were made AFTER seeing the sealed result. They are checks, not rules. Figures are compound % a session unless stated.

**A. Fills at 0.20% a side, 2021-2026**
| Fill | Lead | Mine |
|---|---|---|
| Official open | 0.0859 | 0.0859 (20 different start days: 0.078 to 0.088, mean 0.084) |
| Worse of open and day average | -0.1835 | -0.1835 |
| Better of the two (mirror of that stress) | - | +0.2003 |
| Plain day average, both sides | - | 0.0428 |
| Day average for buys only | - | 0.0421 |
| Day average for sales only | - | 0.0856 |
| Auction only with cash already there, rest at day average | - | 0.060 |

**B. Cost grid, 2021-2026 (lead: 0.20% = 0.086, 0.30% = 0.054, 0.40% = 0.015)**
| Cost a side | Official open | Day average |
|---|---|---|
| 0.10% | 0.112 | 0.076 |
| 0.20% | 0.086 | 0.043 |
| 0.30% | 0.054 | 0.005 |
| 0.40% | 0.015 | -0.036 |

**C. My cost estimate for a $50,000 account, % a side**
| Part | 2021 to June 2025 | July to Dec 2025 | 2026, broker without own commission |
|---|---|---|---|
| Commission with VAT | 0.175 | 0.175 | 0.055 |
| Half the spread | 0.07 | 0.05 | 0.05 |
| Own price effect | 0.06 | 0.06 | 0.06 |
| Total (low to high) | 0.30 (0.22 to 0.37) | 0.28 (0.21 to 0.35) | 0.16 (0.09 to 0.23) |

A broker charging full commission in 2026 costs about 0.28%.

**D. b2 at the costs in C**
| Case | Low | Middle | High |
|---|---|---|---|
| Official open, 2021-26 | 0.085 | 0.060 | 0.035 |
| Sales in auction, buys with own cash in auction, rest later | 0.057 | 0.022 (mean of 20 start days 0.020) | -0.008 |
| Both sides at the later average | 0.043 | 0.013 | -0.017 |
| 2021-23, auction plus late buys (scaled) | 0.093 to 0.141 | 0.057 to 0.114 | 0.023 to 0.086 |
| 2021-23, both sides late (scaled) | 0.076 to 0.135 | 0.041 to 0.107 | 0.009 to 0.080 |

"Later" means the first-hour average from 2024-01-23 and the day average before that.

**E. 2024-01-23 to 2026-12-24, fresh $50,000, mean of 20 start days**
| Case | % a session |
|---|---|
| Official open, 0.20% | -0.033 (spread 0.012; the lead's own account over the same dates: -0.007) |
| First-hour average both sides, 0.20% | -0.060 |
| Auction plus late buys, cost of the period | -0.072 |
| First-hour average both sides, cost of the period | -0.076 |
| Halal basket, same dates | -0.053 (2021-26: -0.010) |

**F. Order size against the opening (10% / median / 90%)**
| Measure | Value |
|---|---|
| b2 order, SAR | 44,700 / 84,200 / 148,000 |
| b2 order as % of the median daily value | 0.10 / 0.61 / 1.0 (35% of orders at 0.9% or more) |
| First minute, auction included, % of the day's volume | 0.16 / 1.1 / 4.4 (426 share-days, last week) |
| First 5 minutes, % of the day | 0.8 / 3.4 / 10 (4,782 share-days, 60 days) |
| First hour, % of the day | 10 / 24 / 44 (2024-26) |
| SAR 37,500 as % of the first minute | 5 / 46 / 464 |
| 1%-of-day order as % of the first minute | 26 / 124 / 949 |
| b2's 58 real orders, last 60 days, as % of first 5 minutes | 4.6 / 20 / 71 (at SAR 37,500: 1.4 / 10 / 39) |
| b2's 847 orders 2024-26, as % of the first hour | 0.4 / 2.5 / 8.8 |

**G. Price after the official open, %, plus = worse for a trader who comes later**
| Window | b2 buys | Buys beyond the market | b2 sales | Halal shares in general |
|---|---|---|---|---|
| First 5 min average (39 buys, 44 sales) | 0.04 | 0.06 +- 0.10 | 0.04 | -0.01 |
| First 15 min average | 0.10 | 0.13 +- 0.16 | -0.15 | 0.01 |
| First 60 min average | 0.37 | 0.33 +- 0.24 | -0.31 | 0.00 |
| First hour 2024-26 (577 buys, 579 sales) | 0.24 | 0.19 +- 0.05 | -0.06 | 0.02 |
| Day average 2021-26 (1,392 each) | 0.28 | 0.26 +- 0.05 | -0.01 | -0.01 |

Five best scores of every day, last 43 days, beyond the market: 5 min 0.005 +- 0.048, 15 min 0.07 +- 0.08, 60 min 0.19 +- 0.10.

**H. Is the fading real?**
| Test | 2021-23 | 2024-26 | Difference |
|---|---|---|---|
| b2, log % a session | 0.178 +- 0.064 | -0.007 +- 0.033 | -0.185, p 0.011 |
| b2 minus halal basket | 0.149 +- 0.042 | 0.043 +- 0.030 | -0.106, p 0.040 |
| Rank correlation | 0.040 +- 0.007 | 0.027 +- 0.007 | -0.012, t -1.25 |

- The split at 2024 was chosen after looking. Allowing for a break at any new year, p is 0.05 for b2 and 0.08 against the basket. With only six yearly figures the smallest possible p is 0.10, and that is what comes out.
- Rank correlation 2010-20 against 2021-26: 0.064 against 0.033, t -4.7. The rank correlations I recomputed by year equal the lead's (0.046, 0.036, 0.036, 0.023, 0.037, 0.020).

- **serious.** Same-auction money. The simulator sells and buys at the same opening price with the same cash. Tadawul's settlement leaflet says buying power is granted once the sale has executed, and all auction trades execute at the same moment. 31% of b2's buying by value (51% in 2024-26 for a fresh account) needs that money. Leaflet: https://web.derayah.com/wp-content/uploads/2023/08/T2_Info_EN.pdf **Effect:** Those buys must be sent after 10:00. With the rest bought at the day average, 0.086 becomes 0.060 at 0.20% a side. If they are simply not made that day it is 0.062.
- **serious.** Half of the return depends on buying at the official opening price. b2's buys are on average 0.28% dearer at the day's average price than at the open (0.26% +- 0.05 beyond the market), out of a gross trade of 0.96%. Sales show no such effect (0.01%). **Effect:** Buying at the day average instead of the open cuts 0.086 to 0.042. Selling at the day average changes nothing (0.086).
- **serious.** The 0.20% cost is too low for 2021-2025. Commission was 0.155% plus 15% VAT on all but the regulator's 0.032%, which is 0.174 to 0.178% before any spread or price effect. Ticks were a median 0.137% of the price of b2's shares until June 2025 and 0.072% after. Sources: https://www.argaam.com/en/article/articledetail/id/1387911 and https://www.argaam.com/en/article/articledetail/id/1823880 **Effect:** Middle estimate 0.30% a side (0.22 to 0.37). At the official open that alone turns 0.086 into about 0.054 to 0.060. INFO_RUN.md had already warned of this.
- **serious.** The 1% limit does not protect fills in the auction. The first minute, auction included, is about 1.1% of a day's volume at the median, so an order of 1% of the median daily value is about 124% of it. Even SAR 37,500 is about 46% of it for the typical share b2 may buy. 35% of b2's orders sit at or near the limit. **Effect:** Once the account has grown, large orders would set the opening price themselves or fill only partly. The official open is not a price such an order could count on.
- **serious.** The last three years lose money under any realistic fill. Fresh $50,000 from 2024-01-23, mean of 20 start days: -0.033 at the open and 0.20%, -0.060 at first-hour prices, -0.072 with the costs of the period. The halal basket made -0.053. **Effect:** Nothing was earned after 2023, and with realistic execution b2 was slightly worse than the basket. The lead's own account over those dates (-0.007) was on the lucky side of the start-day spread.
- **minor.** The fading is probable but not proven. The drop has p 0.011 taken at face value, 0.05 when the break could have been at any new year, and 0.08 against the basket. The rank correlation fell from 0.040 to 0.027, which chance could explain (t -1.25), but it is half its 2010-2020 level (0.064 to 0.033, t -4.7). Part of that second drop is expected, because the design was chosen on 2010-2020. **Effect:** Neither the six-year average nor the last three years alone is a fair forecast. A model in which the level drifts from year to year puts it now at about 0.01 +- 0.06 at the open and 0.20%, so about zero after realistic fills.
- **minor.** The lead's stress of -0.183% (worse of open and day average each time) is not a realistic loss. It charges an average 0.84% per buy and 0.60% per sale because it always picks the worse price. **Effect:** It should not be quoted as what a real trader would get. The mirror case is +0.200 and the plain day average +0.043.
- **clean.** The feared quirk is not there. b2's buys do not open unusually low: +0.03% against the market from the last close. The usual reversal of opening gaps explains -0.01 of the 0.26% rise. Little happens in the first 5 minutes (0.06 +- 0.10 for real buys, 0.005 +- 0.048 for the five best scores). The rise builds up over the first hour, and part of it is given back by the close (0.15% beyond the market at the close). **Effect:** Someone who buys the unfunded part within a few minutes of 10:00 probably loses less than my late-fill cases assume. The 5-minute evidence covers only 60 days and 39 buys, so this is weak.
- **clean.** The opening mechanics support the fill for a small order. Entry runs 9:30 to 10:00 with a random end within 30 seconds. Market orders count in the opening price and have the highest priority. An unmatched remainder becomes a limit order at that price, and if no price forms the market order is cancelled. The Emirates NBD Capital FAQ also offers a market order 'At the Opening'. Rulebook (2021 version, copy hosted by Argaam): https://argaamplus.s3.amazonaws.com/6bd98943-5ca9-460b-9487-9cf5f882b9ad.pdf ; FAQ: https://etrade.emiratesnbdcapital.com.sa/etrade/lib/faq.jsp?lang=eng **Effect:** A small market order entered between 9:30 and 10:00 gets the official open. The exchange takes no new orders overnight. I found no broker page confirming that an order typed the evening before is held and sent at 9:30, so plan to enter it in the morning.
- **clean.** Costs are lower now. Derayah lists zero commission on Saudi shares with regulatory fees still due (https://web.derayah.com/en/prices-fees/). A third-party review dates this to January 2026 (https://www.expatwealthplus.com/derayah-financial-review/). My 0.055% for the remaining fees is an estimate from the usual 0.155% less the broker's 0.105%. **Effect:** At about 0.16% a side with realistic fills, b2 would have made 0.070 over 2021-26 but still -0.043 over 2024-26.
- **minor.** Limits of this review. The exchange's own site refused access (403), so I used the 2021 rulebook copy and did not check later amendments. Yahoo drops the first bar's volume on many days, and some bar totals exceed the daily volume, so the auction share is a median with wide error. The auction cannot be separated from the rest of the first minute. No intraday data exists before 2024, so 2021-2023 is scaled from the day average (factor 0.65 to 1.6, measured 1.27). Own price effect is a rule of thumb, not measured. **Effect:** The direction is firm. The realistic figure is good to about +- 0.03% a session from execution alone, before market luck.

## After opening: listing news

The lead's arithmetic is right: my independent simulator gives the same figure on every line. The edge does not hold up.

- **The target is missed at every size.** N2 compounds at 0.024% a day on $50,000 and 0.243% on $1,000 (one-minute fill). The best frozen case is 0.273%, on $1,000 with a five-minute fill. Removing the volume limit altogether gives 0.285%, so shrinking the account cannot lift the one-minute rule to 0.30%.
- **A few trades carry it.** On $50,000, two trades (ESP and HYPER) made $19,218 while all 34 together made $9,663. Without the best three, no frozen case is above 0.082% a day. Without the best ten, every case is negative.
- **Part of HYPER's profit is an accident of the 5% sale limit.** The rule decided to sell at 03:20. The last 39% of the coins were still unsold at 03:30, in the exact minute another exchange (Upbit) announced the same coin and the price jumped 70%. With the whole position sold in the first minute after each sell decision, the result falls from 0.024% to 0.009% a day (five-minute fill: 0.105% to 0.073%).
- **The rule arrives after the move.** Prices now jump within about a second of the notice, and roughly two thirds of the first two-minute move is gone before the rule buys.

What holds: right coins (XION has only indirect proof), right prices, time stamps correct to about a second, and buy minutes that had enough volume for the assumed size.

Period 2025-01-01 to 2026-12-26, 725 calendar days. All figures are % a day, compound, unless stated. Everything beyond part 1 and the frozen rule's own sizes, fills and costs is a check made after seeing the result.

**1. LEAD AGAINST MINE (mysim.py copy, $50,000)**

| | N2 lead | N2 mine | N1 lead | N1 mine |
|---|---|---|---|---|
| one-minute fill | 0.0244 | 0.0244 | 0.0122 | 0.0122 |
| five-minute fill | 0.1052 | 0.1052 | 0.0504 | 0.0504 |
| double cost | 0.0200 | 0.0200 | 0.0118 | 0.0118 |
| no volume limit | 0.2849 | 0.2849 | 0.2280 | 0.2280 |
| simple average | 0.0328 | 0.0328 | 0.0126 | 0.0126 |
| worst drop % | -16.82 | -16.82 | -2.85 | -2.85 |
| trades | 34 | 34 | 10 | 10 |
| mean / median trade % | 9.35 / -0.24 | same | 22.68 / 17.00 | same |
| without best 10 | -0.0607 | -0.0607 | 0.0000 | 0.0000 |
| 2025 / 2026 % | -9.7 / +32.1 | same | +9.3 / 0.0 | same |

The largest difference in any trade or on any day is below $0.000001. With the ten best N2 orders really skipped, instead of their gain taken out, the figure is -0.067. N1's "without best 10" of zero only means that all ten of its trades were removed.

**2. N2 BY ACCOUNT SIZE**

| fill | account | base | double cost | without best 3 | best 5 | best 10 | 95% range | chance of 0.30 | simple average | profit $ |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 min | $1,000 | 0.243 | 0.231 | 0.077 | 0.015 | -0.114 | -0.024 to 0.588 | 33% | 0.333 | 4,798 |
| 1 min | $5,000 | 0.135 | 0.127 | 0.020 | -0.030 | -0.122 | -0.062 to 0.392 | 9% | 0.189 | 8,318 |
| 1 min | $10,000 | 0.075 | 0.066 | -0.010 | -0.055 | -0.120 | -0.072 to 0.244 | 0.5% | 0.101 | 7,171 |
| 1 min | $25,000 | 0.051 | 0.044 | -0.021 | -0.051 | -0.085 | -0.064 to 0.195 | 0.1% | 0.066 | 11,160 |
| 1 min | $50,000 | 0.024 | 0.020 | -0.034 | -0.050 | -0.067 | -0.062 to 0.130 | 0% | 0.033 | 9,663 |
| 5 min | $1,000 | 0.273 | 0.256 | 0.082 | 0.009 | -0.114 | -0.014 to 0.625 | 41% | 0.376 | 6,220 |
| 5 min | $5,000 | 0.244 | 0.232 | 0.072 | 0.006 | -0.119 | -0.019 to 0.586 | 34% | 0.333 | 24,364 |
| 5 min | $10,000 | 0.196 | 0.187 | 0.063 | -0.013 | -0.091 | -0.036 to 0.507 | 22% | 0.274 | 31,381 |
| 5 min | $25,000 | 0.124 | 0.115 | 0.038 | -0.008 | -0.110 | -0.052 to 0.356 | 6% | 0.162 | 36,587 |
| 5 min | $50,000 | 0.105 | 0.098 | -0.002 | -0.037 | -0.097 | -0.058 to 0.318 | 3.5% | 0.136 | 57,169 |

The range comes from 10,000 redraws in 20-day blocks. "Without best" means the orders were really skipped.
- N1, sizes $1,000 to $50,000: one-minute 0.184, 0.099, 0.053, 0.023, 0.012; five-minute 0.222, 0.196, 0.154, 0.087, 0.050. Without its best five, every size is negative.

**3. CHECKS ON N2 (one-minute fill, $1,000 / $10,000 / $50,000)**

| Check | $1,000 | $10,000 | $50,000 |
|---|---|---|---|
| as frozen | 0.243 | 0.075 | 0.024 |
| without the single best trade | 0.168 | 0.048 | -0.004 |
| without HYPER and ESP | 0.198 | 0.033 | -0.025 |
| everything sold in the first sale minute | 0.241 | 0.068 | 0.009 |
| buy at the average buy price of the first 5 seconds | 0.231 | 0.063 | 0.022 |
| buy at the top price of the first 5 seconds | 0.210 | 0.047 | 0.012 |
| buy at the top price of the minute | 0.119 | -0.006 | -0.018 |
| a fifth of the money per trade (five venues, topped up between trades) | 0.073 | 0.057 | 0.017 |
| only the trades on Binance | 0.002 | 0.008 | 0.013 |

**4. DESIGN AGAINST SEALED (one-minute fill, $50,000)**

| | 2018-24 | 2021 | 2022-24 | 2025-26 |
|---|---|---|---|---|
| N2 trades | 90 | 32 | 30 | 34 |
| average share filled | 22% | 31% | 25% | 30% |
| average trade % | 12.0 | 12.3 | 9.6 | 9.3 |
| median trade % | 6.5 | 9.9 | 3.5 | -0.2 |
| winners | 70% | 75% | 70% | 47% |
| profit per dollar put in % | 5.5 | 10.5 | 1.7 | 1.9 |
| strong-reaction leg: trades, average, median, winners | 35, 10.5%, 2.6%, 63% | 10, 10.9%, 7.7%, 80% | 19, 8.5%, 2.2%, 63% | 24, 3.8%, -2.7%, 38% |
| Binance-listing leg: trades, average, median | 55, 13.0%, 7.7% | 22, 13.0%, 10.1% | 11, 11.4%, 7.4% | 10, 22.7%, 17.0% |

| Speed and volume | 2021 | 2025-26 |
|---|---|---|
| seconds from the notice to half of the five-minute peak (median) | 7 | about 0 (-1 in 2025, 0 in 2026) |
| seconds to 80% of that peak | 28 | 0 to 0.5 |
| Binance listings: share of the one-hour peak gone at the buy | 60% | 72% |
| dollars traded in the buy minute, Binance listings | $215,000 | $58,000 |
| dollars traded in the buy minute, other three exchanges | $1,087,000 | $119,000 |

**5. SLIPPAGE AGAINST THE MINUTE AVERAGE (31 orders with every trade print)**

| | mean | median | 90th percentile |
|---|---|---|---|
| average buy price, first 5 seconds | +0.43% | -0.22% | +2.35% |
| highest price, first 5 seconds | +1.15% | +0.56% | +3.69% |
| our own order size taken from the real buys | +0.54% | -0.04% | +2.14% |
| $50,000 taken from the real buys (30 orders) | +0.80% | +0.60% | +2.91% |

- Typical distance from the minute average, up or down: 1.7%.
- 1-second bars, 13 sealed orders: first-5-seconds average +0.32% mean, -0.07% median; high +1.21% mean.
- 1-second bars, 21 design orders: first-5-seconds average +0.16% mean, +0.31% median; high +1.04% mean.
- Real single market buys on Binance in these minutes paid 0.31% over the best price at $10,000-25,000, 0.35% at $25,000-50,000 and 0.53% above $50,000.

- **clean.** Recomputation with an independent simulator. **Effect:** All headline figures, all 44 trades and both daily account curves match the lead to rounding error. The simulator reads the same stored minute bars. I therefore checked those bars against fresh trade prints for 31 of the 34 N2 trades: the buy-minute average and volume agree (MON on Coinbase is off by 0.4%, because Coinbase publishes no dollar volume).
- **fatal.** No account size from $1,000 to $50,000 reaches 0.30% a day compound with the frozen rules, at either fill or cost. **Effect:** The highest is 0.273% ($1,000, five-minute fill). Without the best three trades it is 0.082%, and without the best ten it is -0.114%. The simple daily average does pass 0.30% in four small-account cases: N2 on $1,000 with either fill (0.333 and 0.376), N2 on $5,000 with a five-minute fill (0.333), and N1 on $1,000 with a five-minute fill (0.302). Under the protocol that is not a pass.
- **fatal.** The result rests on two or three trades out of 34, and only 16 of 725 days were up days. **Effect:** At $50,000 the trades ESP ($11,166) and HYPER ($8,052) earned $19,218 against a total of $9,663, so the other 32 lost $9,555 together. Without those two the result is -0.025% a day; without the single best trade it is -0.004%. At $1,000 the single trade C (+111%) lifts the figure from 0.168% to 0.243%.
- **serious.** HYPER's profit is mostly an accident of the 5% sale limit. The sale was decided at 03:20 on 2025-07-10. At 03:30:02 Upbit announced the same coin, and 39% of the coins (63% with the five-minute fill) were still waiting to be sold in that minute, when the price went from 0.151 to an average of 0.257. **Effect:** The trade shows +34.8% and $8,052. Sold in the first sale minute it makes +7.2% and $1,653. Selling every position at once takes the $50,000 result from 0.024% to 0.009% (one-minute fill) and from 0.105% to 0.073% (five-minute fill). About a third of the lead's better five-minute figure is therefore luck.
- **serious.** Both big winners came from a second exchange listing the same coin while the rule held it: Upbit 72 minutes after Bithumb for HYPER, 18 minutes after for ESP. **Effect:** Before Upbit's notice, ESP was trading between 0.105 and 0.113 against a buy price of 0.110, so it had earned about nothing. In the design period this happened in 0 of 90 trades. The design therefore gives no basis for expecting it to repeat.
- **serious.** The Coinbase/Upbit/Bithumb leg (strong reaction) stopped working. **Effect:** Winners fell from 63% to 38%, the median trade from +2.6% to -2.7% and the average from 10.5% to 3.8%. In 2025 alone it lost $9,483 at $50,000, with 25% winners. N2 lost 9.7% in 2025, so it also fails the protocol's demand that every year be positive.
- **serious.** Machines now take the move before the rule can buy. **Effect:** On Upbit, Bithumb and Coinbase news the price had already jumped 3% about half a second before the recorded second in 18 of 22 cases. On Binance news it jumped about 2.7 seconds after the page's own release time. By the average buy price, about 65% of the first two-minute peak is gone. In 2021 it took 7 seconds to reach half of the five-minute peak; now it takes about zero.
- **serious.** The simulator assumes the whole account is ready on whichever of five venues is needed, within 60 seconds. The 34 trades were on Binance (13), Gate (11), KuCoin (6), Bitget (3) and Coinbase (1). **Effect:** With a fifth of the money on each venue, topped up between trades, no size exceeds 0.073% a day: 0.073% at $1,000 and 0.017% at $50,000 (one-minute fill). A client using only Binance would have made 0.002% to 0.032%, depending on size.
- **minor.** Minute average against a real market order in the first seconds of the fill minute. **Effect:** The average hides about 0.4% to 1.2% of extra cost per buy on average, and single cases differ by up to 11% (GPS). At $50,000 the result falls from 0.024% to 0.022% at the first-5-seconds buy price, and to 0.012% at the top of the first 5 seconds. The simulator is slightly kind here, but this is not what sinks the rule.
- **minor.** Could the size be bought in that minute? **Effect:** Yes. Our orders were 3% to 30% of the aggressive buying in the minute, 10% at the median, and that much changed hands in about 7 seconds. Thin cases exist: LA had 74 trades in the minute, ZKP 75 and C 120. Orders there were only $540 to $2,621, which is why C's +111% added just $2,904 on a $50,000 account.
- **clean.** Right coin and right price. **Effect:** 28 of the 34 trades were confirmed on a second venue in the same minutes: median gap -0.5% at the buy and 0.0% at the sale. Five more match the listing exchange's own prices or another venue. XION has no outside reference left, because Bithumb no longer lists it, but its price jumped half a second before the XION notice stamp. One price was far from the market: PROVE was bought on Binance 8% to 10% dearer than on KuCoin, Bitget and Coinbase, and it was a loser.
- **clean.** Public time of the news. **Effect:** Nine posts fetched again carry the stored times; one was a second-hand channel stored 2 seconds later. The exchange's own time printed inside the relay posts is within a few seconds of the stamp used (the KAIA match was a later update, so not usable). No trade was entered before the news was public. For Upbit I relied on the relay posts, because its own notice service refused automated access.
- **minor.** Was the venue open to a client in Saudi Arabia? This is today's terms, not proof for 2025. **Effect:** KuCoin's official terms and Bitget's official list of prohibited places do not name Saudi Arabia. Gate and Coinbase refused automated access and Binance's page came back empty, so those three are not confirmed officially. Third-party lists I found do not name Saudi Arabia for Gate. Coinbase matters little here: one trade, $43.
- **minor.** One variation does touch 0.30%: buying one minute later, $1,000, five-minute fill gives 0.302%. **Effect:** I found this after seeing the result, among dozens of variations, so it is chance and not a finding. Without its best trade it is 0.194%, without the best three 0.092%, and without the best ten -0.088%.
- **clean.** Missing listings in the sealed period. **Effect:** 36 permitted coins had a first Binance listing. 25 were brand-new launches with no earlier market, and I found no KuCoin trade file for any of them the day before. Of the 11 usable listings, 10 became orders. I found no sign that dead coins were left out. Markets on Binance Alpha and on other exchanges were not searched, by the lead or by me.

