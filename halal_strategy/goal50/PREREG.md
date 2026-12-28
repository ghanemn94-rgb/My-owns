# Fixed on 2026-12-22 before any research track finished
Goal counts as MET only if one frozen rule set has, on 2021-01..2026-11:
 1. median CAGR over 20 neighbours >= 50% on the user's coins, AND
 2. >= 50% on the survivorship-free coins (stock-only tracks: once), AND
 3. >= 50% from 2022 on (so 2021 alone does not carry it).
"Partly met" = only the primary run or only the user's coin list clears 50%.
Extra check never used before: BTC-only version of the timing rule on 2012-2016 (Bitstamp).
Each frozen strat.py is evaluated on the holdout ONCE, without retuning. Combinations of tracks: at most 3, built only from parts chosen on design, with equal weights.
Combinations fixed before opening the holdout (reset to weights every 6 months):
 C1 = 1/2 timing + 1/2 selection; C2 = 1/3 timing + 1/3 selection + 1/3 stocks; C3 = 1/4 timing + 1/4 selection + 1/2 stocks.
# Round 2, fixed 2026-12-24 before its research starts
Same three pass criteria. Four new tracks, each frozen on data to 2020-12-31, opened once on 2021-01..2026-11. The best design-period track may also be combined 50/50 with V1 (one combination only).
Fixed 2026-12-24 after the audits and before opening the holdout: the best design-period track is nonprice (highest neighbour median on user 2018-06+ and on pit). The single combination is N1 = 1/2 nonprice + 1/2 V1, reset every 6 months.
# Round 3 (stocks only), fixed 2026-12-24 before its research starts
The user asked for one crypto strategy and one stock strategy, each with 50% a year or more. Crypto: the user's own D1 rule, unchanged, no further search on the used years. Stocks: three new tracks (earnings, focus, swing), frozen on data to 2020-12-31, opened once on 2021-01..2026-11.
MET for stocks only if one frozen rule has a neighbour-median CAGR >= 50% on 2021-01..2026-11 AND on 2022-01..2026-11. "Partly met" = only the primary run clears 50%. One combination only: equal thirds of the three tracks, reset every 6 months.
# Round 4, fixed 2026-12-25 before its research starts
New user goal: crypto account 60% a year, US-market account 50% a year, each a strategy with several rules by market state. Tracks: c_playbook, c_experts (crypto); u_playbook, u_broad (US). Frozen on data to 2020-12-31, opened once.
MET (crypto): neighbour-median CAGR >= 60% on the user's coins AND on coins incl. dead ones for 2021-01..2026-11, AND >= 60% on the user's coins from 2022.
MET (US): neighbour-median CAGR >= 50% for 2021-01 to the last date of its data AND from 2022. "Partly met" = only the primary run clears the target.
This test window has been opened three times already for other rules, so a pass would still need forward confirmation.
Fixed before opening c_playbook (2026-12-25): c_playbook is the PRIMARY crypto strategy of round 4 (best design result, clean audit); c_experts is secondary. Whatever 2021-2026 shows, the choice between them is not changed by it. No parameter will be changed after opening.
Opened 2026-12-25: c_playbook (13.8 / neighbours 8.6 user, 12.8 / 7.9 pit, 1.7 from 2022), c_experts (39.5 / 36.4 user, 31.1 / 28.8 pit, 19.9 / 20.4 from 2022): crypto target of 60% NOT MET by either.
Round 4B, fixed before its research: tracks u_lead and u_event on the whole US market (design 2012-07..2020-12, test 2021-01..2026-01-28). Same US criterion: neighbour-median CAGR >= 50% from 2021 AND from 2022, at 0.10% a side. This wider universe has not been opened after 2020 before, except that the data checks printed a few split dates and jumps.
Before opening: the candidate with the higher neighbour median over 2012-07..2020-12 after audit is the primary one.
Fixed before opening u_playbook: it is the only S&P-universe candidate of round 4; no parameter changes after opening.
Opened 2026-12-25: u_playbook 17.5 / neighbours 14.8, DD -53, from 2022 16.2 / 14.0: US target of 50% NOT MET on the S&P universe.
Round 4B, written 2026-12-25 before opening:
- Data corrected after the audits and before any look past 2020: ticker-to-company matching (55 wrong index names became 4-5), big falls that had been booked as stock splits (e.g. DOCU 2021-12), missing splits, 11 copied holiday sessions, names barred for gold, gambling, cannabis, lending. Listed the largest unadjusted one-day jumps up to 2026 while doing so (names and dates, no strategy result).
- The price source holds names delisted before 2018 only rarely, so design results for 2012-2017 are flattered. From 2018 on 31-86 liquid names a year stop trading in it.
- Design on corrected data, neighbour median 2012-07..2020-12: u_event 28.5, u_lead 27.4. (Audited on the old data: 26.3 and 26.4.) PRIMARY = u_event, on the corrected data. Both are opened once; no change afterwards.
Opened 2026-12-25: u_event 8.2 / neighbours 11.2, from 2022 5.4 / 9.8, DD -49; u_lead 7.7 / 4.4, from 2022 7.1 / 3.7, DD -65: US target of 50% NOT MET on the whole market.

