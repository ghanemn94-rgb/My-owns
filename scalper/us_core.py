"""US leveraged-ETF scalper: one rule set shared by the backtest, the paper ledger and the live signal.

Input is 5-minute regular-session bars shaped (days, 78): 09:30 bar = column 0, 15:55 bar = column 77.

A) Intraday momentum ("noise area"): every 30 minutes compare price with a band around the open whose width is
   the average absolute move-from-open at that same time of day over the previous 14 sessions.
   Above band and VWAP -> long, below both -> short (inverse ETF), back inside -> flat. Always flat at the close.
B) Weak-close dip buy: if the 15:50 price sits in the bottom 30 % of the day's range, own the ETF from the close to the next close.
The two positions are added and clipped to +-1x of the sleeve, so margin is never needed.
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
    j = o0 / prev_close
    if j > 1.6 or j < .62: j /= SPLITS[np.argmin(np.abs(np.log(SPLITS / j)))]
    return j


def momentum_path(day, hist_moves, prev_close, bars=None):
    """positions decided at the close of bars 6,12,...,72 -> array of K segment positions (index 0 = 09:30-10:00, always 0)."""
    o, h, l, c, v = (day[k] for k in "ohlcv"); bars = 78 if bars is None else bars; P = np.zeros(K); pos = 0
    op = o[0]; p = prev_close if np.isfinite(prev_close) and .7 < op/prev_close < 1.4 else op; ub, lb = max(op, p), min(op, p)
    pv = np.cumsum((h+l+c)/3*v); vv = np.cumsum(v); info = []
    for k in range(1, K):
        m = k*STEP - 1
        if m >= bars: P[k:] = pos; break
        s = hist_moves[:, m].mean(); U, B = ub*(1+s), lb*(1-s); x = c[m]; w = pv[m]/vv[m] if vv[m] > 0 else x
        if pos == 1 and x < max(U, w): pos = 0
        if pos == -1 and x > min(B, w): pos = 0
        if x > U and x > w: pos = 1
        elif x < B and x < w: pos = -1
        P[k] = pos; info.append(dict(k=k, price=float(x), upper=float(U), lower=float(B), vwap=float(w), pos=pos))
    return P, info


def ibs_1550(day, end=78):
    """internal bar strength ten minutes before the bell: 15:50 on normal days, 12:50 on half days (end = 42 bars)"""
    n = end-2; hi, lo = np.nanmax(day["h"][:n]), np.nanmin(day["l"][:n]); return (day["c"][n-1]-lo)/max(hi-lo, 1e-9)


def session_bars(last_bar_count):
    """78, or 42 when the finished session stopped at 13:00"""
    return 42 if last_bar_count <= 42 else 78


def cash_rule(path, start):
    """cash account: once something was sold today its proceeds are unsettled, so no NEW intraday position is opened after a sale
    (the weak-close purchase at the bell is still fine: it is sold at the next close, after settlement).
    path: wanted position per half-hour segment, start: position carried from yesterday -> position actually held"""
    out = np.array(path, float); pos, sold = float(start), False
    for k, w in enumerate(out):
        if w != 0 and w != pos and (sold or pos != 0): w = 0.
        if w != pos: sold = sold or pos != 0; pos = w
        out[k] = w
    return out


def run(a, cost=5e-4, vol_target=None, n_bars=None, cash=True, cap=1.0):
    """a: dict of (D,78) arrays. returns dict with daily net return, positions and diagnostics.
    cost: flat cost per side. 5 bp is a cautious stand-in for the measured spreads + commissions used in research/us/sim.py."""
    a = fill(a); D = len(a["o"]); mv = np.abs(a["c"]/a["o"][:, :1]-1); cl = a["c"][:, -1]; nb = np.full(D, 78) if n_bars is None else n_bars
    P = np.zeros((D, K)); gap = np.zeros(D); ibs = np.zeros(D)
    for d in range(D):
        day = {k: a[k][d] for k in "ohlcv"}; ibs[d] = ibs_1550(day, session_bars(nb[d]))
        if d: gap[d] = split_adjusted_gap(a["o"][d, 0], cl[d-1])-1
        if d >= LOOK: P[d] = momentum_path(day, mv[d-LOOK:d], cl[d-1], nb[d])[0]
    dip = np.r_[0, (ibs[:-1] < IBS_MAX)*1.]; W = np.clip(P+dip[:, None], -1, 1)
    if cash: W = np.array([cash_rule(w, s) for w, s in zip(W, dip)])
    px = np.concatenate([a["o"][:, ::STEP], cl[:, None]], 1); seg = px[:, 1:]/px[:, :-1]-1
    day_ret = (1+gap)*np.prod(1+seg, 1)-1
    sc = np.full(D, float(cap))
    if vol_target:
        for d in range(D): sc[d] = min(cap, vol_target/day_ret[d-VOL_N:d].std()) if d >= VOL_N else 0
    tr = np.abs(np.diff(np.concatenate([dip[:, None], W], 1), axis=1)).sum(1) + np.abs(np.r_[dip[1:], 0]-W[:, -1])
    r = sc*(dip*gap + (W*seg).sum(1) - tr*cost)
    return dict(net=r, W=W*sc[:, None], dip=dip*sc, scale=sc, trades=tr, ibs=ibs, bh=day_ret)
