
### agrees
True

### verdict
I agree with the designer's numbers. I do NOT agree with freezing the package unchanged.

1. REBUILD. My own code, written only from the text, gives the same result.
- 1,000 USD central with tiers: +.1329 %/day against his +.1339; 137 of his 138 fills are the same.
- Careful: +.0974 against +.0975, all 117 fills the same.
- The order price uses only the past.

2. rule.py AND sealed.py ARE NOT READY for one unchanged run on 2019-11..2024-06. Two faults do not show in the known data but matter in the old years:
- ETH that cannot be sold within 600 s is booked 0.5 % BETTER than the last price instead of worse. In thin early ETHUSD this helps the result.
- The search for times where ETHUSD is needed goes blind when USDT is not worth a dollar. On 12-13 March 2020 Kraken's ETH stood 2.5 to 4.6 % above Binance's. With such an error on the fill days it finds only 68 of 141 fills and still reports 'missing 0'. The worst crash day of the sealed years could vanish unseen, whether it made a gain or a loss.
I made a minimally fixed copy. It does not change the rule's numbers or logic, and on known data it gives +.1346 / +.0991.

3. The money is real in the prints, but small, bunched and fragile. .3 % a day is out of reach.

4. A weak sealed result would not prove the edge is dead. With few PAXGUSD and ETHUSD prints the model itself loses one half to two thirds of the income, even when the edge is unchanged. This must be written down before opening.

