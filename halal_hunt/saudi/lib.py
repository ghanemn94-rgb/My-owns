"""Track S (Saudi main market) loader and account simulator.

    from lib import load_panel, load_index, universe, simulate_weights, simulate_slots, metrics, check_causal, truncate

Rows are exchange sessions, columns are share codes. Row t of every array is known at the close of session t.
Prices are adjusted for bonus issues, capital cuts and rights issues (not for cash dividends), with the as-traded level of
the last day of the panel as the unit. Cash dividends are in P.div (on the ex-date) and are paid to the account by the simulators.
Rules of PROTOCOL.md: decide at the close of t, trade at the open of t+1, no buy when that open is at the upper limit, no sale when it
is at the lower limit (the order waits), an order is at most 1% of the 20-session median value traded, 0.20% cost a side.
"""
import os
from types import SimpleNamespace
import numpy as np, pandas as pd
from numba import njit

ROOT = '/home/user/My-owns/halal_hunt/data/saudi'
SAR = 3.75
CAPITAL = 50_000 * SAR                    # SAR
COST = 0.0020                             # per side; stress 0.0040
START = np.datetime64('2010-03-01')       # first session that counts for track S; earlier rows are history for look-backs only
SEAL = np.datetime64('2021-01-01')

def _guard():
    if os.environ.get('HUNT_UNLOCK') != '1': raise PermissionError('sealed period (2021 and later) is locked; HUNT_UNLOCK=1 is for the final check only')

def _med20(v, main):
    """median of the last 20 sessions of value traded, a session without a trade counts as 0; NaN before 20 sessions of listing"""
    x = np.where(main, np.nan_to_num(v), np.nan)
    return pd.DataFrame(x).rolling(20, min_periods=20).median().values

def _finish(Z, U):
    P = SimpleNamespace(**Z); P.dates = P.dates.astype('datetime64[D]'); T, C = P.close.shape
    P.raw_close = P.raw; del P.raw
    P.tradable = P.traded & ~P.synth & P.main
    u = U.set_index('code').reindex(P.codes); P.names = u.name.values; P.sector = u.sector.values
    P.halal = u.halal.values.astype(bool); P.fund = (u.type != 'equity').values
    lim = np.where(P.up > 0, P.up / P.ref - 1, np.nan); e = .35 * P.tick
    band = np.where(lim > .25, .30, np.where(lim > .15, .20, .10))                           # nominal band
    P.lu_open = np.isfinite(P.up) & ((P.open >= P.up - e) | (P.open >= P.ref * (1 + band * .985)))      # open at the upper limit: no buy
    P.ld_open = np.isfinite(P.dn) & ((P.open <= P.dn + e) | (P.open <= P.ref * (1 - band * .985)))      # open at the lower limit: no sale
    P.lu_close = np.isfinite(P.up) & ((P.close >= P.up - e) | (P.close >= P.ref * (1 + band * .97)))
    P.ld_close = np.isfinite(P.dn) & ((P.close <= P.dn + e) | (P.close <= P.ref * (1 - band * .97)))
    P.close_ff = pd.DataFrame(P.close).ffill().values                                        # last known close, for valuation
    P.med20 = _med20(P.value, P.main)
    # end of life: row after the last trade, and the share of the last close that is paid out
    P.exit_row = np.full(C, T + 10); P.exit_pay = np.ones(C); dead = u.dead.fillna('').values
    for j in range(C):
        r = np.flatnonzero(P.traded[:, j]); last = r[-1] if len(r) else -1
        if last < T - 60 and dead[j] == '' and P.dates[-1] >= SEAL: P.exit_row[j] = last + 1; P.exit_pay[j] = 0.   # ended without a known reason: worth 0
        if dead[j] and last < T - 10: P.exit_row[j] = last + 1; P.exit_pay[j] = 1. if dead[j] == 'merger' else 0.
    P.i0 = int(np.searchsorted(P.dates, START)); P.pos = {int(c): j for j, c in enumerate(P.codes)}
    return P

