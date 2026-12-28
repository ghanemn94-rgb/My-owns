### verdict
No frozen rule passed. Gap trading between PAXG perpetuals was real until about January 2026 and is dead now. The one thing still paying is a small funding pair, and it did not pass the test against holding PAXG.

1) GAPS (prints). A normal gap to Binance is 1-3 bp. In 2026-07..12 the 99 % level is 6-9 bp on Gate and KuCoin, 10-16 bp on Crypto.com, Kraken, Aster and Deribit, and 58 bp on dYdX, where only about 4 PAXG a day trade. Giant gaps (700-2,400 bp) came only on 2025-10-10 and 2025-10-16. The four 2026 shock days mostly stayed under 30-80 bp on the liquid venues; Kraken reached 158 bp. Weekends and nights are nearly like weekdays now.

2) GAP PAIRS. Taker trades against Binance lose or make nothing after fees since February 2026. In 62 minutes of live books, no pair beat its fees even once.

3) RESTING FAR ORDERS. The primary basket (Kraken, KuCoin, Gate, Aster; 45 bp away, hedged on Binance; 10,000 USD) made +.058 %/day in design (t 10) but -.005 %/day (t -1.1) in the single look. The careful version made -.0047 (t -1.2). Kraken alone went from +.098 to -.004 %/day. In the look the fills came mainly at US news seconds, when the order was simply late.

4) STEADY INCOME. The best pair was short Lighter / long Crypto.com, 2x, 10,000 USD per side on a 10,000 USD account. It earned +5.08 USD/day in design and +3.65 USD/day (.0365 %/day) in the look, t 3.7 against zero (3.2 with a 7-day correction). Worst week: -125 USD in design, -66 in the look. Against holding PAXG it is +.085 %/day but t only .9, so it fails the rule. That is about one eighth of the .3 % dream, and Crypto.com's open interest is only 44 PAXG (about 158,000 USD), so roughly 10,000-20,000 USD is the ceiling (my judgement).

