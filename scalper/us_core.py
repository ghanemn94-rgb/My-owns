"""US leveraged-ETF system: one rule set shared by the backtest, the paper ledger and the live signal.

Input is 5-minute regular-session bars shaped (days, 78): 09:30 bar = column 0, 15:55 bar = column 77.

A) Weak-close dip buy: a few minutes before the bell, if the price of the ETF (or of SPY) sits in the bottom 30 % of its own
   day range, own the ETF from now to the same time tomorrow. Size: min(100 %, 6 % / 20-day volatility of the ETF).
   Stop: at every half hour from 10:00, if the ETF is 1.5 daily volatilities below yesterday's close, sell and stay in cash until the next bell.
   On a day that starts with a dip position nothing else is traded in that sleeve.
B) Intraday momentum ("noise area"), only on days without a dip position, only in the direction of the opening gap, one entry a day:
   every 30 minutes compare price with a band around the open whose width is the average absolute move-from-open at that same
   time of day over the previous 14 sessions. Gap up and price above band and VWAP -> long. Gap down and price below both -> short
   through the inverse ETF. Back inside -> flat for the rest of the day. Always flat at the close.
C) Idle money: a sleeve without a dip position holds UPRO (3x S&P 500) from the bell before to an event day (last session before a holiday,
   FOMC statement day). Sold at the first momentum entry, at 13:55 on FOMC days, or at the bell.
One position per sleeve at most, so margin is never needed.
"""
import numpy as np

LOOK, STEP, IBS_MAX, VOL_N = 14, 6, 0.30, 20          # sessions, 5-min bars per decision, dip threshold, vol window
K = 78 // STEP                                        # 13 half-hour segments
RISK, STOP, FOMC_BAR = 0.06, 1.5, 53                  # dip size = RISK / volatility, stop distance in volatilities, bar that opens at 13:55
UPRO_COST, UPRO_NIGHT = 5e-4, 1.5e-4                  # per side; fee and financing per night when UPRO is rebuilt as 3 x SPY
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


def dip_size(returns):
    """share of the sleeve for a dip position. returns: decision-to-decision returns of the ETF, today's included"""
    r = np.asarray(returns)[-VOL_N:]; r = r[np.isfinite(r)]; return min(1.0, RISK/r.std()) if len(r) >= VOL_N else 1.0


def stop_bar(rel, sigma, bars, last):
    """first bar whose close triggers the stop, or None. rel: price / yesterday's close per bar; bars: finished bars; last: bars before the decision at the bell"""
    if not np.isfinite(sigma): return None
    return next((m for m in range(STEP-1, min(bars, last-1), STEP) if rel[m] < 1-STOP*sigma), None)


def run(a, spy, cost=5e-4, n_bars=None, size=1.0, event=None):
    """a, spy: dicts of (D,78) arrays for the same days (ETF and SPY). event: per day None / 'holiday' / 'fomc'. size: scale of everything.
    returns dict with the daily net return, positions and diagnostics.
    Simplified on purpose: decisions at the bell use the price at 15:55 (live 15:57) and are filled at the close, no fill delay, inverse ETF = -1 x the ETF,
    UPRO = 3 x SPY. That makes it a little better than the 1-minute engine behind the published numbers (README). cost: flat cost per side."""
    a, spy = fill(a), fill(spy); D = len(a["o"]); mv = np.abs(a["c"]/a["o"][:, :1]-1); cl, sc = a["c"][:, -1], spy["c"][:, -1]; nb = np.full(D, 78) if n_bars is None else n_bars
    gap, sgap, sig, n = np.zeros(D), np.zeros(D), np.zeros((D, 2)), np.array([session_bars(x)-1 for x in nb]); px = a["c"][np.arange(D), n-1]
    for d in range(D):
        sig[d] = ibs({k: a[k][d] for k in "hlc"}, n[d]), ibs({k: spy[k][d] for k in "hlc"}, n[d])
        if d: gap[d] = split_adjusted_gap(a["o"][d, 0], cl[d-1])-1; sgap[d] = split_adjusted_gap(spy["o"][d, 0], sc[d-1])-1
    day_ret = (1+gap)*cl/a["o"][:, 0]-1; d2d = np.r_[np.nan, cl[:-1]/px[:-1]*(1+gap[1:])*px[1:]/a["o"][1:, 0]-1]          # close to close, decision to decision
    dip = np.zeros(D+1)                                                         # dip[d]: weight carried into day d
    for d in range(D): dip[d+1] = dip_size(d2d[:d+1]) if np.fmin(*sig[d]) < IBS_MAX else 0.
    W, held, ev, stopped, costs = np.zeros((D, K)), np.zeros(D), np.zeros(D, bool), np.zeros(D, bool), np.zeros(D); prev_ev = False
    ev_next = [False]+[bool(event[d]) and np.isfinite(sgap[d]) and np.isfinite(spy["o"][d, 0]) for d in range(1, D)]+[False] if event is not None else [False]*(D+1)
    for d in range(D):
        o, c = a["o"][d], a["c"][d]; h = dip[d]; left = 0.                       # left: weight still held at the bell
        if h:
            rel = (1+gap[d])*c/o[0]; m = stop_bar(rel, day_ret[max(0, d-VOL_N):d].std() if d >= VOL_N else np.nan, nb[d], n[d]); stopped[d] = m is not None
            x = rel[-1] if m is None else (1+gap[d])*o[m+1]/o[0]; held[d] = h*(x-1); W[d] = h
            if m is None: left = h*x/(1+held[d])
            else: W[d, (m+1)//STEP:] = 0; costs[d] = h*x*cost
        else:
            if d >= LOOK: W[d] = momentum_path({k: a[k][d] for k in "ohlcv"}, mv[d-LOOK:d], cl[d-1], min(nb[d], n[d]))[0]          # n: no entry at the closing bell itself
            q = np.r_[o[::STEP], c[-1]]; held[d] = (1+W[d]*(q[1:]/q[:-1]-1)).prod()-1; costs[d] = np.abs(np.diff(np.r_[0, W[d], 0])).sum()*cost
            if ev_next[d]:                                                      # UPRO, bought at yesterday's bell
                ev[d] = True; e = np.nonzero(W[d])[0]; out = min(e[0]*STEP if len(e) else 78, FOMC_BAR if event[d] == "fomc" else 78); s = spy["o"][d]; x = (1+sgap[d])*(s[out] if out < 78 else sc[d])/s[0]
                held[d] += 3*(x-1)-UPRO_NIGHT; prev_ev = out == 78
                if not prev_ev: costs[d] += UPRO_COST
        new_ev = ev_next[d+1] and dip[d+1] == 0; costs[d] += abs(dip[d+1]-left)*cost + (new_ev != prev_ev)*UPRO_COST; prev_ev = new_ev
    return dict(net=size*(held-costs), W=W*size, dip=dip[:D]*size, dip_next=dip[1:]*size, event=ev, stopped=stopped, costs=costs, ibs=sig, bh=day_ret)