def load_panel(sealed=False):
    """Wide arrays, sessions x codes. sealed=False: 2009-01-03 to 2020-12-31 (score from P.i0 = 2010-03-01 on).
    sealed=True: 2009 to 2026, needs HUNT_UNLOCK=1; P.i1 is the first sealed row.
    Fields (T x C): open high low close vwap value(SAR) raw_close ref up dn tick div med20 close_ff | traded tradable synth main lu_open
    ld_open lu_close ld_close (bool) | age (sessions since the listing) . Per code: codes names sector halal fund exit_row exit_pay."""
    if sealed: _guard()
    Z = dict(np.load(ROOT + ('/_sealed/panel_full.npz' if sealed else '/panel_design.npz')))
    if not sealed: assert Z['dates'].max() < SEAL
    P = _finish(Z, pd.read_csv(ROOT + '/universe.csv')); P.i1 = int(np.searchsorted(P.dates, SEAL)); return P

def load_index(sealed=False, dates=None):
    """TASI (price index, no dividends): DataFrame date -> close src open high low. open/high/low exist from 2014 only. dates: align to these rows"""
    d = pd.read_csv(ROOT + '/index.csv', parse_dates=['date'])
    if sealed: _guard(); d = pd.concat([d, pd.read_csv(ROOT + '/_sealed/index.csv', parse_dates=['date'])])
    d = d.set_index('date').sort_index()
    if dates is not None: d = d.reindex(pd.DatetimeIndex(dates)); d['close'] = d.close.ffill()
    return d

def universe(P, min_value=1e6, min_age=60, funds=False):
    """bool T x C, known at the close of t: halal, listed on the main market for min_age sessions, traded today, median value at least min_value SAR"""
    return P.tradable & P.halal[None, :] & (funds | ~P.fund[None, :]) & (P.age >= min_age) & (np.nan_to_num(P.med20) >= min_value)

def truncate(P, t):
    """copy of the panel that ends with row t (as it was known at the close of t)"""
    Q = SimpleNamespace(**P.__dict__); T = len(P.dates)
    for k, v in P.__dict__.items():
        if isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == T and k not in ('codes', 'names', 'sector', 'halal', 'fund', 'exit_row', 'exit_pay'): setattr(Q, k, v[:t + 1].copy())
    Q.exit_row = np.full(len(P.codes), t + 11); Q.exit_pay = np.ones(len(P.codes)); return Q

def check_causal(fn, P, rows=8, seed=0):
    """fn(P) -> array T x C (or a tuple of them). True when the values of row t do not change if all later rows are removed."""
    f = lambda x: x if isinstance(x, tuple) else (x,)
    A = f(fn(P)); ok = True
    for t in sorted(np.random.default_rng(seed).choice(np.arange(P.i0, len(P.dates) - 1), rows, replace=False)):
        for a, b in zip(A, f(fn(truncate(P, int(t))))):
            x, y = np.asarray(a[t], float), np.asarray(b[t], float); same = np.allclose(x, y, rtol=1e-9, atol=1e-12, equal_nan=True)
            if not same: print('row', t, P.dates[t], 'changes when the future is removed:', int((~np.isclose(x, y, equal_nan=True)).sum()), 'values'); ok = False
    return ok

@njit(cache=True)
def _sell(px, q, cost): return q * px * (1 - cost)

