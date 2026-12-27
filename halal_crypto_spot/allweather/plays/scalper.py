"""The SHORT-TERM specialist: trades of 4 to 24 hours, a different one for each kind of market. Spot, long only, weight in [0, 1], cash when idle. All decisions at a closed 5-minute bar, traded at the next open.
UNITS: N = one normal daily move (phases.py: 90-day volatility). A normal move over W hours = N x sqrt(W / 24). Times are UTC. "Yesterday" = the 24 hours that ended when the clock below restarted.

1 BREAKOUT, for hot_up, calm_up (trend up) and recovery, down (trend young or against us). Eight clocks, each with its own 24-hour day, starting at 00, 03, 06, ... 21 h.
  A clock fires at its day's first 5-minute close above: day's open + K x yesterday's (high - low). K = 0.5 in hot_up and calm_up, K = 1.0 in recovery and down. Once a day at most; if the first cross comes in another phase, that day is lost.
  If yesterday's range was zero (exchange closed, as on 5-9 January 2015) the clock does not trade that day.
  After firing it stays long for 24 hours (hot_up, calm_up) or 18 hours (recovery, down). If it fires again while long, the time starts again, so nothing is sold and bought back.
    brk    each clock moves 1/8 of the account: the position grows by itself while the move keeps being confirmed.
    vote   the same clocks, but all in while 4 or more of the 8 are long, else nothing. Fewer and larger orders.
2 FLUSH, for crash and wild_range: buy a sudden fall. Three equal thirds; each buys when the fall over its window is that many normal moves for the window: 1 hour 4.0, 2 hours 3.0, 4 hours 2.5. Each sells 4 hours after it bought.
    flush  no stop and no target (targets at half or all of the fall did not help).
3 RIDE, for hot_up: be long while new 1-day highs keep coming: buy at a close above every close of the last 24 hours, sell when 16 hours have passed without another one.
    ride
4 ALL  the largest of brk and ride, plus flush, at most 1. calm_range: always cash, nothing short-term paid there.
    all

WHEN THE PHASE CHANGES an open position is not sold at once: it runs to the end of its own clock (at most 24 hours), only new buying stops. Selling at the crash label was tested and changed nothing.
NOT USED, because they added nothing dependable in both 2014-2017 and 2018-2019: stops, trailing stops, profit locks, keeping strong positions longer, a cost gate learned from past trades, volume, noon momentum (below cost once the day may
  start at other hours), Monday drive (little more than the ordinary drift of its phases), and every trade of 5 to 60 minutes (128 versions, none earned the 0.40% round trip in 2018-2019; the best needed a fee under 0.14% per side to pay in both samples).

RESULT, % of the account per day net of 0.20% per side, 2014-17 / 2018-19 / 2020, worst fall 2014-20:
  brk 0.188 / 0.084 / 0.110, -15%.   vote 0.218 / 0.095 / 0.105, -23%.   flush 0.044 / 0.052 / -0.092, -37%.   ride 0.086 / 0.047 / 0.019, -31%.   all 0.248 / 0.147 / 0.012, -45%.
Rules and numbers were chosen on 2013-2019 out of about 700 scored settings; 2020 was opened once, afterwards, and changed nothing here.
WARNING: on 12 March 2020 the crash half of flush lost about a third of the account in one day. Buying falls in 'crash' at full size is not safe; flush in 'wild_range' held up (+73 basis points gross per trade in 2020). 'all' carries that loss too."""
import numpy as np, pandas as pd, numba as nb, lib, phases
from lib import to5
H = 12                                                                                      # 5-minute bars in an hour
K = {"hot_up": .5, "calm_up": .5, "recovery": 1., "down": 1.}; HOLD = {"hot_up": 24, "calm_up": 24, "recovery": 18, "down": 18}      # breakout size, hours held
CLOCKS = tuple(range(0, 24, 3)); VOTE = 4; FALLS = ((1, 4.), (2, 3.), (4, 2.5)); FLUSH_HOLD = 4; RIDE_HOLD = 16
MEANT_FOR = {"brk": tuple(K), "vote": tuple(K), "flush": ("crash", "wild_range"), "ride": ("hot_up",), "all": tuple(K) + ("crash", "wild_range")}


@nb.njit(cache=True)
def _clock(o, h, l, c, minute, k, hold, start):
    """One 24-hour clock starting at minute `start`: 1 while long, else 0. k > 0 = this phase may buy; k < 0 = only watch (the cross uses up the day)."""
    w = np.zeros(len(c)); hi = -np.inf; lo = np.inf; size = level0 = np.nan; done = True; left = 0
    for t in range(len(c)):
        if minute[t] == start: size, level0, hi, lo, done = hi - lo, o[t], -np.inf, np.inf, False
        hi = max(hi, h[t]); lo = min(lo, l[t]); left = max(left - 1, 0)
        if not done and size > 0 and np.isfinite(size) and c[t] > level0 + abs(k[t]) * size:
            done = True
            if k[t] > 0: left = max(left, hold[t])
        w[t] = left > 0
    return w


@nb.njit(cache=True)
def _timer(signal, bars, renew):
    """Long for `bars` bars after a signal. renew: a new signal while long starts the time again."""
    w = np.zeros(len(signal)); left = 0
    for t in range(len(signal)):
        left = max(left - 1, 0)
        if signal[t] and (renew or left == 0): left = bars
        w[t] = left > 0
    return w


def clocks(D, P):
    """The eight breakout clocks, one column each (0 or 1)."""
    b = D.bars("5min"); k = P.map(K).fillna(-1.).to_numpy(); hold = (P.map(HOLD).fillna(0).to_numpy() * H).astype(np.int64); m = (b.index.hour * 60 + b.index.minute).to_numpy()
    return pd.DataFrame({s: _clock(*(b[x].to_numpy() for x in "ohlc"), m, k, hold, 60 * s) for s in CLOCKS}, b.index)


def play(D, P):
    c = D.bars("5min")["c"]; lc = np.log(c); N = to5(phases.features(D)["N"], "4h", D); on = {n: P.isin(p) for n, p in MEANT_FOR.items()}; q = clocks(D, P)
    flush = sum(_timer((on["flush"] & (lc.diff(w * H) < -z * N * (w / 24)**.5)).to_numpy(), FLUSH_HOLD * H, False) for w, z in FALLS) / len(FALLS)
    x = pd.DataFrame({"brk": q.mean(axis=1), "vote": (q.sum(axis=1) >= VOTE).astype(float), "flush": flush, "ride": _timer((on["ride"] & (c > c.rolling(24 * H).max().shift(1))).to_numpy(), RIDE_HOLD * H, True)}, c.index)
    x["all"] = np.minimum(1., x[["brk", "ride"]].max(axis=1) + x["flush"]); return x