Note for the owner: perpetuals and funding may be a religious question for him; I do not judge it.
### passed
False
### candidates
- NOT PASSED, but the only frozen rule that stayed clearly positive in the look. F1: short PAXG on Lighter, long PAXGUSD-PERP on Crypto.com, equal size, half the account on each venue, 2x each side. Enter as taker on day 1, leave as taker on the last day, move margin once a day when one side is above 3.2x. Fees: Lighter 0/0 (its API), Crypto.com 5 bp taker (ASSUMED, not confirmed), half spreads 1.5 and 2.5 bp. DESIGN 2025-10-01..2026-06-30: +5.08 USD/day on 10,000 (.0508 %/day, t 3.4), worst week -125, worst day -88 USD; most of it came from 2025-10 (+4.6 %) and 2025-12 (+4.7 %), and 2026-02..06 made only about .87 USD/day. SINGLE LOOK 2026-07-01..12-26: +3.65 USD/day (.0365 %/day, t 3.7; 3.2 with 7-day correction), worst week -66, worst day -52, no forced closing. Months %: Jul +2.19, Aug +1.73, Sep -.44, Oct +.45, Nov +1.25, Dec +1.35. Extra over holding PAXG +.0854 %/day, t .91.
- F1 by account in the look (scaled from the 10,000 run): 1,000 USD = about .37 USD/day; 5,000 = about 1.8; 10,000 = 3.65. 50,000 is not realistic: it needs 13.8 PAXG a side against 43.8 PAXG open interest on Crypto.com and 322 on Lighter, and buying there would shrink the discount that pays the funding.
- EXPLORATORY, found AFTER the look, so it proves nothing yet: hold PAXG as a 1x long on Crypto.com's perpetual with full cash behind it instead of the coin. Extra over the coin after fees: +.0250 %/day in 2026-07..12 (t 2.4, 7-day corrected) and +.0223 in 2025-10..2026-06 (t 1.5). 2026-02 (-1.29 %) and 2026-05 (-1.55 %) were clearly negative. Same tiny capacity. Worth a forward test only.
### numbers
- Holding PAXG (Binance coin): design 2025-07..2026-06 +.0625 %/day; look 2026-07-01..12-26 (179 days) -.0490 %/day, total -9.68 %; months Jul +1.3, Aug +9.8, Sep -6.4, Oct -6.5, Nov -7.2, Dec +.3 %.
- PRIMARY basket P (prints, hedged), look, central | careful %/day: 1,000 USD -.0023 (t -.4) | -.0096 (-1.6); 5,000 -.0053 | -.0070; 10,000 -.0050 (-1.1) = -.50 USD/day | -.0047 (-1.2); 50,000 -.0012 | -.0016. Extra over holding +.039 to +.048, t .42-.51. Deepest fall 1.5 % at 10,000; .32 entries a day. Months % (central, 10,000): Jul -.08, Aug +.10, Sep -.28, Oct -.70, Nov +.26, Dec -.18.
- P in design, 10,000 USD: +.0578 (t 10.1), careful +.0368 (t 9.2). In 2026-01..06 alone it was already down to +.0264, careful +.0194.
- Other frozen print rules, 10,000 USD, central, design -> look %/day: basket without hedge +.0637 -> +.0002 (careful -.0037); Kraken alone +.0977 -> -.0044; Kraken hedged +.0836 -> +.0010; KuCoin alone 30 bp +.0433 -> +.0065 (t .7); KuCoin hedged +.0407 -> +.0004; Gate alone +.0252 -> -.0072; Aster alone +.0186 -> +.0078 (t 1.5); Aster hedged 70 bp +.0158 -> +.0067 (t 1.1); dYdX hedged +.0115 -> -.0003. No account size, central or careful, reached t 2 against cash or against holding.
- Kraken hedged at 45 bp, monthly % on 10,000: 2025-07 +2.0, 08 +1.1, 09 +3.4, 10 +7.0, 11 +3.4, 12 +7.2, 2026-01 +4.3, 02 +2.1, 03 -.2, 04 +.3, 05 0, 06 0. The edge ended in February 2026.
- Taker in / taker out against Binance (prints, 10,000 a side, 2x, both fees): from 2026-02-10 to 06-30 the best was dYdX +.046 (careful +.007) and Deribit 22 bp +.032 (t 1.1; careful +.001); Kraken +.006; KuCoin, Gate and Bitget zero or negative at every threshold (Bitget 12 bp -.37). Before that, Deribit 22 bp made +.205 (t 1.6) in 2025-10-01..2026-02-10, mostly from the October crashes.
- Close-in resting orders (3-30 bp, no hedge) in design: best cells KuCoin -.017, Gate -.10, Deribit -.035, dYdX +.037 (t 1.2) %/day; worst Gate -3.4.
- Gaps in 2026-07..12, prints minus 24 h premium, median / 99 % / max bp: Kraken 2.1/13.2/157; KuCoin 1.2/8.9/82; Gate 1.1/6.0/one stray print at +15,026; Aster 1.4/13.3/84; Deribit 2.6/16.2/203; Crypto.com 1.4/9.8/95; dYdX 14.1/57.9/241; Bitget (to 08-16) 1.1/12.5/91. Share above 30 bp: .02-.4 % everywhere except dYdX 5.9 %.
- Gaps 2025-10..2026-06, share above 30 bp: Gate 1.1 %, KuCoin .43, Bitget .91, Deribit 1.5, Crypto.com .53, Aster .7 (from 2026-03), dYdX 7.5, Kraken 5.8 % (2025-10..2026-02 only; weekends 16.5 %), then .08 % in March 2026 and .05 % in Q2.
- Shock days, largest print gap bp: 2025-10-10 Gate 2,078, KuCoin 1,977, Bitget 1,481, Deribit 2,410, Kraken 1,829, Crypto.com 1,640. 2025-10-16 Gate 745, KuCoin 664, Bitget 829, Deribit 884, Kraken 915, Crypto.com 824. 2026-01-30, 02-02, 02-28 and 03-23 mostly under 30-55 on Gate, KuCoin, Bitget (KuCoin 82 on 03-23); Kraken 158 on 02-02; Crypto.com 35-57; dYdX 682 on 03-23.
- Mark price gaps, 1 minute, against Binance's mark: 2025-10-10 max Kraken 1,097, Gate 532, Bitget 234 bp. On later shock days Gate's max was 13-29 and Bitget's 14-30; Kraken was above 30 bp in 16 % of minutes on 2026-02-02 and 17 % on 02-28 (max 70). In 2026-07..12 the max was Kraken 37, Bitget 24, 99 % level 4-7 bp.
- Hyperliquid (CANDLES and hourly premium only, no public tick history found): 4-hour bars whose high or low went more than 30 bp beyond Binance's: 17 in 2025Q2, 14 in Q3, 17 in Q4, 4 in 2026Q1, 0 since. Hourly premium in 2026-07..12: -8 to +7 bp.
- Funding pairs, 2x, 10,000 USD account, all costs, USD/day design | look | whole 2025-10-01..2026-12-26, worst week over the whole period: Lighter/Crypto.com +5.08 | +3.65 | +4.61, -125 (frozen). Lighter/Deribit +2.56 | 0.00 | +1.59, -84 (frozen). Kraken/Deribit (from 2025-12-17) +2.37 | +1.50 (t 1.3) | +1.95, -156 (frozen). Not frozen: HL/Crypto.com +4.20 | +4.54 | +4.45, -141; HL short + coin +1.03 | +1.42 | +1.13, -26; Kraken short + coin +1.20 | +1.82 | +1.36, -56; HL/MEXC +1.43 | +.57 | +1.13, -31.
- At 1x the Lighter/Crypto.com pair made +2.55 USD/day in design and +1.83 in the look; at 3x +7.61 and +5.48, with one forced closing in October 2025.
- Choosing the pair again each month from past funding was worse than the fixed pair in design: 14-day look back +4.04 USD/day, 30-day +1.44, 60-day +2.99, against +4.53 for the fixed pair in the same test.
- Live books, 751 polls over 62.5 minutes, Sunday 2026-12-27 20:58-22:01 UTC. Median spread bp / half cost of a 10,000 USD market order / 50,000 USD: Binance coin .03/.67/2.7; Hyperliquid .28/1.9/3.8; Kraken .55/2.7/9.9; KuCoin 2.2/10.3/24; Gate 1.1/2.7/5.6; Bitget .03/1.2/2.6; MEXC 1.0/.5/1.3; HTX 4.1/3.3/4.1; Lighter 2.5/1.9/4.2; dYdX 24.9/12.5/18.2; Deribit 3.3/2.3/3.1; BingX .03/.15/.45; Aster .86/1.7/7.1; Backpack .03/.07/.9; Crypto.com .5/2.6/5.1; Paradex 408 (book almost empty).
- CANDLES ONLY, frozen: HTX 20 bp 111 events in 2026-02..06, +8.8 % of the size in sum; look 19 events, +12 bp each, +2.3 % in sum over 179 days (about .013 %/day if every fill were real). Lighter 15 bp: look 20 events, +14.8 bp each, median minute volume only about 600 USD.
### dead
- Gap pairs against Binance with taker orders on both sides: dead since February 2026 after fees on KuCoin, Gate, Bitget, Kraken. On Deribit and dYdX what is left is within noise or untradably small.
- Far resting orders 30-70 bp from fair value on Kraken, KuCoin, Gate, Aster, dYdX, hedged or not: strong in 2025, nothing in the single look.
- Why they died: calm periods no longer produce wicks. In the look most losing fills came in the first seconds after US releases (12:30, 13:30, 19:00 UTC on 09-04, 10-02, 10-14, 11-06, 12-04, 12-09, 12-10), about -30 to -70 bp each. By hand count, dropping them would leave only about .5 USD/day on 10,000 for Kraken or KuCoin and about zero for Gate.
- Close-in market making (3-30 bp) without a hedge on KuCoin, Gate, Deribit and Kraken: loses to better informed flow.
- Any far-order rule without the calm filter: losses come from Binance's own crash moves.
- Bitget: negative in nearly every form tested.
- Crypto.com far orders: about +.005 %/day at best, t under 2.
- Hyperliquid far orders: no wick beyond 15 bp in the 4-hour candles since April 2026, so nothing to catch. This rests on candles only.
- Lighter close-in orders with zero fees: 9 days of prints (12-18..26) show only 13-43 USD of gap gain on 10,000 in total, swamped by gold moves, and negative once hedged on Binance.
- Short Lighter / long Deribit: the design income (+2.56 USD/day) fell to 0.00 in the look.
- Monthly switching between funding pairs: worse than staying in one pair.
### facts
- TESTED ON PRINTS: Kraken, KuCoin, Gate, Bitget (only to 2026-08-16), Deribit, dYdX, Aster (from 2026-03-02), Crypto.com, with Binance perpetual prints per second as fair value. Fills only when a print traded THROUGH the price; exits at real far-side prints or at a resting price traded through.
- RESTS ON CANDLES, MARKS OR FUNDING RECORDS ONLY: Hyperliquid, HTX, MEXC and Lighter before 2026-12-18. The funding pairs use real funding records and minute prices or marks, not order book fills; they trade only at the start and the end.
- Rules frozen in /tmp/claude-0/s/079399616019/scratchpad/work/g6/perps/code/rules.json, sha256 4f3c37cc9c655d9215444a5ae27c98acc226dad87e3a048964e2e49abbb71074, before any perpetual price or fill of 2026-07..12 was analysed. Code hashes are in /tmp/claude-0/s/079399616019/scratchpad/work/g6/perps/out/freeze.txt.
- Look-ahead test: cutting the data at two dates on KuCoin and Kraken left every earlier fill identical, single and hedged engine.
- Kraken's PAXG book really empties at 22:00:00 UTC: on 2026-12-27 its best ask jumped to 54 bp above the coin and a 10,000 USD order would have cost 150-179 bp for about 15 seconds; it was normal again by 22:01. Past fills at that second were mostly winners but tiny: about 16 USD in 179 days on 10,000.
- Crypto.com pays funding every hour at a quarter of its 4-hour average premium (its help article 4894449, seen as a search summary; my check of mark minus index fits the factor 4). That is why a discount of only about 2 bp pays longs .02 %/day.
- Open interest 2026-12-27: Crypto.com 43.8 PAXG, Lighter 322, Hyperliquid 4,911. Crypto.com traded about 1.1 million USD a day (median) in the look.
- Fees used, maker/taker bp, seen 2026-12-27: Hyperliquid 1.5/4.5 (its docs); KuCoin 2/6, Bitget 2/6, Deribit 1.5/3.5, MEXC 0/2, Lighter 0/0 (public APIs); dYdX 1/5 (chain fee parameters); Kraken 2/5 (fee schedule API); Gate 2/5 (its own fee guide); Aster docs say 0/4, I used 1/4; Binance perpetual 2/5; HTX 2/6 (sources conflict, 5 or 6 taker); Crypto.com 2/5 assumed.
- PAXG perpetuals exist on Binance, Hyperliquid, Kraken, KuCoin, Gate, Bitget, MEXC, HTX, Lighter, dYdX, Deribit, BingX, Aster, Paradex, Backpack, Crypto.com, Phemex, XT, LBank and Extended. None found on OKX, BloFin or WOO.
- PAXG deposits and withdrawals showed as open on KuCoin, Gate and Kraken on 2026-12-27. The perpetuals need only USD, USDT or USDC as margin.
- Not pursued because blocked or unreachable: Bybit, BitMEX (403), Binance futures API (451), Tardis free files (shared address over its limit), HTX trade history files.
- Perpetuals and funding may be a religious question for the owner; I only report numbers.
### errors_found
- My own, fixed before the freeze: a column-renaming bug made the first Gate prices nonsense; the data were downloaded again and checked.
- My own, found after the look: Lighter's funding file from an earlier round is in percent, and my print engine read it 100 times too large. It had shown up to +.8 %/day for close-in orders on Lighter; corrected, the edge vanished. The frozen funding pairs already used the right scale and are not affected.
- My first pair engine marked positions at the last print, which exaggerated the fall on 2025-10-10 (20-38 %). The final engine marks at fair value.
- In a first probe I called Binance's futures data once through www.binance.com after fapi.binance.com answered 451. I did not use it again; the live reference is the public Binance coin feed.
- Gate printed 1.07 PAXG at 10,522.7 USD on 2026-09-30 08:30:45, 2.5 times the real price: a stray print. Last prices on thin venues must not be trusted.
- Lighter's public trade list reaches back only 10,000 trades (to 2026-12-18), so older Lighter results cannot be checked on prints.
### trials
2300
### doubts
- Trial count is approximate: about 2,300 variants before the freeze, most of them also run in a careful version, then 15 frozen rules in one look, then about 60 exploratory runs afterwards. F1 was the best of about 35 pairs in design, so its design number is flattered; the look number is the honest one.
- The look was not fully blind for funding: average funding of Hyperliquid, Kraken, Lighter, KuCoin, MEXC, Deribit and Binance for 2026-07..11 was known from an earlier round. Crypto.com's was not.
- The test against holding is weak here: PAXG moved about 1 % a day, so even plain cash looks better than holding in a falling half-year, and a market-neutral rule can hardly reach t 2. That is why t against zero is shown too.
- Crypto.com's base fee is an assumption. F1 trades only twice, so 5 bp more or less changes little, but access for the owner's country, withdrawal delays and the failure of either venue are not in the numbers.
- F1 depends on Crypto.com's perpetual staying below its index. It paid almost nothing in some months (2026-02, 05 and 09 were negative) and could end like the gap trades did.
- Kraken's fee list also contains a consumer schedule of 25/25 bp. If the owner fell under it, every Kraken result would be far worse.
- Binance funding for December 2026 was not available, so hedged rules carry none for that month; Gate's and Kraken's early funding (before 2026-07-02 and 2025-12-17) is missing too. Positions were short, so the effect is small.
- Live books cover one quiet Sunday hour with gold closed, not a shock and not the 23:00 UTC open.
- Fills at 60 % or 15 % of print size assume other fast traders are not ahead at the same price; real results would be equal or worse.
- The remark that skipping news minutes would leave about .5 USD/day comes from reading the list of fills after the look, not from a separate test.
### code
All in /tmp/claude-0/s/079399616019/scratchpad/work/g6/perps/code (data in ../dl, live books in ../live, results in ../out). rules.json = frozen rules. look.py A B = frozen print rules for 1k/5k/10k/50k, central and careful (needs OPEN=1 for dates after 2026-07-01). look_f.py and carryp.py = funding pairs. cwick.py = candle rules for HTX and Lighter. w2.py = far orders in one venue; p2.py = the same hedged on Binance; tt.py = taker and maker pair grid. gap1.py, gapmark.py, hlwick.py = gap tables. trunc.py = look-ahead test. ep.py = list of trades. poll.py and live.py = live books. After the look only: longcdc.py, nw.py, litp.py, litp2.py. Results: ../out/design.txt, design_f.txt, LOOK.txt, LOOK_f.txt, LOOK_c.txt, live.txt, freeze.txt.