@njit(cache=True)
def _run_w(W, dec, O, B, S, CF, D, trd, lu, ld, med, xr, xp, cap0, cost, part, i0, i1, buy_wait, band):
    """core of simulate_weights. B/S: price paid by a buyer / received by a seller"""
    T, C = O.shape; q = np.zeros(C); od = np.zeros(C); wait = np.zeros(C, np.int64); cash = cap0
    eq = np.full(T, np.nan); st = np.zeros(10); trn = np.zeros(T); npos = np.zeros(T, np.int64)
    for t in range(i0, i1):
        for c in range(C):                                    # before the open: end of life, dividends for yesterday's holders
            if q[c] > 0 and t >= xr[c]: cash += q[c] * CF[t - 1, c] * xp[c]; st[7] += 1; q[c] = 0.; od[c] = 0.
            if q[c] > 0 and D[t, c] > 0: cash += q[c] * D[t, c]; st[8] += q[c] * D[t, c]
        for c in range(C):                                    # sales first
            if od[c] < 0:
                if q[c] <= 0: od[c] = 0.; continue
                if not trd[t, c]: st[2] += 1; continue
                if ld[t, c]: st[3] += 1; continue
                m = med[t - 1, c]; m = m if m > 0 else 0.
                x = min(-od[c], q[c]); y = min(x, part * m / O[t, c])
                if y < x * .999999: st[4] += 1
                if y <= 0: continue
                cash += _sell(S[t, c], y, cost); st[5] += y * S[t, c] * cost; trn[t] += y * S[t, c]; st[0] += 1
                q[c] -= y; od[c] += y
                if q[c] * O[t, c] < 1e-6: q[c] = 0.; od[c] = 0.
                if od[c] > -1e-12: od[c] = 0.
        need = 0.; f = np.zeros(C)
        for c in range(C):
            if od[c] > 0:
                wait[c] += 1; ok = True
                if not trd[t, c]: st[2] += 1; ok = False
                elif lu[t, c]: st[1] += 1; ok = False
                if ok:
                    m = med[t - 1, c]; m = m if m > 0 else 0.
                    f[c] = min(od[c], part * m / O[t, c])
                    if f[c] < od[c] * .999999: st[6] += 1
                    need += f[c] * B[t, c] * (1 + cost)
        k = 1. if need <= cash or need <= 0 else cash / need
        for c in range(C):
            if od[c] > 0:
                if f[c] > 0:
                    x = f[c] * k; cash -= x * B[t, c] * (1 + cost); st[5] += x * B[t, c] * cost; trn[t] += x * B[t, c]; st[0] += 1
                    q[c] += x; od[c] = od[c] - f[c]           # the part that cash could not pay is dropped
                    if od[c] * O[t, c] < 1.: od[c] = 0.
                if wait[c] >= buy_wait: od[c] = 0.
        if cash < 0: cash = 0. if cash > -1e-6 else cash
        e = cash; n = 0
        for c in range(C):
            if q[c] > 0: e += q[c] * CF[t, c]; n += 1
        eq[t] = e; npos[t] = n
        if dec[t]:                                  # decision at this close
            for c in range(C):
                w = W[t, c]; w = w if w > 0 else 0.
                if not CF[t, c] > 0: od[c] = 0.; continue
                d = w * e / CF[t, c] - q[c]
                if w == 0: d = -q[c]
                elif abs(d) * CF[t, c] < band * e: d = 0.
                od[c] = d; wait[c] = 0
    return eq, trn, npos, st, q, cash

STAT = ['fills', 'buy refused, open at upper limit', 'order waited, no trading', 'sale refused, open at lower limit', 'sale cut by the 1% rule', 'cost paid SAR',
        'buy cut by the 1% rule', 'positions ended by delisting or merger', 'dividends SAR', '-']

def _prices(P, fill):
    if fill == 'open': return P.open, P.open
    if fill == 'worst': return np.fmax(P.open, P.vwap), np.fmin(P.open, P.vwap)   # worse of the open and the day's average price
    raise ValueError(fill)

def simulate_weights(P, W, cost=COST, fill='open', capital=CAPITAL, part=0.01, buy_wait=10**6, band=0.0, start=None, end=None):
    """W: T x C target weights decided at the close of row t (sum <= 1, no leverage, no shorts). A row that is entirely NaN = no decision, the
    orders of the last decision go on waiting. In a decision row NaN or 0 = sell. fill: 'open', or 'worst' (worse of open and VWAP).
    buy_wait: sessions after which an unfilled buy is cancelled. band: differences below band x equity are not traded.
    start, end: rows (default P.i0 and the end); decisions from row start on. Returns dict: equity (SAR at each close), dates, stats, turnover, npos."""
    T, C = P.close.shape; W = np.asarray(W, float); assert W.shape == (T, C)
    i0 = P.i0 if start is None else start; i1 = T if end is None else end
    dec = np.isfinite(W).any(1); s = np.nansum(np.where(W > 0, W, 0), 1); assert s.max() <= 1 + 1e-9, 'weights above 100%'; assert not (W < 0).any(), 'no shorts'
    B, S = _prices(P, fill)
    eq, trn, npos, st, q, cash = _run_w(W, dec, P.open, B, S, P.close_ff, P.div, P.tradable, P.lu_open, P.ld_open, P.med20, P.exit_row, P.exit_pay,
                                        float(capital), cost, part, i0, i1, int(buy_wait), band)
    return dict(equity=eq[i0:i1], dates=P.dates[i0:i1], stats={k: float(v) for k, v in zip(STAT, st)}, turnover=trn[i0:i1], npos=npos[i0:i1], shares=q, cash=cash)

