"""Clock rule "strong UTC day + turn of the month". Daily bars, long BTC or cash, about 0.1 target changes per day.
Decided at 00:00 UTC, when the daily bar t (00:00-23:59 UTC) has closed; executed at the open of day t+1 (00:00 UTC). Weight is 1 or 0.
  TR(t)  = max(high(t), close(t-1)) - min(low(t), close(t-1))
  ATR(t) = simple mean of TR(t-14) .. TR(t-1)            (14 days, day t itself excluded)
  strong(t) = close(t) > open(t) + 1.0 * ATR(t)          (opening-range breakout from 00:00 UTC that is still standing at the day's end)
  long during day t+1 if strong(s) is true for any s in t-6 .. t   (hold 7 days after the last strong day; a new strong day restarts the count),
  or if day t+1 is the 1st, 2nd or 3rd of a calendar month (UTC); otherwise cash. No stop, no target, no trend filter.
Warm-up: ATR undefined (first 14 full bars after the first one) -> strong is False; the month-turn part works from the first bar.
Cost 0.15% per side. Uses o, h, l, c only (no n, tb, v)."""
import numpy as np, pandas as pd
KIND, FREQ, COST = "weights", "1D", .0015
N, K, HOLD, TURN = 14, 1.0, 7, 3


def position(get, n=N, k=K, hold=HOLD, turn=TURN):
    d = get("1D"); p = d["c"].shift(); tr = np.maximum(d["h"], p) - np.minimum(d["l"], p); atr = tr.rolling(n).mean().shift(1)
    strong = (d["c"] > d["o"] + k * atr).astype(float); w = strong.rolling(hold, min_periods=1).max()
    nxt = (d.index + pd.Timedelta(days=1)).day                      # calendar day on which the weight will be held
    return pd.Series(np.maximum(w.to_numpy(), (np.asarray(nxt) <= turn).astype(float)), d.index)
