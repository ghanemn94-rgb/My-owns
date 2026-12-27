"""Seven market phases for Bitcoin, on the 4-hour clock, known at each 4-hour bar's close. Only closed bars of price are used. label(D) -> pd.Series of names.

ONE UNIT everywhere: N = one NORMAL DAILY MOVE = standard deviation of 4-hour log returns over the last 90 days x sqrt(6). Usually 3-5% (middle half of 2013-2020: 2.8-4.9%). All prices, highs and lows below are 4-hour closes, the current one included. All distances in N are measured in LOGS (6 N with N = 4% is a fall of 21%, not 24%). N needs at least 30 days of data.

Checked in this order at every 4-hour close; the first that is true names the phase:
1 crash       price is 6 N or more below its highest close of the last 7 days. It lasts until 5 days have passed without a new lowest close of that crash.
  TREND STATE UP: starts at a new 20-day high, ends at a 10-day low. DOWN: starts at a new 20-day low, ends at a 10-day high. Otherwise there is no trend.
2 hot_up      state UP and price has been 8 N or more above its 50-day average; stays hot until less than 4 N above it.
3 recovery    state UP, not hot, and price is still 10 N or more below its highest close of the last 365 days (a new uptrend inside or just after a bear market).
4 calm_up     state UP, not hot, near the yearly high (less than 10 N below it).
5 down        state DOWN.
6 wild_range  no trend; the volatility of the last 10 days is above its own middle value of the last 365 days (stays wild until it is under 0.8 of that value).
7 calm_range  no trend and not wild.
STABILITY: a new name must be at least 2 days old before the next change is accepted; only a crash may interrupt at once.
Averages use the full window named, or what exists so far in 2012. 'warmup' until 2012-05-09; every bar from 2013-01-01 on has a phase.

Chosen on 2013-2017 only, out of 30 definitions (6 trend measures, 22 changes of one number or one phase, 2 final candidates). Numbers are round. The hot, crash, volatility and yearly-high numbers were varied and nearby values score about the same;
the 20/10-day lengths of the trend state were taken as they are and not varied. 2018-2020 was looked at once, afterwards, and changed nothing."""
import numpy as np, pandas as pd
DAY = 6; NAMES = ("crash", "hot_up", "calm_up", "recovery", "wild_range", "calm_range", "down")


def features(D):
    """Everything the phases look at. c = log close, N = normal daily move, H = N above the 50-day average, F = N below the 7-day high (negative), Y = N below the 365-day high (negative), V = 10-day volatility / its 365-day median."""
    b = D.bars("4h")["c"]; c = np.log(b); r = c.diff(); N = r.rolling(90 * DAY, min_periods=30 * DAY).std() * DAY**.5; v = r.rolling(10 * DAY).std(); roll = lambda d, m=None: c.rolling(d * DAY, min_periods=m and m * DAY)
    return pd.DataFrame({"c": c, "N": N, "H": (c - np.log(b.rolling(50 * DAY, min_periods=25 * DAY).mean())) / N, "F": (c - roll(7).max()) / N, "Y": (c - roll(365, 60).max()) / N, "V": v / v.rolling(365 * DAY, min_periods=120 * DAY).median(),
                         "h20": roll(20).max(), "l20": roll(20).min(), "h10": roll(10).max(), "l10": roll(10).min()})


def label(D):
    f = features(D); ok = f.notna().all(axis=1).to_numpy(); out = []; trend = 0; hot = crash = wild = False; low = lowt = 0; name = "warmup"; since = 0
    for i, (c, N, H, F, Y, V, h20, l20, h10, l10) in enumerate(f.to_numpy().tolist()):
        if c >= h20: trend = 1
        elif c <= l20: trend = -1
        elif (trend == 1 and c <= l10) or (trend == -1 and c >= h10): trend = 0
        if not ok[i]: out.append("warmup"); continue
        if not crash and F < -6: crash, low, lowt = True, c, i
        elif crash and c < low: low, lowt = c, i
        elif crash and i - lowt >= 5 * DAY: crash = False
        hot = H > 8 or (hot and H > 4); wild = V > 1 or (wild and V > .8)
        new = "crash" if crash else ("hot_up" if hot else "recovery" if Y < -10 else "calm_up") if trend == 1 else "down" if trend == -1 else "wild_range" if wild else "calm_range"
        if new != name and (new == "crash" or name == "warmup" or i - since >= 2 * DAY): name, since = new, i
        out.append(name)
    return pd.Series(out, f.index, name="phase")