@njit(cache=True)
def _run_s(SC, EX, O, B, S, CF, D, trd, lu, ld, med, xr, xp, cap0, cost, part, i0, i1, slots, hold, stop, take, buy_wait, minfill):
    T, C = O.shape; q = np.zeros(C); st = np.zeros(10); cash = cap0; eq = np.full(T, np.nan); trn = np.zeros(T); npos = np.zeros(T, np.int64)
    od = np.zeros(C); wait = np.zeros(C, np.int64); val = np.zeros(C)      # od: 1 buy waits, -1 sale waits; val: SAR wanted
    ent = np.zeros(C, np.int64); epx = np.zeros(C); paid = np.zeros(C); got = np.zeros(C); why = np.zeros(C, np.int64); TR = np.zeros((200000, 7)); nt = 0; e = cash
    for t in range(i0, i1):
        if t > i0:
            for c in range(C):
                if q[c] > 0 and t >= xr[c]:
                    x = q[c] * CF[t - 1, c] * xp[c]; cash += x; got[c] += x; st[7] += 1; q[c] = 0.; od[c] = 0.
                    if nt < len(TR): TR[nt, 0] = c; TR[nt, 1] = ent[c]; TR[nt, 2] = t; TR[nt, 3] = paid[c]; TR[nt, 4] = got[c]; TR[nt, 5] = 9; TR[nt, 6] = epx[c]; nt += 1
                if q[c] > 0 and D[t, c] > 0: x = q[c] * D[t, c]; cash += x; got[c] += x; st[8] += x
            for c in range(C):
                if od[c] < 0:
                    if not trd[t, c]: st[2] += 1; continue
                    if ld[t, c]: st[3] += 1; continue
                    m = med[t - 1, c]; m = m if m > 0 else 0.
                    y = min(q[c], part * m / O[t, c])
                    if y < q[c] * .999999: st[4] += 1
                    if y <= 0: continue
                    x = _sell(S[t, c], y, cost); cash += x; got[c] += x; st[5] += y * S[t, c] * cost; trn[t] += y * S[t, c]; st[0] += 1; q[c] -= y
                    if q[c] * O[t, c] < 1e-6:
                        q[c] = 0.; od[c] = 0.
                        if nt < len(TR): TR[nt, 0] = c; TR[nt, 1] = ent[c]; TR[nt, 2] = t; TR[nt, 3] = paid[c]; TR[nt, 4] = got[c]; TR[nt, 5] = why[c]; TR[nt, 6] = epx[c]; nt += 1
            for c in range(C):
                if od[c] > 0:
                    wait[c] += 1
                    if not trd[t, c]: st[2] += 1
                    elif lu[t, c]: st[1] += 1
                    else:
                        m = med[t - 1, c]; m = m if m > 0 else 0.
                        v = min(val[c], part * m)
                        if v < val[c] * .999999: st[6] += 1
                        v = min(v, cash / (1 + cost) * O[t, c] / B[t, c])
                        if v >= minfill * val[c] and v > 0:
                            y = v / O[t, c]; x = y * B[t, c]; cash -= x * (1 + cost); st[5] += x * cost; trn[t] += x; st[0] += 1
                            q[c] = y; ent[c] = t; epx[c] = B[t, c]; paid[c] = x * (1 + cost); got[c] = 0.; od[c] = 0.; continue
                    if wait[c] >= buy_wait: od[c] = 0.
        if cash < 0 and cash > -1e-6: cash = 0.
        e = cash; n = 0
        for c in range(C):
            if q[c] > 0: e += q[c] * CF[t, c]; n += 1
        eq[t] = e; npos[t] = n
        # decisions at this close
        busy = 0
        for c in range(C):
            if q[c] > 0:
                if od[c] == 0:
                    r = CF[t, c] / epx[c] - 1; w = 0
                    if EX[t, c]: w = 1
                    elif t - ent[c] + 1 >= hold: w = 2
                    elif r <= -stop: w = 3
                    elif r >= take: w = 4
                    if w: od[c] = -1.; why[c] = w
                if od[c] == 0: busy += 1
            elif od[c] > 0: busy += 1
        free = slots - busy
        if free > 0:
            s = np.full(C, -np.inf)
            for c in range(C):
                if q[c] == 0 and od[c] == 0 and np.isfinite(SC[t, c]): s[c] = SC[t, c]
            for c in np.argsort(-s)[:free]:
                if s[c] > -np.inf: od[c] = 1.; wait[c] = 0; val[c] = e / slots
    return eq, trn, npos, st, TR[:nt], q, cash

