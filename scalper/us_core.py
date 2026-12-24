"""US leveraged-ETF system: one rule set shared by the backtest, the paper ledger and the live signal.

Input is 5-minute regular-session bars shaped (days, 78): 09:30 bar = column 0, 15:55 bar = column 77.

A) Weak-close dip buy: a few minutes before the bell, if the price of the ETF (or of SPY) sits in the bottom 30 % of its own
   day range, own the ETF from now to the same time tomorrow. While a dip position is open nothing else is traded in that sleeve.
B) Intraday momentum ("noise area"), only on days without a dip position, only in the direction of the opening gap, one entry a day:
   every 30 minutes compare price with a band around the open whose width is the average absolute move-from-open at that same
   time of day over the previous 14 sessions. Gap up and price above band and VWAP -> long. Gap down and price below both -> short
   through the inverse ETF. Back inside -> flat for the rest of the day. Always flat at the close.
One position per sleeve at most, so margin is never needed.
"""
import numpy as np

LOOK, STEP, IBS_MAX, VOL_N = 14, 6, 0.30, 20          # sessions, 5-min bars per decision, dip threshold, vol window
K = 78 // STEP                                        # 13 half-hour segments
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
    a["v"] = np.nan_to_num(a["v"]); return a


def split_adjusted_gap(o0, prev_close):
    """open / previous close. A jump that sits within 12 % of a usual split ratio is read as a split; any other jump is a real move."""
    j = o0 / prev_close
    if j > 1.6 or j < .62:
        e = np.abs(np.log(SPLITS / j)); i = np.argmin(e)
        if e[i] < .12: j /= SPLITS[i]
    return j


def momentum_path(day, hist_moves, prev_close, bars=None):
    """positions decided at the close of bars 6,12,...,72 -> array of K segment positions (index 0 = 09:30-10:00, always 0)."""
    o, h, l, c, v = (day[k] for k in "ohlcv"); bars = 78 if bars is None else bars; P = np.zeros(K); pos = 0; entered = False
    op = o[0]; p = op/split_adjusted_gap(op, prev_close) if np.isfinite(prev_close) else op; ub, lb = max(op, p), min(op, p); gap = np.sign(op-p)
    pv = np.cumsum((h+l+c)/3*v); vv = np.cumsum(v); info = []
    for k in range(1, K):
        m = k*STEP - 1
        if m >= bars: P[k:] = pos; break
        s = hist_moves[:, m].mean(); U, B = ub*(1+s), lb*(1-s); x = c[m]; w = pv[m]/vv[m] if vv[m] > 0 else x
        if pos == 1 and x < max(U, w) or pos == -1 and x > min(B, w): pos = 0
        if pos == 0 and not entered:
            if gap > 0 and x > U and x > w: pos, entered = 1, True
            elif gap < 0 and x < B and x < w: pos, entered = -1, True
        P[k] = pos; info.append(dict(k=k, price=float(x), upper=float(U), lower=float(B), vwap=float(w), gap=int(gap), pos=pos))
    return P, info


def ibs(day, bars):
    """where the last price sits between the day's low (0) and high (1), using the first `bars` bars"""
    if not np.isfinite(day["c"][bars-1]): return np.nan
    hi, lo = np.nanmax(day["h"][:bars]), np.nanmin(day["l"][:bars]); return (day["c"][bars-1]-lo)/max(hi-lo, 1e-9)


def session_bars(last_bar_count):
    """78, or 42 when the finished session stopped at 13:00"""
    return 42 if last_bar_count <= 42 else 78


def run(a, spy, cost=5e-4, vol_target=None, n_bars=None, cap=1.0):
    """a, spy: dicts of (D,78) arrays for the same days (ETF and SPY). returns dict with daily net return, positions and diagnostics.
    Simplified on purpose: dip decision with the price at 15:55 (live 15:57), held close to close, no fill delay, inverse ETF = -1 x the ETF.
    That makes it a little better than the 1-minute engine behind the published numbers (README). cost: flat cost per side."""
    a, spy = fill(a), fill(spy); D = len(a["o"]); mv = np.abs(a["c"]/a["o"][:, :1]-1); cl = a["c"][:, -1]; nb = np.full(D, 78) if n_bars is None else n_bars
    P = np.zeros((D, K)); gap = np.zeros(D); sig = np.zeros((D, 2))
    for d in range(D):
        day = {k: a[k][d] for k in "ohlcv"}; n = session_bars(nb[d])-1; sig[d] = ibs(day, n), ibs({k: spy[k][d] for k in "hlc"}, n)
        if d: gap[d] = split_adjusted_gap(a["o"][d, 0], cl[d-1])-1
        if d >= LOOK: P[d] = momentum_path(day, mv[d-LOOK:d], cl[d-1], min(nb[d], n))[0]      # n: no entry at the closing bell itself
    dip = np.r_[0, (np.fmin.reduce(sig[:-1], 1) < IBS_MAX)*1.]; W = np.where(dip[:, None] > 0, 1., P)
    px = np.concatenate([a["o"][:, ::STEP], cl[:, None]], 1); seg = px[:, 1:]/px[:, :-1]-1
    day_ret = (1+gap)*np.prod(1+seg, 1)-1
    sc = np.full(D, float(cap))
    if vol_target:
        for d in range(D): sc[d] = min(cap, vol_target/day_ret[d-VOL_N:d].std()) if d >= VOL_N else 0
    tr = np.abs(np.diff(np.concatenate([dip[:, None], W], 1), axis=1)).sum(1) + np.abs(np.r_[dip[1:], 0]-W[:, -1])
    held = np.where(dip > 0, day_ret, (1+W*seg).prod(1)-1)
    return dict(net=sc*(held-tr*cost), W=W*sc[:, None], dip=dip*sc, scale=sc, trades=tr, ibs=sig, bh=day_ret)