# Round 5 (2026-12-27): crypto only, 60% a year
Goal typed by the user: one crypto strategy that averages 60% a year, found by unusual means. Written before any result on the new universe.
- Universe: every coin ever quoted in USDT or BTC on Binance spot (delisted included), minus the types barred in screen.py. Point in time: 90+ days of history and a 30-day median dollar volume >= $3m.
- Rules of trade unchanged: spot, long only, no leverage, decision at the close of t, fill at the open of t+1, 0.15% a side (0.30% also reported because small coins cost more), cash 0%.
- Research sees data to 2020-12-31 only. Models may be refitted forward in the test, using only data that was past at each refit; the recipe is frozen.
- MET = median of 20 jittered neighbours >= 60% a year over 2021-01-01..2026-11-30 at 0.15% a side, on this universe with dead coins, AND >= 60% from 2022-01-01. PARTLY MET = the first but not the second. A primary run above 60% with a neighbour median below it is not a pass.
- Each frozen track is opened once. The number of openings is reported: about 20 crypto rules were opened on these years before, and the designers know roughly what crypto did in 2021-2026, so even a pass needs forward confirmation.
- Second check on a pass: coins never listed on Binance (other exchanges), same frozen recipe.
Round 5, written before any opening and before the ranker's report was in:
- Data for the freeze and the test is bx/v2 (blind data check of 2026-12-27: wrong opens on first USDT days, one false split, BTC-quoted highs and lows; 27 tokens barred, 25 doubtful ones barred, 9 allowed back). Builders worked on the first version; their parameters are not touched, only the data folder changes.
- PRIMARY = the track with the highest neighbour median (20 draws) over 2019-01..2020-12 on bx/v2/design after audit. Others are secondary. Also reported, fixed now: MIX = one third of the money in each track, reset every 91 days.
- "killed" tracks are still opened as secondary, because the reason of the kill (a tie with a simpler rule) is itself worth knowing. Each is opened once. No parameter changes after opening.
Round 5, second note, written before any opening (2026-12-27, about 19:35 UTC):
- Selection scores on bx/v2/design, neighbour median 2019-01..2020-12: stack 265.6, ranker (four fixed ranks, no learning) 201.6, adaptive 138.3, learned 82.9. PRIMARY = stack. Everything else is secondary.
- "learned" was added before opening because the ranker's auditor found that the best learned model (trees with hourly inputs) had passed its four kill tests although the builder reported it as failed. Rebuilt as its own track, refitted each quarter. Its neighbour draws change the model too (label length, trees, 70% of the inputs), so its median is lower than the 157 quoted in development, where only the trading settings moved.
- MIX stays one third stack, ranker, adaptive. All four tracks and the mix are opened in one go, once, with open5.py (it refuses to run twice or after a file change). That makes 5 openings in this round, about 25 crypto rules in all on 2021-2026.
- What I expect: 10-25%/yr, about 5% chance for the primary to be MET.
- "learned" was audited (clean, no change). Frozen files and their md5 are in round5/frozen5.json; the commit that carries this line was pushed before the opening.

