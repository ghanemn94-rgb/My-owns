# Track news - hypotheses, written before any return was looked at (only event counts were seen)
Event time t = day of release; entry open t+1. Abnormal = coin minus equal-weight of all eligible coins. "+" = expected to beat the market.
Sample counts are for eligible coins (90 days old, 3m a day) 2020-07..2023-12, and are small: most classes have 10-130 events a year.

## Event classes (event studies day +1..+60, and "event in the last 28 days" as a 0/1 cross-section signal)
| id | signal | sign | horizon | reason |
|---|---|---|---|---|
| E01 | ev_tag_removed | + | 28 | risk label gone, funds may buy again. No case before 2024 in the data: cannot be tested, must stay out |
| E02 | upgrade ahead: days_to_upgrade 1..30 | + | to the date | known date, traders buy ahead ("buy the rumour") |
| E03 | upgrade passed: days_to_upgrade 0..-10 | - | 14 | those who bought ahead sell |
| E04 | ev_airdrop_support (coin held gets airdrop), first 7 days | + | 7 | must hold at the snapshot |
| E05 | ev_airdrop_support, day 8..35 | - | 28 | holders for the snapshot sell |
| E06 | ev_launchpool_staked | + | 7 | coins bought to be locked (almost only BNB: one coin, weak evidence) |
| E07 | ev_margin_or_futures_added (+evb) | - | 28 | shorting becomes possible, attention is bought at the notice |
| E08 | ev_new_pair (+evb) | + | 28 | new quote currency = new buyers; exchange sees rising demand |
| E09 | ev_margin_futures_loan_delist (+evb) | - | 28-60 | leverage buyers leave, first step to delisting |
| E10 | ev_risk_label_added / monitoring tag | - | 28-60 | forced and careful holders leave |
| E11 | ev_delisting_spot | - | all | out at once |
| E12 | ev_staking_or_earn_product | + | 28 | coins are locked, float falls |
| E13 | ev_trading_competition_or_promo | - | 28 | bought attention, volume farmed, fades |
| E14 | ev_token_swap_or_rename | - | 28-60 | rebranding of weak projects, supply changes |
| E15 | ev_network_integration | + | 28 | more use |
| E16 | ev_wallet_maintenance | 0 | - | PLACEBO: no reason for drift, gives the size of noise |
| E17 | evb_pair_removed (side pairs) | 0 | - | mostly the end of BUSD: second placebo |

## State signals (all eligible coins, rank correlation)
| id | signal | sign | horizon | reason |
|---|---|---|---|---|
| S01 | days since listing (listing age, capped; missing = neutral) | + | 28 | first year: insiders unlock, listing hype fades |
| S02 | ann_30d (titles naming the coin in 30 days) | + | 28 | exchange support and attention bring buyers |
| S03 | silence: days since any ev_ event | - | 28 | forgotten coins have no new buyers (mirror of S02, slower) |
| S04 | attention surprise: ann_7d minus ann_30d*7/30 | - | 7 | attention peaks are sold |
| S05 | good minus bad news count of 28 days (E04,E08,E12,E15,E02 minus E07,E09,E10,E13,E14) | + | 28 | sum of the above |
| S06 | reaction drift: abnormal return summed over news days only, last 28 days | + | 7-28 | news is digested slowly: moves with news go on |
| S07 | no-news move: abnormal return summed over days without news, last 7 days | - | 7 | moves without news revert |
| S08 | news-day reaction of the last event (abnormal return on t, only coins with an event in the last 7 days) | + | 28 | same as S06, cleaner event form |

Price-only controls (not news): M1 28-day return, M2 7-day return. News signals must add to them.

## Market signals (time series: next 28 and 90 days of the equal-weight market)
| id | signal | sign | reason |
|---|---|---|---|
| T01 | mkt_new_listings_30d against its own last 365 days | - | crowd of listings = late bull market, new supply |
| T02 | mkt_launchpools_30d, same | - | same |
| T03 | mkt_articles_30d against 365 days | - | exchange marketing peaks with the public |
| T04 | mkt_delistings_30d | - | clean-ups come in falling markets |
| T05 | mkt_new_listings_30d very low (bottom fifth of 365 days) | + | nobody issues at the bottom |
The market sample has about 2 cycles: whatever comes out is an anecdote unless it is strong within each year.

## Strategy planned beforehand
Base book: when the market rises (bitcoin and the equal-weight market above their mean of about 50 days) hold the strongest ~10 eligible coins by 28-day momentum, weekly; otherwise cash. News as (1) exclusion: E09, E10, E11 and any class that is really negative, (2) tilt: rank of S05/S06 added to the momentum rank. The gain of (1) and (2) over the base is the finding; also a pure news book (coins with good news in 28 days, same gate) against random picks.
A signal keeps this sign. What turns out the other way is reported, not flipped.
Mon Dec 28 00:00:35 UTC 2026