### numbers
- All numbers are extra over holding PAXG, 2024-07-01..2026-12-26, 909 days, unless stated.
- REBUILD against rule.py on the same data (my %/day; his %/day; same fills / his fills). 1,000 USD central tiers .1329; .1339; 137/138. Careful tiers .0974; .0975; 117/117. Central flat .0632; .0642; 59/60. Careful flat .0502; .0503; 58/58.
- REBUILD, larger accounts. 5,000 central tiers .1004; .1005; 223/223. 5,000 careful .0584; .0585; 180/183. 10,000 central tiers .0693; .0694; 233/233. 10,000 careful .0460; .0461; 195/198.
- WHY FILLS DIFFER. Order prices agree to 1e-9 except where an earlier differing fill had changed the fee tier. I end the buy-back after 7,200 s, he after 7,800 s. He lets the new order be hit before its own delay has passed (example 2025-08-28 16:26:22). A small rest I did not trace one by one: largest net difference 7.6 bp, mean .06 bp.
- HIDDEN FILLS. With Binance minute highs I found 48 moments where ETHUSD was missing in his data and downloaded 37 windows. rule.py then gives 1,000 USD: 141 fills +.1355 central, 120 fills +.0991 careful, 59 fills +.0513 careful flat. His tables were slightly too low, for example the fill of 2024-11-20 06:46 was missing. His windows() code itself does find these fills; his stored download did not have them.
- FIXED COPY, central / careful / careful flat in %/day. 1,000 USD: .1346 / .0991 / .0513 (1.35 / .99 / .51 USD a day). 2,000: .1397 / .0815 / .0400. 5,000: .1022 / .0596 / .0289 (5.11 / 2.98 / 1.45 USD). 10,000: .0699 / .0466 / .0244 (6.99 / 4.66 / 2.44 USD). t by week at 1,000 USD: 4.3 / 3.8 / 4.6.
- THE YEAR 2026 ALONE (360 days), central / careful / careful flat. 1,000 USD: .106 / .067 / .050 (t by week 3.3 / 3.2 / 3.0). 5,000: .057 / .033 / .022. 10,000: .033 / .019 / .013. That is 1.06 / .67 / .50, 2.86 / 1.63 / 1.08 and 3.27 / 1.91 / 1.27 USD a day.
- CONCENTRATION, 1,000 USD. Central: 76 bursts, the best makes 15 %, the best 5 make 31 %, the best 10 make 44 %. Careful: 69 bursts, 18 / 35 / 50 %. Careful flat: 40 bursts, best 10 make 54 %. Without the best 10 bursts: .074 / .049 / .024.
- QUIET TIMES, 1,000 USD. 11 of 30 months paid nothing (flat 12), 35 % of all 30-day windows paid nothing, longest pause 183 days. Median month .064 central, .051 careful.
- 10 OCTOBER 2025. With complete ETH prints +18.5 % central, +15.7 % careful, +4.4 % careful flat; at 10,000 USD careful +2.3 %. 15 fills in 57 minutes. With a 60 s delay +11.1 %, with only 10 % of the prints for us +9.2 %. Without that day .112 / .082 / .046; without the whole month .106 / .077 / .046.
- ATTACKS. Order: 1,000 central / 1,000 careful / 1,000 careful flat / 10,000 careful. Base .132 / .099 / .051 / .046 (my code with the stricter restart).
- Sweep must run 30 bp beyond us (rival in front): .109 / .077 / .041 / .038. 60 bp: .078 / .056 / .034 / .032.
- Rivals take the first .15 PAXG above us: .124 / .093 / .048 / .045. First .5 PAXG: .107 / .080 / .042 / .043. First 2 PAXG: .068 / .050 / .029 / .035.
- Hedge gets 10 % of the prints: .105 / .075 / .042 / .036. 3 %: .083 / .059 / .034 / .023.
- Each hedge leg 5 bp dearer: .119 / .089 / .046 / .043. 20 bp dearer: .079 / .061 / .032 / .033.
- Delay 10 s: .121 / .095 / .052 / .044, worst day -1.3 %. 60 s: .083 / .066 / .037 / .033, worst day -2.0 %.
- Rest of 1 h after a fill: .083 / .057 / .036 / .028.
- SEVERAL ATTACKS TOGETHER (rival 30 bp in front, .15 PAXG taken before us, 5 bp a leg, 10 % of the prints): 1,000 USD central .071, careful .049, flat .030; 5,000 careful .033; 10,000 careful .027. In 2026 alone, careful: .039 / .020 / .012 for 1,000 / 5,000 / 10,000 USD.
- PARAMETER LUCK. Profit 40/60/80/100/120/140/200/250 bp, 1,000 USD central: .141/.160/.146/.132/.141/.128/.095/.091; careful: .102/.106/.095/.099/.101/.095/.072/.063. 100 bp is not a peak. The exact number is not where the luck lies.
- PATIENCE. Without the 600 s wait rule.py gives .1311 and a worst day of -2.39 % (his report says -6.96 %, from his older engine). The wait hardly changes the mean; it hides the losing days.
- WHERE THE FILLS HAPPEN, 1,000 USD central: 110 of 141 fills at a distance of 175-198 bp, that is only after volume has made the fees cheap; 24 at 250 bp, 7 at 300 bp. That is just inside the +200..+250 bp zone where the market report sees a rival 99 % of the time.
- POST-ONLY CHECK: in only 1 of 141 fills had somebody sold at or above our price in the 15 s before, so the order could almost always have rested.
- TRUNCATION TEST of the fixed copy: 90 checks, 0 failed.
- ARTIFICIAL TEST of the slip fault: only 10 % of the ETH sold within 600 s. rule.py books +144 bp; the same fill with a complete sale gives +96 bp. The correct sign would be below 96.
- USDT TEST. If USDT is dear by 2 / 3.5 / 4.5 % on the fill days, the designer's windows find 100 / 68 / 44 of 141 fills and the result falls to .109 / .075 / .050, always with 'missing 0'. The corrected windows find 141 of 141 at 3.5 %.
- REAL CASE (ETH only): Kraken ETHUSD above Binance ETHUSDT by 321 bp on 2020-03-12 11:00, 249 at 23:30, 464 on 2020-03-13 02:15, 105 at 12:00; near 0 on 11 and 15 March.
- OLD ETHUSD LIQUIDITY, 56 random moments. No sell print in the last 120 s, so no order: 23 % (2019-11..2020-06), 14 % (2020-07..2021-06), 10 % (2021-07..2022), 30 % (2023..2024-06). Less than 1,000 USD sold within 600 s: 14 / 7 / 0 / 0 %. Less than 3,000 USD: 14 / 7 / 11 / 10 %.
- POWER OF THE SEALED TEST. Known data artificially thinned, 6 draws, fixed copy, 1,000 USD central / careful / careful flat. PAXGUSD 25 % and ETHUSD 40 % of the prints: .076 / .061 / .037. 10 % and 40 %: .058 / .048 / .031. 5 % and 40 %: .041 / .033 / .023. Losing days of -2 to -3 % then appear.

