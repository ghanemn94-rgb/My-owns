"""Reversal / event family: seven different reasons to be long for a few days that do not need a trend to be running.
Chosen on 2014-2017 only. 0 = 'no setup now' (not 'sell'): these are part-time experts, so ADD or MAX them with others instead of averaging their zeros; NaN = warm-up.
Weights are 0/1, or thirds where three neighbouring settings of the same rule vote (so no single threshold matters).
4h experts (cost 0.20%): capitulation, rejection, calm_breakout.   Once a day at 00:00 UTC (cost 0.15% alone): uptrend_dip, volume_up_day, turn_of_month, weekend_dip."""
import numpy as np, pandas as pd, numba as nb
DAILY_EXPERTS = ("uptrend_dip", "volume_up_day", "turn_of_month", "weekend_dip"); HOLD = 30        # 30 4h bars = 5 days, one common holding time for the three 4h experts


@nb.njit(cache=True)
def _hold(en, ex, mx):
    """Long from an entry signal until the exit signal or mx bars. A new signal on the bar of leaving keeps the position without trading; signals while long do not extend it."""
    w = np.zeros(len(en)); p = 0; k = 0
    for i in range(len(en)):
        if p:
            k += 1
            if ex[i] or k >= mx: p = 0
        if p == 0 and en[i] and not ex[i]: p = 1; k = 0
        w[i] = p
    return w


def _pos(en, mx, ex=None): return pd.Series(_hold(en.to_numpy(bool), np.zeros(len(en), bool) if ex is None else ex.to_numpy(bool), mx), en.index)


def experts(D):
    b, d = D.bars("4h"), D.bars("1D"); c, C = b["c"], d["c"]; r, R = np.log(c).diff(), np.log(C).diff(); sd, SD = r.rolling(180).std(), R.rolling(30).std(); X, Y = {}, {}          # sd = 30 days of returns in both clocks
    ret = lambda x, k, s: np.log(x / x.shift(k)) / s / k ** .5                                                                                                                   # k-bar return in normal-sized moves
    # 1 forced selling: the last 1, 2 or 3 days fell more than 2.5 / 2.75 / 3 normal moves
    z = pd.concat([ret(c, k, sd) for k in (6, 12, 18)], axis=1).min(axis=1, skipna=False); X["capitulation"] = sum(_pos(z < -t, HOLD) for t in (2.5, 2.75, 3.)) / 3
    # 2 sell-off refused inside one 4h bar: range 2.5 / 3 / 4 times the usual one and more than half of it is lower wick
    rg = np.log(b["h"] / b["l"]); q = rg / rg.rolling(180).median(); wick = np.minimum(b["o"], c) - b["l"] > .5 * (b["h"] - b["l"]); X["rejection"] = sum(_pos(wick & (q > t), HOLD) for t in (2.5, 3., 4.)) / 3
    # 3 compression -> expansion: 7-day volatility under 70% of the 60-day one, then a close above the 5 / 10 / 20 day high
    calm = (r.rolling(42).std() / r.rolling(360).std()).shift(1) < .7; X["calm_breakout"] = sum(_pos(calm & (c > b["h"].shift(1).rolling(n).max()), HOLD) for n in (30, 60, 120)) / 3
    # 4 deep pullback (5-day fall over 1.5 normal moves) while above the 200-day average; out above the 10-day average or after 10 days
    Y["uptrend_dip"] = _pos((ret(C, 5, SD) < -1.5) & (C > C.rolling(200).mean()), 10, C > C.rolling(10).mean())
    # 5 attention: an up day on 1.25 / 1.5 / 2 times the volume of the 30 days before it; hold 4 days
    v = d["v"] / d["v"].shift(1).rolling(30).median(); Y["volume_up_day"] = sum(_pos((v > t) & (R > 0), 4) for t in (1.25, 1.5, 2.)) / 3
    # 6 month-turn money flow: long on the last day of a month and the first 4 days of the next
    t = d.index + pd.Timedelta("1D"); Y["turn_of_month"] = pd.Series(((t.day == t.days_in_month) | (t.day <= 4)).astype(float), d.index)
    # 7 thin weekend market fell: buy Monday 00:00 UTC, sell Wednesday 00:00 UTC
    Y["weekend_dip"] = _pos((d.index.dayofweek == 6) & (C < C.shift(2)), 2)
    H = lambda y: y.set_axis(y.index + pd.Timedelta("20h")).reindex(b.index).ffill(); E = pd.DataFrame({**X, **{k: H(y) for k, y in Y.items()}})
    E[E.index < b.index[0] + pd.Timedelta("199D20h")] = np.nan; return E
