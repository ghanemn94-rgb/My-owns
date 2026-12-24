"""US leveraged-ETF system: one rule, one decision a day. Shared by the backtest, the paper ledger and the live signal.

Input is 5-minute regular-session bars shaped (days, 78): 09:30 bar = column 0, 15:55 bar = column 77.

Half of the money for each ETF. Three minutes before the bell: if the price of the ETF (or of SPY) sits in the bottom 30 % of its own
day range, own the ETF from now to the same time tomorrow, otherwise hold cash. Size: min(100 %, 6 % / 20-day volatility of the ETF).
Never short, never on margin, no day trades.
"""
import numpy as np

IBS_MAX, VOL_N, RISK = 0.30, 20, 0.06                  # weak-close threshold, volatility window, size = RISK / volatility
SPLITS = np.array([2, 3, 4, 5, 10, .5, 1/3, .25, .2, .1, 1/15, 1/10])


def fill(a):
    """forward-fill missing closes inside a day and patch o/h/l with the last close. A gap at the open takes the first real open of that day."""
    a = {k: np.array(v, float) for k, v in a.items()}; c = a["c"]
    for i in np.nonzero(~np.isfinite(a["o"][:, 0]))[0]:
        f = np.nonzero(np.isfinite(a["o"][i]))[0]
        if len(f): a["o"][i, 0] = a["o"][i, f[0]]
    c[:, 0] = np.where(np.isfinite(c[:, 0]), c[:, 0], a["o"][:, 0])
    for j in range(1, c.shape[1]):
        m = ~np.isfinite(c[:, j]); c[m, j] = c[m, j-1]
    for k in "ohl":
        m = ~np.isfinite(a[k]); a[k][m] = c[m]
    return a


def split_adjusted_gap(o0, prev_close):
    """open / previous close. A jump that sits within 12 % of a usual split ratio is read as a split; any other jump is a real move."""
    j = o0 / prev_close
    if j > 1.6 or j < .62:
        e = np.abs(np.log(SPLITS / j)); i = np.argmin(e)
        if e[i] < .12: j /= SPLITS[i]
    return j


def range_position(a, d, bars):
    """where the last price of day d sits between that day's low (0) and high (1), using the first `bars` bars. NaN without data"""
    if not np.isfinite(a["c"][d, bars-1]): return np.nan
    hi, lo = np.nanmax(a["h"][d, :bars]), np.nanmin(a["l"][d, :bars]); return (a["c"][d, bars-1]-lo)/max(hi-lo, 1e-9)


def decision_bars(n_bars):
    """bars used for the decision of a finished session: all but the last one (the price at 15:55, or 12:55 on a half day)"""
    return np.where(np.asarray(n_bars) <= 42, 42, 78)-1


def returns(a, bars):
    """filled arrays -> close-to-close and decision-to-decision returns, split adjusted. bars: bars used for the decision of each day"""
    D = len(a["o"]); cl, px, o = a["c"][:, -1], a["c"][np.arange(D), bars-1], a["o"][:, 0]; gap = np.r_[1., [split_adjusted_gap(o[d], cl[d-1]) for d in range(1, D)]]
    return gap*cl/o-1, np.r_[np.nan, cl[:-1]/px[:-1]*gap[1:]*px[1:]/o[1:]-1]


def weight(position_etf, position_spy, d2d):
    """share of the ETF's half to hold until the next decision. d2d: decision-to-decision returns, today's included"""
    if not np.fmin(position_etf, position_spy) < IBS_MAX: return 0.
    r = np.asarray(d2d)[-VOL_N:]; r = r[np.isfinite(r)]; return min(1., RISK/r.std()) if len(r) >= VOL_N else 1.


def run(a, spy, cost=5e-4, n_bars=None, size=1.):
    """a, spy: dicts of (D,78) arrays for the same days (ETF and SPY). size: scale of everything. returns the daily net return and diagnostics.
    Simplified on purpose: decision at 15:55 (live 15:57), filled at the close. The published numbers come from the 1-minute engine (README). cost: per side."""
    a, spy = fill(a), fill(spy); D = len(a["o"]); n = decision_bars(np.full(D, 78) if n_bars is None else n_bars); day, d2d = returns(a, n)
    pos = np.array([(range_position(a, d, n[d]), range_position(spy, d, n[d])) for d in range(D)]); w = np.r_[0., [weight(*pos[d], d2d[:d+1]) for d in range(D)]]*size      # w[d]: carried into day d
    held = w[:-1]*day; left = w[:-1]*(1+day)/(1+held); costs = np.abs(w[1:]-left)*cost; return dict(net=held-costs, w=w[:-1], w_next=w[1:], costs=costs, position=pos, bh=day)