### ambiguities
- Section 6b, the sentence 'the rest at the last price less nothing better than what the module computes in take()' cannot be understood. The code adds .5 % in our favour. It must read: the rest at the last price minus .5 %.
- Section 6d, 'the order goes out again' 5 s after the buy-back: the text does not say that this order also needs the 1 s / 3 s delay. rule.py lets it be hit at once. Worth about .001 %/day.
- When the buy-back stops: the text says 'what 2 hours do not cover'. The code uses 600 s + 7,200 s.
- The text does not say how USD become ounces. The code uses the last PAXGUSD buy print before K. One odd low print there would give far too many ounces; the money result hardly changes.
- The text does not say what happens to a fill without any later ETH print. rule.py drops it from the result and only adds it to 'missing'.
- The delay is counted from the FIRST print of the sweep, not from the last. This is harmless in the central case; I only name it so that it is fixed.
- Both legs may use the same PAXGUSD prints. The text does not forbid it; the designer names it himself.
- The hash of sealed.py in the designer's report (e5df0f92d76f36f1005339878b1f5aa3...) is not the hash of the file on disk (e5df0f92d76c30c001339878b1f5aa3...). Only a few characters differ, so it is almost surely a copying error, but the freeze note must carry the right one. The hash of rule.py is correct.

### errors_found
- rule.py, IMPORTANT: the unsold rest of the coin gets the wrong sign. take() adds slip=+.005 for buying AND for selling, so an incomplete ETH sale earns .5 % extra. It never happened in the known data (0 cases) but will in 2019-2021, and sometimes in 2023-24 for 3,000 USD.
- rule.windows(), IMPORTANT: Binance ETHUSDT is used as the coarse price and corrected only with the median of about 7 days. If USDT or Kraken's ETH moves by 2-5 % within hours, real sweeps are not downloaded. run() then sees 'no fresh ETH price', places no order and reports nothing. 'missing 0' is therefore no proof that all is there.
- rule.py, MEDIUM: a fill without a coin print or without a buy-back print is left out of the result ('continue'). A bad case is dropped instead of booked.
- rule.py, SMALL: the new order after a buy-back can be hit before its own delay has passed.
- sealed.py, SMALL: no check of holes in the trade ids, of Binance outages or of days when ETH went wild. The five old months I loaded had holes of 4 to 355 minutes in the bars (for example 2020-02-19, 355 minutes).
- rule.fetch(), SMALL: only OSError is caught; a cut-off answer stops the program. A restart continues where it stopped, so nothing is lost.
- Designer's tables: they miss 1-5 fills per setting because his stored ETHUSD file did not cover everything; real values are .000 to .003 %/day higher.
- Designer's report: '-6.96 % worst day without patience' comes from the older engine. The final rule.py gives -2.39 %.
- CHECKED AND FINE in rule.py: strict use of prints before K, double prints, zero volumes, an odd PAXGUSD print ten times too high (no order) or too low, day borders, the tier from the last midnight, start with volume 0, 9 hours without a PAXGUSD print, PAXGUSD older than 3,600 s.
- REAL RISKS THE CODE SHOWS CORRECTLY: one odd ETHUSD sell print of +10 % sets a wrong fair price and gives -8 % in my artificial test. If ETH halves right after the fill the model books -50 %.
- MY OWN ERRORS: I first divided the fees by 100 twice (.44 %/day; noticed because flat and tiers were equal). One side check of weekly premiums mixed up two price lists; I threw it away and use none of its numbers.