def simulate_slots(P, score, exit=None, slots=10, hold=10**6, stop=np.inf, take=np.inf, buy_wait=5, cost=COST, fill='open', capital=CAPITAL, part=0.01, minfill=0.1, start=None, end=None):
    """Equal slots. score: T x C, NaN = no entry; at each close the free slots go to the highest scores (each worth equity/slots), bought at the next open.
    exit: bool T x C, sell at the next open. hold: number of sessions held (bought at the open of day 1, sold at the open after day `hold`).
    stop / take: fractions measured on closes against the entry price, executed at the next open. A buy that cannot be filled waits up to buy_wait
    sessions; a buy that the 1% rule cuts below minfill of the slot is not made. Returns the dict of simulate_weights plus trades (DataFrame)."""
    T, C = P.close.shape; score = np.asarray(score, float); assert score.shape == (T, C)
    EX = np.zeros((T, C), np.bool_) if exit is None else np.asarray(exit, np.bool_); i0 = P.i0 if start is None else start; i1 = T if end is None else end
    B, S = _prices(P, fill)
    eq, trn, npos, st, TR, q, cash = _run_s(score, EX, P.open, B, S, P.close_ff, P.div, P.tradable, P.lu_open, P.ld_open, P.med20, P.exit_row, P.exit_pay, float(capital), cost, part,
                                            i0, i1, int(slots), int(hold), float(stop), float(take), int(buy_wait), float(minfill))
    tr = pd.DataFrame(TR, columns=['code', 'entry_row', 'exit_row', 'paid', 'got', 'why', 'entry_px']); c = tr.code.astype(int).values
    tr['code'] = P.codes[c] if len(tr) else []; tr[['entry_row', 'exit_row']] = tr[['entry_row', 'exit_row']].astype(int); tr['entry'] = P.dates[tr.entry_row.values]; tr['exit'] = P.dates[tr.exit_row.values]
    tr['ret'] = tr.got / tr.paid - 1; tr['why'] = tr.why.astype(int).map({1: 'signal', 2: 'time', 3: 'stop', 4: 'take', 9: 'delisted or merged'})
    return dict(equity=eq[i0:i1], dates=P.dates[i0:i1], stats={k: float(v) for k, v in zip(STAT, st)}, turnover=trn[i0:i1], npos=npos[i0:i1], trades=tr, shares=q, cash=cash)

def metrics(R, dates=None):
    """R: result of a simulator, or an equity array with its dates. per_day_pct is the figure of the protocol: net % per session, compounded"""
    e, d = (R['equity'], R['dates']) if isinstance(R, dict) else (np.asarray(R, float), np.asarray(dates)); d = pd.DatetimeIndex(d); n = len(e) - 1; r = e[1:] / e[:-1] - 1
    g = np.log(e[-1] / e[0]) if e[-1] > 0 else -np.inf; dd = e / np.maximum.accumulate(e) - 1; yr = (d[-1] - d[0]).days / 365.25; m = pd.Series(e, index=d).resample('ME').last().pct_change().dropna()
    h = n // 2; y = pd.Series(e, index=d).resample('YE').last(); y = (y / y.shift().fillna(e[0]) - 1)
    o = dict(per_day_pct=100 * (np.exp(g / n) - 1), cagr_pct=100 * (np.exp(g / yr) - 1), max_dd_pct=100 * dd.min(), sharpe=float(np.sqrt(250) * r.mean() / r.std()) if r.std() > 0 else np.nan,
             months_up_pct=100 * float((m > 0).mean()), worst_month_pct=100 * float(m.min()) if len(m) else np.nan, half1_per_day_pct=100 * (np.exp(np.log(e[h] / e[0]) / h) - 1), half2_per_day_pct=100 * (np.exp(np.log(e[-1] / e[h]) / (n - h)) - 1),
             end_equity=float(e[-1]), sessions=n, by_year={int(k.year): round(100 * float(v), 1) for k, v in y.items()})
    o = {k: (float(v) if isinstance(v, np.floating) else v) for k, v in o.items()}
    if isinstance(R, dict): o.update(turnover_per_year=float(R['turnover'].sum() / np.nanmean(e) / yr), avg_positions=float(R['npos'].mean()), invested_note='idle cash earns 0', stats=R['stats'])
    return o
