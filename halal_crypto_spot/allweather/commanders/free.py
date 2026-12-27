"""CONTROL, not a candidate: the same kinds of play with NO market phases, on the same four clocks. If this does as well as allweather.py, the phases have not earned their place.
All in at a new 10-day high, out at a 5-day low; panic scalp at any time; breakout clocks at 1.0 x yesterday's range, 18 hours, at most 50%; one purchase per crash. The largest weight counts, changes under 25 points are not traded."""
import numpy as np, pandas as pd, numba as nb, lib
from plays import ranger, scalper, bear
from commanders import table, allweather


@nb.njit(cache=True)
def _channel(c, hi, lo):
    w = np.zeros(len(c)); on = 0.
    for i in range(len(c)):
        if on > 0 and c[i] <= lo[i]: on = 0.
        elif on == 0 and c[i] >= hi[i] and c[i] > lo[i]: on = 1.
        w[i] = on
    return w


def one(D):
    P = lib.phase5(D); c = np.log(D.bars("4h")["c"]); always = lambda n: P.where(P == "warmup", n); t = pd.Series(_channel(c.to_numpy(), c.rolling(60).max().fillna(np.inf).to_numpy(), c.rolling(30).min().fillna(np.inf).to_numpy()), c.index)
    a = pd.concat([lib.to5(t, "4h", D).fillna(0.), ranger.play(D, always("wild_range"))["scalp"], scalper.play(D, always("down"))["brk"].clip(upper=.5), bear.play(D, P)["crash_half"]], axis=1); return pd.Series(table._patient(a.max(axis=1).to_numpy(), table.STEP), a.index)


def weights(D): return allweather.on_clocks(one, D)