### recommended_changes
- 1. MUST: coin sale with slip=-.005 instead of +.005.
- 2. MUST: a better window search. Baseline = the smaller of the 7-day median and the lowest hourly median within +-3 hours. Also take full ETHUSD for every hole in the Binance bars and for every day on which ETH moved more than 25 %. On known data this makes 2,190 windows instead of 729 and finds 141 of 141 fills at normal prices and with USDT 3.5 % dear. For the sealed years I guess about 6,500 windows, several hours at 1 request per 2 s.
- 3. MUST: never drop a fill. If no coin print comes within 600 s, sell at the next prints minus .5 % and count it as 'late'. If 'missing' is above 0 the run is not valid until more data is loaded.
- 4. SHOULD: the new order after a buy-back becomes live only after the delay.
- 5. SHOULD: print next to the result the double rows, holes in the trade ids, the share of windows without a fresh ETH price, 'late' and the number of coin sales over 600 s.
- 6. MUST: write down pass and fail BEFORE opening. My proposal: judge 1,000 USD careful with tiers AND careful flat. Pass = mean above 0, t by week at least 2, still above 0 without the best 3 days, no day below -5 %. Show 2019-11..2020-12, 2021-22 and 2023-01..2024-06 separately. The last part counts most, because its prints are the densest.
- 7. MUST: write down before opening that thin prints alone can push the measured result down to 1/3-2/3 of the true one. A small positive number is then no failure, and a number near 0 with very few orders in the market means 'not testable', not 'dead'. Losing days of -2 to -3 % are expected.
- 8. MUST: freeze with the hashes from the disk, not from the report. If my copies are used: rule_fixed.py 3377c1a5abb552833eff07e28865237401ce4527976037b36d71827299dac554, sealed_fixed.py f220b1bb686a4cc0ed0967f954448be5c619f9b6ca4c0b4ad195af406f4e0603.
- 9. DO NOT change the seven numbers (100 bp, 3,000 USD, 300 s, 10 s, 600 s, 5 s, the age limits). They sit on flat ground; more tuning would only add luck.
- 10. The result to quote to the owner should be CAREFUL, not central, and never 'no losing day'.
- 11. For live use later: AmendOrder instead of EditOrder, a daily check that PAXG/ETH still has a real order book, no order when ETHUSD and another ETH price differ by more than 1 % (against the odd-print loss), and a paper run first.

### honest_expectation
What a private person can expect over holding PAXG in the next year, if the pair and the buyers stay as in 2026. This is my judgement from the careful case, the year 2026 and the combined attacks:

- 1,000 USD: about .03 to .07 % a day, i.e. .3 to .7 USD a day or roughly 10-20 USD a month.
- 5,000 USD: about .015 to .035 % a day, i.e. .8 to 1.8 USD a day or roughly 25-50 USD a month.
- 10,000 USD: about .01 to .025 % a day, i.e. 1 to 2.5 USD a day or roughly 30-75 USD a month.

A small server costs 4-6 USD a month (market report) and must be taken off. At 1,000 USD that is a quarter to half of the gain.

Expect about one month in three without any income, and pauses of up to six months. Half of the yearly gain comes from about ten bursts.

A crash day can bring a lot, as on 10 October 2025, or cost several percent if ETH falls before it is sold or Kraken stops working.

The gold price itself moves the account far more than this extra does. All PAXG must stay on Kraken.

.3 % a day is not realistic: the careful 2026 figure for 1,000 USD is .067, about a fifth of it.

