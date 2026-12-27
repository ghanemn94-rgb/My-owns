"""The falling-market specialist: what to do in 'down' and in 'crash', and how to be holding something when the turn comes. The normal answer is CASH; Bitcoin is held only about 1% of the time by the first two plays.

N = one normal daily move (standard deviation of 4-hour returns over 90 days x sqrt(6), the unit of phases.py). All decisions are made at a bar's close and traded at the next 5-minute open.

crash_half  THE MAIN PLAY, for 'crash'. One purchase per crash, with half of the capital, at the moment the crash phase begins (price 6 N below its 7-day high: the 'panic sale').
            Sell everything at the first 4-hour close at or above the average of the last 20 four-hour closes (80 hours), or after 3 days, whichever is first. The position is kept if the phase changes meanwhile.
            NO second purchase in the same crash: second and later purchases lost money (a crash that needs them is a real bear leg). NO stop: every stop tried sold at the bottom and made both the average and the worst loss worse. The size is the protection.
down_burst  For 'down'. A day that suddenly breaks out of the quiet: when a 5-minute close is above the day's open + 1.0 x yesterday's high-low range, buy; sell when that day ends. At most one purchase a day; if the first cross comes in another phase, that day is lost.
            The 'day' starts at 00, 06, 12 or 18 UTC: four equal parts of 12.5% of capital each (together at most 50%), so that no lucky starting hour is chosen. The position is kept to the end of its day if the phase changes.
value_panic For 'crash' in a cheap market, held through the turn. At each start of a crash while MVRV (market value / value at which coins last moved, from the chain, latest published) is under 1.0, buy 10% of capital, at most 30% in all.
            Sell all when MVRV is above 1.5, or 365 days after the first purchase. Only two cases existed before 2020 (2015 and 2018-19): this is a belief with a cap on it, not a proven rule.
bear_all    The three together: the sum of their weights, at most 1."""
import numpy as np, pandas as pd, numba as nb, phases
from lib import to5, FIVE
AVG, HOLD, HALF = 20, 3 * 288, .5                      # 4h closes in the average; longest hold in 5-minute bars; size of the crash purchase
BURST, STARTS, PART = 1.0, (0, 6, 12, 18), .125        # multiple of yesterday's range; hours at which a 'day' starts; size of each part
CHEAP, DEAR, LOT, CAP, YEAR = 1.0, 1.5, .10, .30, 365 * 288   # MVRV to buy under and to sell over; size of a purchase; most of it; longest hold
MEANT_FOR = {"crash_half": ("crash",), "down_burst": ("down",), "value_panic": ("crash",), "bear_all": ("down", "crash")}


@nb.njit(cache=True)
def _hold(buy, sell, longest, lot, cap):
    """Buy `lot` whenever buy is true (up to cap), sell everything when sell is true or `longest` bars after the first purchase."""
    w = 0.; t0 = 0; W = np.zeros(len(buy))
    for t in range(len(buy)):
        if w > 0 and (sell[t] or t - t0 >= longest): w = 0.
        elif buy[t] and not sell[t] and w < cap - 1e-9:
            if w == 0: t0 = t
            w = min(cap, w + lot)
        W[t] = w
    return W


def play(D, P):
    b = D.bars("5min"); i = b.index; start = (P.eq("crash") & P.shift().ne("crash")).to_numpy(); close4 = (i.hour % 4 == 3) & (i.minute == 55)
    c = D.bars("4h")["c"]; back = to5((c >= c.rolling(AVG).mean()).astype(float), "4h", D).eq(1).to_numpy() & close4; out = {"crash_half": _hold(start, back, HOLD, HALF, HALF)}
    down = P.eq("down").to_numpy(); burst = np.zeros(len(i))
    for h in STARTS:
        day = (i - pd.Timedelta(hours=h)).floor("1D"); g = b.groupby(day); span = (g["h"].max() - g["l"].min()).shift().reindex(day).to_numpy(); hit = pd.Series(b["c"].to_numpy() > g["o"].transform("first").to_numpy() + BURST * span, i)
        first = (hit & hit.groupby(day).cumsum().eq(1)).to_numpy(); e = i + FIVE; end = np.asarray((e.hour == h) & (e.minute == 0)); burst += _hold(first & down, end, 288, PART, PART)
    out["down_burst"] = burst; mvrv = to5(D.feed("chain", "1D")["CapMVRVCur"], "1D", D).to_numpy(); out["value_panic"] = _hold(start & (mvrv < CHEAP), mvrv > DEAR, YEAR, LOT, CAP)
    w = pd.DataFrame(out, i); w["bear_all"] = w.sum(axis=1).clip(upper=1.); return w