# Round 5c (2026-12-27, about 20:50 UTC), written before any price of these coins was downloaded
- Lead: module t2 of the frozen stack (calm leaders under a two-horizon breadth gate), seen AFTER the round 5 opening. On Binance it gave 60.5%/yr from 2021 (neighbour median 53.2) and 5.8% from 2022, so it cannot pass on Binance whatever happens here.
- New data: coins on KuCoin spot (delisted ones included, from its public archive) that never had a USDT or BTC pair on Binance spot. Same code, same parameters, same 40 neighbours (draws 1-40), same costs 0.15% a side (0.30% also shown), same eligibility (90 days, 30-day median volume >= $3m, on KuCoin alone). BTC is not allowed as a pick. Token screen by project type, done by name and category before any return is computed.
- Confirmed = neighbour median >= 60%/yr from 2021 AND from 2022. Selection skill = central setting above the 95th percentile of 200 random books under the same gate, in both windows. Otherwise the lead is dropped as a route to 60%.
- One run. Expectation: not confirmed (these coins are smaller than Binance's).
- Change of source before any price was looked at: KuCoin's archive starts only on 2022-12-31, so Gate's public archive is used instead (daily candles from 2019-12, delisted coins included). Everything else as written above.
- After counting coins (volume only, no return computed): the $3m floor leaves a median of 4-6 coins a day in 2021-2023, too few for a breadth gate. It is still run as the registered test; a second run with every floor divided by 6 ($0.5m central; median 10-109 coins a day) is reported beside it and is the one with power. Both must agree for "confirmed". Token screen: tokenised stocks and funds by Gate's own category; memes, lending and yield, staking wrappers, stablecoins, leveraged or perpetual venues, exchange tokens, fan tokens by name (list in nb/run_gate.py). Doubtful means out.
- After the run: the list of barred names is in panel_gate.py, not run_gate.py. 17 names that some neighbour settings held had not been reviewed; everything not reviewed was taken out and the same run repeated (result_corrected.txt). Verdict unchanged. This is a second run on these data, for the screen only.

# Round 6 (2026-12-27, about 22:25 UTC), written before any of these sources was downloaded
- Idea: everything so far was price and volume (plus bitcoin's own network data and funding as an on/off sign). This round asks whether information about each coin that is not its spot price picks coins or times the market: (A) positioning of futures traders, (B) revenue, activity and money locked of the project, (C) announcements of the exchange, read and classified, (D) US buyers on Coinbase against the rest of the world, (E) a model that learns from all of them together. Futures data is information only; nothing but spot coins is ever held.
- Coins: the same allowed Binance spot list, dead ones included (bx/v2). Same engine, close t to open t+1, 0.15% a side (0.30% also shown), cash 0%, 90 days and $3m floor.
- Split: most of these sources start in 2020-2021, so research may use data up to 2023-12-31 only. 2024-01..2026-11 is cut out of the research folder and opened once. It is blind for these signals, but not for the direction of the market, which is known.
- MET = neighbour median (20 draws) >= 60% a year on 2024-01..2026-11 AND >= 60% on 2021-01..2026-11 (2021-2023 of it is research data). Nothing less is called success.
- USEFUL (not the goal) = on 2024-01..2026-11 the neighbour median beats all three: bitcoin above its 50-day average, D1 on the same years with dead coins, and the 95th percentile of 200 random picks under the same market gate; fall from the top not deeper than 45%.
- PRIMARY = the track with the highest neighbour median on 2022-01..2023-12 of the research window after the audit (2021 lifts everything, so it does not choose). All others are secondary. MIX = equal money in every audited track, reset every 91 days.
- Signs and lags are written down from reasoning before a signal is compared with returns; every signal tried is counted and reported, also the failed ones. A value on row t must have been public by the close of day t (sources published a day later are shifted one more day).
- About 25 crypto rules were opened on 2021-2026 before; this round adds at most 6. Even a pass needs the forward test.
- What I expect: MET about 3%. USEFUL about 25%.
Round 6, freeze (2026-12-28, about 02:10 UTC), written before 2024-2026 was opened for any of these signals:
- Five tracks after audit (all five needed small repairs; every repair that changed a result lowered it). Neighbour median 2022-01..2023-12, %/yr: fusion 86.6, crowd 63.9, dollar 58.6, business 49.6, news 30.7. PRIMARY = fusion. The others and MIX are secondary.
- 257 signals or signal sets were tried in all (45, 34, 28, 29, 121), plus some hundreds of gate and book variants, all on 2020-07..2023-12. These design figures are therefore inflated.
- What the auditors found: no track picks coins clearly better than price or chance; what is new is timing, above all one rule (buy a falling market once most coins have negative funding), and it rests on about ten episodes.
- "Random picks" for the USEFUL test = 200 books of the same number of names, renewed every 7 days among eligible coins, with the track's own daily exposure. D1 with dead coins from 2024-01 is 5.8%/yr (already known).
- What I expect for 2024-01..2026-11: fusion 0-30%/yr, chance of MET about 4%. Known weakness, named by the builders and left unrepaired because it could not be repaired blind: every track holds altcoins, never bitcoin alone, so it suffers when bitcoin rises without them.
- Files and md5: round6/frozen6.json. Opened once with open6.py, 20 draws.