### doubts
- Everything measured here is in-sample. My rebuild proves that the calculation is right, not that the edge will last.
- Prints cannot show how rivals react to our order. The fills sit just inside the 200-250 bp zone where bots already stand and undercut by one price step. This is the attack I trust least in the model's favour.
- Most of the gap between .05 (flat) and .10-.13 (tiers) comes from volume that the rule itself makes in busy weeks. In quiet months the tier falls back.
- 10 October 2025: the model makes 15 round trips in 57 minutes on a crash day. I did not check whether Kraken's interface worked normally in that hour.
- The old ETHUSD sample is 56 random moments; the percentages are rough, especially for single periods with 10-22 points.
- Thinning the known prints at random is only a stand-in for the early years. In reality buyers, rivals and fees were different too.
- For the USDT test I shifted the Binance price evenly on all fill days. In March 2020 it changed within hours; the 3-hour baseline should catch that, but I could not test it on PAXG data of that time.
- The fixed copy was tested end to end only on November 2024 (32 windows, 2 fills, 0 missing). The full-day download for wild ETH days and the Binance-hole windows were not triggered in that month, so the coordinator should watch these two steps.
- The runtime of several hours for the sealed years is an estimate from the number of prints, not measured.
- From the download log and the trade numbers of the first known prints I saw how many PAXGETH and PAXGUSD trades exist before July 2024 (about 283,000 and 886,000). These are counts only, no prices or times. I used them for the runtime and the remark about thin data.

### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g7/rebuild/ (5 MB)
- mine.py, data.py: my own version from the text (python3 mine.py -> tables)
- comp.py, comp2.py: fill-by-fill comparison with rule.py
- cover.py, cover2.py, getw.py, extra1.npz, withx.py: search for hidden fills, 37 extra ETHUSD windows
- attack.py, attack2.py, queue.py: attacks, bursts, months, rivals, costs
- art.py: artificial tests of rule.py; sparse.py: first thinning test (it reads a field 'blind' that I removed from rule_fixed.py later, so it no longer runs as it is); fin.py: final tables and 6-draw thinning
- winmiss.py, shock.py, shock2.py, bars_t.py, ethold.py: window search, USDT test, old Binance bars, old ETHUSD liquidity
- last.py: truncation test, post-only check, 10 October 2025
- rule_fixed.py, sealed_fixed.py: copies with the minimal repairs. Files in design/ were not changed.

Changes in rule_fixed.py against rule.py:
1. if c: cp, t0 = take(c.st, c.sp, c.sq, T + delay, n*L*(1-mk), horizon=600., slip=-.005)
2. if cp is None: late.append((m, T)); cp, t0 = take(c.st, c.sp, c.sq, T + delay, n*L*(1-mk), horizon=1e9, slip=-.005)
3. if T < busy[m] + delay or T <= seen[m]: continue
4. in windows(): med = {h: min(np.median(hm[(hs >= h-84) & (hs <= h+84)]), hm[(hs >= h-3) & (hs <= h+3)].min()) for h in hs}; default after_s=700
5. fetch(): except Exception instead of except OSError; run() also returns 'late'

sealed_fixed.py adds: check of double rows and holes in trade ids, windows for holes in the Binance bars, full ETHUSD for days with ETH high/low above 1.25, share of windows without a fresh ETH price, 'late' and slow coin sales in every line.

Command for the coordinator:
cd /tmp/claude-0/s/079399616019/scratchpad/work/g7/rebuild ; python3 sealed_fixed.py 2019-11-01 2024-07-01 <new work folder> "<glob PAXGETH npy>" "<glob PAXGUSD npy>"

sha256 on disk:
rule_fixed.py 3377c1a5abb552833eff07e28865237401ce4527976037b36d71827299dac554
sealed_fixed.py f220b1bb686a4cc0ed0967f954448be5c619f9b6ca4c0b4ad195af406f4e0603
design/rule.py 0b5ff6fc506e423562b5c9f217d79ed86cb4e93dc547b878f7bcc911263550f8
design/sealed.py e5df0f92d76c30c001339878b1f5aa338b7a480d3a5e74b5a1d3aef12a371b43

### sealed_untouched
True