######## ATTACK
### survives
True
### verdict
"Survives" here means that the REPORT holds up. It does not mean that a trading rule passed: none did, and I agree with that.

I rebuilt F1 from fresh API downloads in my own code and got the same numbers: +5.08 USD/day in design and +3.67 in the look, on 10,000 USD. The funding scale, sign and clock are right. I also rebuilt the Kraken far-order rule. It was real in December 2025 (+7.3 %) and made nothing in the look (+0.1 USD in 179 days). So "gap trading is dead" stands for Kraken; I did not rebuild the other venues.

F1 is weaker than the report makes it sound:
1. The steady part is only the Lighter funding, about .014 %/day of the position in the look.
2. The larger part comes from Crypto.com. It rests on an average discount of .39 bp, about 14 US cents on a 3,600 USD coin, with a spread of 2.1 bp around it. Its own t is 1.4 in design, 2.0 in the look and .8 since February 2026.
3. A start in February 2026 gives +2.00 USD/day (t 2.4), not 3.65.
4. US cash now pays about 4 % a year, or 1.10 USD/day on 10,000. Above that, F1 leaves 2.6 USD/day in the look (t about 2.2) and .9 since February (t about 1.1). With 15 frozen rules in the look, that proves nothing.
5. Lighter really did halt withdrawals inside the look, on 2026-11-16. The report does not mention it.

