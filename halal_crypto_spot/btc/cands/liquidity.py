"""LIQUIDITY - resting buy order that catches panic wicks, sold into the rebound (spot, long only, one position, whole account, idle cash earns 0).

Rule (1-minute Binance BTCUSDT bars, everything decided at the close of minute t-1 and valid for minute t only, i.e. the order is re-priced every minute):
  M240(t-1) = simple mean of the last 240 one-minute closes, minute t-1 included (undefined until 240 closes exist: that leg is then ignored).
  bid(t)    = max( 0.97 * close(t-1),  0.92 * M240(t-1) )         -> 3% under the last price (one-minute wick) or 8% under the 4-hour mean (fast crash), whichever is higher
  The engine skips the minute when bid >= close(t-1) (the order would cross the market) and fills only on a trade-through (low <= bid * (1 - 0.0002) and >= one tick below).
  After a fill at price b: resting sell at b * 1.04; if it has not been filled 240 minutes after the entry minute, sell at market at that minute's open. No stop. No new bid while in a position.
  Cost 0.20% per side on both legs. Fill size is limited to 10% of the minute's traded value for a 50,000 USD account (engine default).
No filter: daily trend, volatility state, time since the last crash, hour of day, volatility-scaled distances and stops were all tried and did not help on Aug 2017 - Dec 2019.
Uses only o,h,l,c,v (no n, tb). Warm-up: the 3% leg works from the first bar, the 8% leg from the 240th."""
import numpy as np, pandas as pd
KIND, FREQ = "limit", "1min"
WICK, CRASH, N, TP, SL, HOLD = .03, .08, 240, .04, 0., 240


def _mean(c, n):                                                 # exact-window mean: integer cents, so the value does not depend on where the history starts
    x = np.rint(c.to_numpy(float) * 100).astype(np.int64); s = np.r_[0, np.cumsum(x)]; m = np.full(len(x), np.nan); m[n - 1:] = (s[n:] - s[:-n]) / (100. * n) if len(x) >= n else m[n - 1:]; return m


def orders(get):
    c = get("1min")["c"]; f = lambda v: pd.Series(float(v), c.index); return dict(bid=pd.Series(np.fmax(c.to_numpy(float) * (1 - WICK), _mean(c, N) * (1 - CRASH)), c.index), tp=f(TP), sl=f(SL), hold=f(HOLD))


def bid(get): return orders(get)["bid"]
