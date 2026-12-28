# Track dollar: hypotheses (written before any return was looked at; only coverage and value ranges had been printed)
All windows trailing, known at the close of t, traded at the open of t+1. "z over own history" = (short mean - long mean)/long std.
Horizon: 7 and 28 days are both tested; the one marked * is the one I believe in.
Known structural break inside the design period: the zero-fee bitcoin promotion on the offshore exchange (2022-07 .. 2023-03) inflates its BTC volume and trades, so every volume ratio that contains BTC is suspect; ETH and coin medians are the clean versions.

## Per coin (rank correlation across eligible coins; missing = middle rank; also reported inside the listed coins only)
C1 share_chg      cb_share_7d - cb_share_30d                                         + *7  US dollar volume gains on the world: gathering by larger money
C2 share_up60     cb_share_30d - the same 60 days before                             + *28 the slow version
C3 share_calm     C2 rank, counted only if |30-day return| is in the calmer half     + *28 gathering before the price moves (the main idea)
C4 share_level    cb_share_30d                                                       + *28 US/institution-held coins, better quality
C5 prem_7         cb_premium_rel_7d                                                  + *7  dollar buyers pay more, demand lasts days to weeks
C6 prem_30        30-day mean of cb_premium_rel (>=15 days)                          + *28 the slow version
C7 list_new       1 if listed on Coinbase 1..30 days ago, else 0 (unlisted 0)        - *28 hype of the first days is sold
C8 list_mid       1 if listed 31..180 days ago                                       + *28 new pool of buyers, hype gone (weak belief)
C9 taker_7        taker-buy share 7d minus 90d mean, dollar weighted                 + *7  aggressive buyers lead
C10 taker_30      taker-buy share over 30 days (level)                               + *28 persistent aggressive buying
C11 taker_calm    C10 minus what the 30-day return explains (cross-section residual) + *28 buying that has not yet moved the price
C12 size_up       log(average trade size 7d / 90d)                                   + *28 larger traders arrive
C13 size_calm     C12 residual to the 30-day return                                  + *28 the same without the price part
C14 trades_up     log(trades 7d / 90d)                                               - *28 crowd attention, later reversal
C15 vol_up        log(volume 7d / 90d)                                               + *7  volume before price
C16 vol_calm      C15 residual to the 30-day return                                  + *28 volume rises while the price is calm
C17 cb_flow       log(Coinbase dollar volume 7d / 90d) minus log(panel 7d / 90d)     + *7  C1 in proportional form, not favouring high-share coins
Price controls, not information: P1 30-day return, P2 90-day return, P3 7-day return, P4 30-day volatility, P5 size (30-day dollar volume).

## Market gauges (time series; next 7- and 28-day return of BTC and of the equal-weighted eligible basket)
M1 prem_btceth7   mean of btc/eth premium_fx_7d                                      + *7  American demand
M2 prem_btceth30  30-day mean of btc/eth premium_fx                                  + *28 the slow, persistent version; negative = distribution
M3 usdt_7         usdt_usd 7d mean - 90d mean (before 2021-05: median coin premium)  + *7  USDT discount = stress, USDT above par = offshore money coming in
M4 cbvol          log(cb_vol_ratio_7d / 90d mean of the ratio)                       + *28 US participation rises
M5 ethshare       eth_cb_share_30d minus 60 days before                              + *28 the same, free of the BTC zero-fee break
M6 newlist        cb_new_90d relative to its 365-day mean                            - *28 listing waves mark froth
M7 mkttaker7      taker-buy share of all eligible coins (coin median), 7d - 90d      + *7  aggressive buyers in the whole market
M8 mkttaker30     the same, 30d - 180d                                               + *28 slow version
M9 mktsize        median coin's log(trade size 30d / 180d)                           + *28 larger traders come back
M10 mktvol        log(panel volume 30d / 180d)                                       + *28 new money
M11 prembreadth   share of listed coins with premium_fx_7d > 0, 7d                   + *7  breadth of dollar demand
M12 dipbuy        on days when BTC is 10% or more below its 14-day high: M1 as value + *7  Americans buying a fall = rebound; Americans selling = no rebound
Price controls: BTC over its 50-day mean, share of coins over their own 50-day mean.

## Building plan (before results)
Market part: exposure in steps from a few yes/no votes (price trend + the gauges that keep their sign), coin part: top K of eligible coins by mean rank of the surviving signals (+ price rank only if stated), volume-limited equal weights, weekly rebalancing. The information version is always compared with the same book without the information. Missing values = middle rank; the "has the value" book is run beside it.