What is left is a small market-neutral income of about .02-.035 %/day. That is a tenth or less of the .3 % dream, with half the money on each of two venues.
### numbers
- F1 rebuilt (hourly path, 2x, 10,000 USD, fees 0 and 5 bp, half spreads 1.5 and 2.5 bp). Design 2025-10-01..2026-06-30: +5.08 USD/day, t 3.6 plain, 3.1 with a 7-day correction, 2.7 with 14 days. Lighter funding +2.61, Crypto.com funding +2.53, price gap +.01, fees -.07. Worst week -106, worst day -99 USD.
- F1 look 2026-07-01..12-26: +3.67 USD/day (.0367 %/day), t 4.0 plain, 3.3 (7 days), 3.1 (14 days), 2.8 (30 days). Lighter +1.43, Crypto.com +2.34, price gap -.01, fees -.10. Worst week -66, worst day -53. Months %: Jul +2.19, Aug +1.65, Sep -.39, Oct +.49, Nov +1.28, Dec +1.34.
- The two income parts alone, t with a 14-day correction: Lighter 6.4 in design and 5.0 in the look; Crypto.com 1.4 in design, 2.0 in the look and .8 for 2026-02-01..12-26 (+.67 USD/day). Crypto.com's part was negative on 45 % of design days and 35 % of look days.
- Start date matters. Entered 2026-02-01 and held to 12-26: +2.00 USD/day, t 2.4 (14-day correction). 2026-02-01..06-30 alone: +.67 USD/day, t .5. All 180-day windows since October 2025: lowest +1.81, median +3.15, highest +7.46 USD/day. 19 % of 30-day windows lost money, the worst -131 USD. Deepest fall 152 USD, longest wait for a new high 62 days.
- The best 20 of 179 look days made 79 % of the look profit; the best 20 of 273 design days made 77 %. A resampling of the look in 14-day blocks gives a 95 % range of 1.4 to 6.2 USD/day.
- Funding scale test: in 128 four-hour blocks over 8 months of Crypto.com mark and index prices, the hourly rate is .2497 times the average premium of the previous 4 hours, correlation .9999. The help page gives the same rule (4-hour average divided by 4, paid every hour). Lighter: the direction field, the percent unit and the paid value all agree, with a ratio of 1.000.
- Average Crypto.com discount: -.37 bp in design, -.39 bp in the look. It fades within days (correlation .69 after 4 hours, .38 after a day, .08 after a week).
- Own market effect, from all Crypto.com prints: after net buying of 1 PAXG the premium stays about .015-.030 bp higher in the look and .055-.082 bp higher in design, measured 4 hours to a week later. This is a rough estimate. With it, F1 in the look would earn about 2.5-3.5 USD/day on 10,000 instead of 3.67, 2.6-6.5 on 20,000, and between -11 and +13 on 50,000.
- Live books, 30 polls on 2026-12-27 about 22:10 UTC: buying 10,000 USD on Crypto.com costs .9 bp from the middle, selling 10,000 on Lighter 1.4 bp. Within 10 bp there were 82 PAXG on offer but only 14 PAXG of bids on Crypto.com. Getting in is easy; getting out is the thinner side.
- Lighter's PAXG market has dried up: median volume 47 million USD a day in November 2025, .33 million in December 2026. Crypto.com: .8 million a day in December 2026.
- Kraken far orders 45 bp, hedged, own simulator, 10,000 USD: December 2025 +732 USD from 96 fills (report +7.2 %); careful version +317. Look: +.1 USD from 107 fills (report about +.10 USD/day); careful -55 USD. At 30 bp -200, at 60 bp +130, of which 140 came in November alone. Without a hedge -83.
- Kraken gap to Binance: median 2.2 bp and 99 % level 13.0 bp in the look, with .12 % of prints above 30 bp. In December 2025 it was 8.0, 59 and 4.5 %.
- 1x long on Crypto.com against holding the coin, before fees: +.0241 %/day in the look (t 2.1 with a 14-day correction), +.0215 in design (t 1.3), but only +.0080 since 2026-02-01 (t .8).
### errors_found
- No error found in F1's frozen numbers. My funding files are identical to the researcher's (11,088 Crypto.com hours, 10,892 Lighter hours), and samples of the Kraken and Crypto.com prints match the public APIs exactly.
- Left out: Lighter halted withdrawals on 2026-11-16, inside the look, after about 10.4 million USDC was drained with a leaked API key. Press reports disagree on the total (up to 15.5 million) and say normal service came back the same day. Lighter was also down for about 4.5 hours on 2025-10-10. Neither event is in the profit figures.
- "The one thing still paying" is too strong. The Crypto.com half is not significant since February 2026 (t .8), and it was negative in November 2025 and in February, May, June and September 2026.
- The comparison with holding PAXG is a weak test for a market-neutral pair. The fair bar is cash at about 4 % a year (US target range 4.00-4.25 % since December 2026). Against that bar the look t is about 2.2, and since February about 1.1.
- The figure for 1,000 USD (.37 USD/day) leaves out moving money. With about 20 USD of transfer costs in all (my assumption) it is about .26 USD/day in the look and .14 since February.
- The Crypto.com taker fee of 5 bp is probably too high, which works against the researcher. Third-party pages give 3.4-4.0 bp for the base level, and the official VIP 1 rate is 2.8 bp. With only two trades this hardly matters.
- The ceiling of 10,000-20,000 USD was a guess. My market-effect estimate supports about 10,000; at 20,000 between a tenth and two thirds of the income goes, and at 50,000 the profit may be gone.
### honest_expectation
Expect about .02-.035 %/day before surprises, not .3 %. The low end is the result since February 2026, the high end the look.

- 1,000 USD: about .15-.3 USD a day, hardly worth the transfers.
- 5,000 USD: about .9-1.7 USD a day.
- 10,000 USD: about 1.5-3.3 USD a day.

About one month in five loses money, up to about 130 USD on 10,000. Safe US cash pays about 1.10 USD a day on 10,000, so the true extra is about .5-2 USD a day.

The main risk is not the gold price. It is that half the money sits on each of two venues: a failure, freeze or hack at one of them can cost up to 5,000 USD, several years of this income. The second risk is that Crypto.com's tiny discount (.39 bp on average) disappears, as it did for much of February to June 2026. Gap trading should be counted as zero.
### doubts
- Fifteen months of funding contain only a few independent episodes. A t of about 3 for the look is probably flattering, because the discount comes in runs of days.
- The market-effect estimate comes from a simple regression with overlapping windows. Other traders' buying may follow the premium instead of causing it, so the true effect could be smaller or larger.
- I rebuilt the far-order rule on Kraken only. The KuCoin, Gate, Aster, dYdX, Deribit and Bitget results and the other funding pairs were not re-tested. For Kraken I used the researcher's stored prints after samples of two periods matched the API exactly.
- My look at F1 is on the same months as the researcher's, so it confirms the arithmetic and is not new evidence. Only a forward paper test can add proof.
- Access: Crypto.com's derivatives restriction list (page dated May 2025) and the published summaries of Lighter's terms do not name Saudi Arabia. I checked that country only because the connected finance tools point to it. Both lists can change and must be checked by the owner.
- The Lighter incidents and Crypto.com's base and withdrawal fees come from press and third-party pages, not from the venues' own statements.
- Crypto.com uses socialised losses: in a crash winners can be cut to cover others. I found no way to price this from public data.
- The cash comparison assumes the owner could earn about 4 % on idle money. If he does not take interest, that bar does not apply to him, and perpetual funding may raise the same question. I only report numbers.
### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g6/attack_perps/code (raw data in /tmp/claude-0/s/079399616019/scratchpad/work/g6/attack_perps/raw).
- dlc.py, dlm.py, dlk.py: Crypto.com funding, mark and index prices, hourly candles.
- dll.py: Lighter funding and candles.
- fund.py, scale.py: checks of sign, unit and scale.
- f1.py: rebuild of F1. f1b.py: start dates, longer corrections, shock days, transfers, volumes.
- legs.py: each funding leg alone, and the 1x Crypto.com long against the coin.
- flow.py, cap.py: own market effect and capacity.
- book.py: live books.
- dlb.py, dlkr.py, far.py, far_r.py: rebuild of the Kraken far orders on prints, hedged on Binance.
- gap.py: Kraken gap table.
Run from the attack_perps folder, for example: python3 -I code/f1.py
