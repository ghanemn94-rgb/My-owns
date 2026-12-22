"""Group swing_leaders_and_free: W6_LEADER_PULLBACK_RECLAIM + a free hunt (<= 80 cells). 2015-2020 only.
Core: every rule becomes a list of ORDERS (one row per order, filled or not) with its own causal exit path; `mbook` is a multi-day cash-account book (T+1 settled cash, no leverage, resting orders reserve cash)."""
import os, sys, json, numpy as np, pandas as pd, numba as nb
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import lib, intra as I, swing as W
WK = f'{lib.ROOT}/work/slf_'; OUT = os.path.dirname(HERE) + '/results/scalp/swing_leaders_and_free.csv'; YRS = range(2015, 2021); MS = 378   # MS = last minute bar an end-of-day signal may use (15:48 bar, complete at 15:49)
FEAT = ['op', 'c', 'hi', 'lo', 'vwap', 'vol', 'c30', 'c60', 'v5', 'c29', 'above', 'maxdd', 'pfill', 'mlow', 'v30', 'nb']

@nb.njit(parallel=True, cache=True)
def clean(X, lim=.20):
    """Causal bad-print rule: a bar whose high/low is >20% away from the previous good close is ignored; if the next bar is within 20% of the ignored bar's close the new level is accepted from that next bar on."""
    n = X.shape[0]; k = np.zeros(n, np.int64)
    for r in nb.prange(n):
        ref = np.nan; pend = np.nan
        for m in range(390):
            c = X[r, m, 3]
            if np.isnan(c): continue
            if not np.isnan(ref) and (X[r, m, 1] > ref * (1 + lim) or X[r, m, 2] < ref * (1 - lim)):
                if not np.isnan(pend) and abs(c / pend - 1) <= lim: ref = c; pend = np.nan
                else: pend = c; X[r, m, :] = np.nan; k[r] += 1
            else: ref = c; pend = np.nan
    return k
@nb.njit(parallel=True, cache=True)
def feats(X, MS):
    n = X.shape[0]; F = np.full((n, 16), np.nan, np.float32)
    for r in nb.prange(n):
        op = c = c29 = c30 = c60 = np.nan; hi = -1e9; lo = 1e9; pv = v = v5 = v30 = 0.; ab = 0; cnt = 0; mdd = 0.; ml = -1; k = 0
        for m in range(MS + 1):
            if not np.isnan(X[r, m, 3]):
                if np.isnan(op): op = X[r, m, 0]
                c = X[r, m, 3]; w = X[r, m, 4]; pv += w * (X[r, m, 1] + X[r, m, 2] + c) / 3; v += w; k += 1; hi = max(hi, X[r, m, 1])
                if X[r, m, 2] < lo: lo = X[r, m, 2]; ml = m
                mdd = min(mdd, X[r, m, 2] / hi - 1)
                if m < 5: v5 += w
                if m < 30: v30 += w
            if m == 29: c29 = c
            if m == MS - 30: c30 = c
            if m == MS - 60: c60 = c
            if m >= 30 and v > 0: cnt += 1; ab += c > pv / v
        if v <= 0: continue
        q = np.nan
        for m in range(MS + 2, 390):
            if not np.isnan(X[r, m, 0]): q = X[r, m, 0]; break
        F[r, :] = np.array([op, c, hi, lo, pv / v, v, c30, c60, v5, c29, ab / max(cnt, 1), mdd, q, ml, v30, k])
    return F
def cube(y, D):
    Y = I.year(y, D); X = Y.X[:].copy(); Y.masked = clean(X); Y.X = X; return Y
def panel(D):
    """end-of-day intraday features as [day, stock] matrices in RAW price units of the day (known at 15:49, NOT lagged)"""
    P = f'{WK}feat.npz'
    if not os.path.exists(P):
        Z = {k: np.full(D['c'].shape, np.nan, 'float32') for k in FEAT}; nm = {}
        for y in YRS:
            Y = cube(y, D); F = feats(Y.X, MS); ok = (Y.t > 0) & (Y.j >= 0); nm[y] = (int(Y.masked.sum()), int((Y.masked > 0).sum()), len(F))
            for i, k in enumerate(FEAT): Z[k][Y.t[ok], Y.j[ok]] = F[ok, i]
            del Y
        print('masked bars, rows with a masked bar, rows', nm); np.savez(P, **Z)
    Z = np.load(P); return {k: Z[k].astype('float64') for k in FEAT}

# ---------- order book ----------
@nb.njit(cache=True)
def _mb(C, adv, t0, t1, q0, tin, min_, j, pin, wt, ci, w1, t1o, p1, c1, t2o, m2o, p2, c2, reuse, cap, part, cash0, zero, rid, capx):
    T = C.shape[0]; n = len(tin); eq = np.full(T, np.nan); ex = np.zeros(T); dep = np.zeros(T); take = np.zeros(n); cash = cash0; eqp = cash0; op = np.full(400, -1); sh = np.zeros(400); lp = np.zeros(400); left = np.zeros(400); i = q0
    for t in range(t0, t1):
        settled = cash; new = 0.; cnt = 0; sold = np.zeros(400, np.bool_)
        while i < n and tin[i] < t: i += 1
        while i < n and tin[i] == t:
            if cap > 0 and cnt >= cap: i += 1; continue
            if reuse:                                              # sensitivity only: money from sales earlier the same day funds a later buy
                for k in range(400):
                    if op[k] >= 0 and t2o[op[k]] == t and tin[op[k]] < t and m2o[op[k]] < min_[i] and not sold[k]:
                        g = sh[k] * left[k] * p2[op[k]] * (1 - (0. if zero else c2[op[k]])); settled += g; new -= g; sold[k] = True
            dup = False
            for k in range(400):
                if op[k] >= 0 and j[op[k]] == j[i] and not (t2o[op[k]] == t and m2o[op[k]] < min_[i]): dup = True; break
            if dup: i += 1; continue
            c = 0. if zero else ci[i]; want = wt[i] * eqp; tg = min(want, settled / (1 + c), part * adv[t - 1, j[i]])
            if capx[rid[i]] < 9:                                   # per-rule exposure limit (stacks)
                hv = 0.
                for k in range(400):
                    if op[k] >= 0 and rid[op[k]] == rid[i]: hv += sh[k] * left[k] * lp[k]
                tg = min(tg, capx[rid[i]] * eqp - hv)
            if tg < .25 * want: i += 1; continue
            cnt += 1
            if np.isnan(pin[i]): settled -= tg * (1 + c); new += tg * (1 + c); i += 1; continue        # unfilled resting order: the cash is blocked for the day and comes back
            for k in range(400):
                if op[k] < 0: break
            op[k] = i; sh[k] = tg / pin[i]; lp[k] = pin[i]; left[k] = 1.; settled -= tg * (1 + c); take[i] = tg / eqp; dep[t] += tg / eqp; sold[k] = False; i += 1
        v = 0.
        for k in range(400):
            a = op[k]
            if a < 0: continue
            if w1[a] > 0 and t1o[a] == t: new += sh[k] * w1[a] * p1[a] * (1 - (0. if zero else c1[a])); left[k] = 1 - w1[a]
            if t2o[a] == t: new += sh[k] * left[k] * p2[a] * (1 - (0. if zero else c2[a])); op[k] = -1; continue
            if not np.isnan(C[t, j[a]]): lp[k] = C[t, j[a]]
            v += sh[k] * left[k] * lp[k]
        cash = settled + new; eqp = cash + v; eq[t] = eqp; ex[t] = v / eqp
    return eq, ex, dep, take
def mbook(D, Q, cap=0, reuse=False, part=.01, start='2015-01-02', end='2020-12-31', capx=(10.,)):
    """Q columns: t_in, m_in, score, j, p_in (adjusted, nan = unfilled), wt, c_in, w1,t1,p1,c1 (partial leg), t2,m2,p2,c2 (final leg)"""
    Q = Q.sort_values(['t_in', 'm_in', 'score'], ascending=[True, True, False], kind='mergesort').reset_index(drop=True); d = D['dates']; t0 = d.searchsorted(pd.Timestamp(start)); t1 = d.searchsorted(pd.Timestamp(end), side='right'); f = lambda k, a='float64': Q[k].values.astype(a); res = []
    for zero in (False, True): res.append(_mb(D['c'], D['adv'], t0, t1, 0, f('t_in', 'int64'), f('m_in', 'int64'), f('j', 'int64'), f('p_in'), f('wt'), f('c_in'), f('w1'), f('t1', 'int64'), f('p1'), f('c1'), f('t2', 'int64'), f('m2', 'int64'), f('p2'), f('c2'), reuse, cap, part, 5e4, zero, f('rid', 'int64') if 'rid' in Q else np.zeros(len(Q), 'int64'), np.array(capx, float)))
    eq, ex, dep, take = res[0]; r = pd.Series(eq[t0:t1], d[t0:t1]); r = r / r.shift().fillna(5e4) - 1; rg = pd.Series(res[1][0][t0:t1], d[t0:t1]); rg = rg / rg.shift().fillna(5e4) - 1; G = Q[take > 0].copy(); G['size'] = take[take > 0]
    e1 = G.w1.values; G['gross'] = (e1 * np.nan_to_num(G.p1.values) + (1 - e1) * G.p2.values) / G.p_in.values - 1; G['net'] = (e1 * np.nan_to_num(G.p1.values) * (1 - np.nan_to_num(G.c1.values)) + (1 - e1) * G.p2.values * (1 - G.c2.values)) / (G.p_in.values * (1 + G.c_in.values)) - 1; G['in'] = d[G.t_in.values.astype(int)]; G['ticker'] = D['meta'].ticker.values[G.j.values.astype(int)]
    return dict(r=r, rg=rg, G=G, s=stat(r, rg, G, ex[t0:t1], dep[t0:t1]))
def stat(r, rg, G, ex, dep):
    n = len(r); g = np.log1p(r).mean(); e = (1 + r).cumprod(); x = G.gross.values; m = x.mean() if len(x) else np.nan; cl = pd.Series(x - m).groupby(G.t_in.values).sum() if len(x) else pd.Series([0.]); se = np.sqrt((cl ** 2).sum()) / max(len(x), 1)
    o = dict(day_net=100 * np.expm1(g), day_gross=100 * np.expm1(np.log1p(rg).mean()), CAGR=100 * np.expm1(252 * g), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, trades=len(G), per_day=len(G) / n, win=100 * (G.net > 0).mean() if len(G) else np.nan, gross_bp=1e4 * m, net_bp=1e4 * G.net.mean() if len(G) else np.nan, t_stat=m / se if se > 0 else np.nan, breakeven_bp_side=1e4 * m / 2, deployment=max(ex.mean(), dep.mean()), bought_per_day=dep.mean(), hold=(G.t2 - G.t_in).mean() if len(G) else np.nan)
    o.update({f'y{y}': 100 * np.expm1(np.log1p(q).sum()) for y, q in r.groupby(r.index.year)}); return o
def robust(r, D):
    """extra checks on a daily return series: without Feb-Apr 2020, without the 5 best days"""
    k = (r.index >= '2020-02-01') & (r.index <= '2020-04-30'); g = lambda q: 100 * np.expm1(np.log1p(q).mean()); return dict(ex_feb_apr=g(r[~k]), ex_top5=g(r.drop(r.nlargest(5).index)), ex_2020=g(r[r.index.year < 2020]))
_LOG = []; _COL = None      # _COL = list -> log() only collects the order builders (used by the stacks), nothing is run
def log(D, id, params, mk, levels=('base', 'opt', 'base_x2'), mode='cash', quiet=False, K=5, **kw):
    """mk(level) -> orders DataFrame (costs included). One csv row per cost level."""
    if _COL is not None: _COL.append(lambda b: mk(b, 5e4 / K)); return
    out = {}
    for lv in levels:
        b = 'opt' if lv == 'opt' else 'base'; Q = mk(b, 5e4 / K)
        if lv == 'base_x2': Q = Q.assign(c_in=Q.c_in * 2, c1=Q.c1 * 2, c2=Q.c2 * 2)
        B = mbook(D, Q, **kw); s = dict(id=id, params=params, mode=mode, level=lv, **B['s']); s.update(robust(B['r'], D)); _LOG.append(s); out[lv] = B
    if not quiet: s, p = out['base']['s'], out['opt']['s']; print(f"{id:20s} {params:62s} base {s['day_net']:+.4f} opt {p['day_net']:+.4f} gross {s['day_gross']:+.4f} | n {s['trades']:5d} win {s['win']:.0f} gbp {s['gross_bp']:6.1f} nbp {s['net_bp']:6.1f} t {s['t_stat']:4.1f} dep {s['deployment']:.2f} hold {s['hold']:.1f} DD {s['DD']:.0f} | " + ' '.join(f"{s[f'y{y}']:.0f}" for y in YRS), flush=True)
    flush(True); return out
def flush(quiet=False):
    if not _LOG: return
    n = pd.DataFrame(_LOG).round(5)
    if os.path.exists(OUT): o = pd.read_csv(OUT); key = ['id', 'params', 'mode', 'level']; n = pd.concat([o, n]).drop_duplicates(key, keep='last')
    n['gap_to_0.30'] = (n.day_net - .30).round(5); n['gap_to_0.16'] = (n.day_net - .16).round(5); n.to_csv(OUT, index=False); _LOG.clear(); quiet or print('cells logged', len(n[['id', 'params', 'mode']].drop_duplicates()), 'rows', len(n))

# ---------- costs ----------
def sc(D, t, j, px_adj, m, order, level, notional):
    """per-side cost for a fill on day t (previous-day adv/mc), minute m. order 'open' = daily open auction/first print as in swing.py"""
    t, j = np.asarray(t, int), np.asarray(j, int); q = np.maximum(t - 1, 0); T = len(D['dates']); t = np.minimum(t, T - 1); f = np.nan_to_num(D['raw_c'][q, j] / D['c'][q, j], nan=1.); raw = np.maximum(np.asarray(px_adj, float) * f, .5); a, c = D['adv'][q, j], np.nan_to_num(D['mc'][q, j]); k = I.side_cost(raw, a, c, np.asarray(m, float), order=order, level=level, notional=notional)
    if order == 'open' and level == 'base': k = np.maximum(k, np.where((c >= 10e9) & (a >= 100e6), 5e-4, 10e-4) + I.commission(raw, notional, level))
    return np.nan_to_num(k, nan=.003)

# ---------- daily continuation of a position ----------
@nb.njit(cache=True)
def _carry(O, H, L, C, pn, last, hc, xs, t, j, pin, stop, trail, atr, hold, tgt, tgtw, exit_close, be):
    """position held from day t's close. Exits from day t+1 on. returns t1,p1 (partial leg), t2,p2,kind2: 0 open, 1 stop, 2 target limit, 3 close, 8 end of data, 9 delisted. Stop before target in one bar.
    xs[t,j]=True: sell at the next open. hold = sessions held after the entry day (sell at that day's close if exit_close else at its open). trail (in ATR at entry) below the highest close. tgt = limit price for fraction tgtw; after a partial fill the stop goes to entry if be."""
    n = len(t); T = O.shape[0]; R = np.zeros((n, 5)); R[:, 0] = -1; R[:, 1] = np.nan
    for i in range(n):
        a, k = t[i], j[i]; s = stop[i]; hi = max(pin[i], C[a, k]) if not np.isnan(C[a, k]) else pin[i]; lp = C[a, k] if not np.isnan(C[a, k]) else pin[i]; pend = bool(xs[a, k]); part = False; R[i, 2] = T - 1; R[i, 3] = lp; R[i, 4] = 8; tg = tgt[i]
        for u in range(a + 1, T):
            if u > last[k]: R[i, 2] = u; R[i, 3] = lp * (1 - hc[k]); R[i, 4] = 9; break
            o = O[u, k]
            if np.isnan(o) or np.isnan(C[u, k]): R[i, 2] = min(u, T - 1); R[i, 3] = lp; continue
            if pend or (hold >= 0 and u - a >= hold and not exit_close): R[i, 2] = u; R[i, 3] = o; R[i, 4] = 0; break
            q = s
            if trail > 0: q = hi - trail * atr[i] if np.isnan(s) else max(s, hi - trail * atr[i])
            if not np.isnan(q) and L[u, k] <= q: R[i, 2] = u; R[i, 3] = min(o, q); R[i, 4] = 1; break
            if not np.isnan(tg) and not part and H[u, k] >= tg + pn[u, k]:
                if tgtw >= 1: R[i, 2] = u; R[i, 3] = max(o, tg); R[i, 4] = 2; break
                R[i, 0] = u; R[i, 1] = max(o, tg); part = True
                if be: s = pin[i] if np.isnan(s) else max(s, pin[i])
            lp = C[u, k]; hi = max(hi, lp)
            if hold >= 0 and u - a >= hold: R[i, 2] = u; R[i, 3] = lp; R[i, 4] = 3; break
            if xs[u, k]: pend = True
            R[i, 2] = u; R[i, 3] = lp
    return R
def carry(D, t, j, pin, stop=None, trail=0., hold=-1, tgt=None, tgtw=1., xs=None, exit_close=False, be=True):
    t, j = np.asarray(t, 'int64'), np.asarray(j, 'int64'); n = len(t); nn = np.full(n, np.nan); f = D['c'] / D['raw_c']
    if '_pn' not in D: D['_pn'] = np.nan_to_num(I.pen(D['raw_c'], D['adv'], D['mc'], 'base') * f, nan=.01)
    return _carry(D['o'], D['h'], D['l'], D['c'], D['_pn'], D['lastidx'], D['haircut'], np.zeros(D['c'].shape, bool) if xs is None else xs, t, j, np.asarray(pin, float), nn if stop is None else np.asarray(stop, float), float(trail), D['atr'][np.maximum(t - 1, 0), j], hold, nn if tgt is None else np.asarray(tgt, float), float(tgtw), exit_close, be)
KIND = {0: ('open', 0), 1: ('stop', 120), 2: ('limit', 120), 3: ('close', 389), 8: ('close', 389), 9: ('open', 0)}
def orders(D, t, j, pin, m_in, score, wt, R, level, notional, order_in='market', p1order='limit'):
    """assemble an orders table with costs from entry info and a carry() result (rows whose position ended on the entry day must be patched before)"""
    t, j = np.asarray(t, 'int64'), np.asarray(j, 'int64'); n = len(t); kd = R[:, 4].astype(int); c2 = np.zeros(n); m2 = np.zeros(n); t2 = R[:, 2].astype(int); mm = np.broadcast_to(m_in, n).astype(float); nt = np.broadcast_to(notional, n)
    for k, (od, mo) in KIND.items():
        q = kd == k
        if q.any(): c2[q] = sc(D, t2[q], j[q], R[q, 3], mo, od, level, nt[q]); m2[q] = mo
    h1 = R[:, 0] >= 0; c1 = np.where(h1, sc(D, np.where(h1, R[:, 0], 1), j, np.where(h1, R[:, 1], 10.), 120, 'limit', level, notional), 0.)
    return pd.DataFrame(dict(t_in=t, m_in=mm, score=np.broadcast_to(score, n).astype(float), j=j, p_in=pin, wt=np.broadcast_to(wt, n).astype(float), c_in=sc(D, t, j, np.where(np.isfinite(pin), pin, 10.), mm, order_in, level, notional), w1=0., t1=R[:, 0].astype(int), p1=R[:, 1], c1=c1, t2=t2, m2=m2, p2=R[:, 3], c2=c2, kind=kd))

# ================= W6_LEADER_PULLBACK_RECLAIM (16 cells) =================
def ema(x, n): return pd.DataFrame(x).ffill(limit=5).ewm(span=n, min_periods=n, adjust=False).mean().values
@nb.njit(parallel=True, cache=True)
def _w6(X, r, e3, adr, part):
    """r rows; e3[i,3] raw EMA levels. returns m_in, p_in, stop0, m_out(-1 = still open at the close), p_out, m_part, p_part"""
    n = len(r); A = np.full((n, 7), np.nan); A[:, 0] = -1; A[:, 3] = -1; A[:, 5] = -1
    for i in nb.prange(n):
        x = X[r[i]]; op = np.nan
        for m in range(390):
            if not np.isnan(x[m, 0]): op = x[m, 0]; break
        S = -1.
        for k in range(3):
            if e3[i, k] < op and e3[i, k] > S: S = e3[i, k]
        if S <= 0: continue
        dl = 1e9; pv = v = 0.; c = np.nan; mi = -1
        for m in range(0, 240):
            if not np.isnan(x[m, 3]): c = x[m, 3]; dl = min(dl, x[m, 2]); pv += x[m, 4] * (x[m, 1] + x[m, 2] + c) / 3; v += x[m, 4]
            if m % 5 == 4 and m >= 9 and dl < S and v > 0 and c > S and c > pv / v:
                for u in range(m + 1, 390):
                    if not np.isnan(x[u, 0]): mi = u; break
                break
        if mi < 0: continue
        p = x[mi, 0]; st = dl - .01; ds = (p - st) / p
        if ds <= 0 or ds > min(.03, adr[i] / 2): continue
        A[i, 0] = mi; A[i, 1] = p; A[i, 2] = st; tg = p + 4 * (p - st); s = st; pt = False
        for m in range(mi, 390):
            o = x[m, 0]
            if np.isnan(o): continue
            if x[m, 2] <= s: A[i, 3] = m; A[i, 4] = min(o, s) if m > mi else min(p, s); break
            if part and not pt and m > mi and x[m, 1] >= tg + max(.01, .0005 * p): pt = True; A[i, 5] = m; A[i, 6] = max(o, tg); s = p
    return A
def w6_trig(D):
    c, h, l, atr = D['c'], D['h'], D['l'], D['atr']; e9, e21, e50 = ema(c, 9), ema(c, 21), ema(c, 50); adr = pd.DataFrame(h / l - 1).rolling(20, min_periods=15).mean().values; hh = pd.DataFrame(h).rolling(10, min_periods=8).max().values
    if '_mom6' not in D: I.year(2015, D)
    H10 = np.stack([lib.lag(h, k) if k else h for k in range(10)]); since = np.argmax(np.where(np.isfinite(H10), H10, -1), axis=0); near = np.min([np.abs(l - e) for e in (e9, e21, e50)], axis=0) <= .5 * atr
    setup = D['elig'] & (adr >= .04) & (D['_mom6'] >= .8) & (e9 > e21) & (e21 > e50) & (c <= .97 * hh) & (since >= 3) & (since <= 7) & near; el = D['elig']; brd = pd.DataFrame(np.where(el, c > lib.sma(c, 50), np.nan)).mean(axis=1).values; ff = D['raw_c'] / c; Z = {0: [], 1: []}; print('setups', setup[lib.pd.DatetimeIndex(D['dates']).year >= 2015].sum())
    if not os.path.exists(f'{WK}w6_1.parquet'):
        for y in YRS:
            Y = cube(y, D); q = np.where((Y.t > 0) & (Y.j >= 0))[0]; q = q[setup[Y.t[q] - 1, Y.j[q]]]; t, j = Y.t[q], Y.j[q]; f = ff[t, j]; e3 = np.stack([e[t - 1, j] * f for e in (e9, e21, e50)], 1)
            for p in (0, 1): A = _w6(Y.X, q, e3, adr[t - 1, j], bool(p)); k = A[:, 0] >= 0; Z[p].append(pd.DataFrame(np.c_[t, j, f, adr[t - 1, j], brd[t - 1], D['_mom6'][t - 1, j], A][k], columns=['t', 'j', 'f', 'adr', 'brd', 'mom', 'm', 'p', 'st', 'mo', 'po', 'mp', 'pp']))
            del Y
        for p in (0, 1): pd.concat(Z[p]).reset_index(drop=True).to_parquet(f'{WK}w6_{p}.parquet')
    Z = {p: pd.read_parquet(f'{WK}w6_{p}.parquet') for p in (0, 1)}; print('triggers', len(Z[0]), 'per day', len(Z[0]) / 1511); return Z, dict(EMA9=c < e9, EMA21=c < e21)
def w6_cell(D, ZX, xn, reg, fl, p, risk=.005, wmax=.25, hold=-1, id='W6_LEADER_PULLBACK_RECLAIM', extra=''):
    Z, X = ZX; z = Z[p]; z = z[(z.adr >= fl) & ((z.brd > .5) if reg != 'none' else True)].reset_index(drop=True); t, j = z.t.values.astype(int), z.j.values.astype(int); pin, st = z.p.values / z.f.values, z.st.values / z.f.values; same = z.mo.values >= 0; pt = z.mp.values >= 0
    R = carry(D, t, j, pin, stop=np.where(pt, pin, st), tgt=np.where(pt | (p == 0), np.nan, pin + 4 * (pin - st)), tgtw=.15, xs=X.get(xn), hold=hold, exit_close=hold > 0); R[pt, 0] = t[pt]; R[pt, 1] = (z.pp.values / z.f.values)[pt]; R[same, 2] = t[same]; R[same, 3] = (z.po.values / z.f.values)[same]; R[same, 4] = 1; wt = np.minimum(risk / (1 - st / pin), wmax)
    def mk(lv, nt):
        Q = orders(D, t, j, pin, z.m.values, z.mom.values, wt, R, lv, 5e4 * wt); Q.loc[same, 'm2'] = z.mo.values[same]; Q.loc[same, 'c2'] = sc(D, t[same], j[same], R[same, 3], z.mo.values[same], 'stop', lv, 5e4 * wt[same]); Q['w1'] = np.where(R[:, 0] >= 0, .15, 0.); return Q
    return log(D, id, f'exit={xn};regime={reg};range_floor={fl:.0%};partial={"15%@4R" if p else "none"}{extra}', mk)
def run_w6(D):
    ZX = w6_trig(D)
    for xn in ('EMA9', 'EMA21'):
        for reg in ('none', 'breadth>50%'):
            for fl in (.05, .04):
                for p in (1, 0):
                    B = w6_cell(D, ZX, xn, reg, fl, p)
                    if (xn, fl, p) == ('EMA21', .05, 0): top(B); conc(B)
    flush()
def conc(B):
    """concentration by stock and year, median trade, stocks removed one by one"""
    G = B['base']['G']; w = G['size'] * G.net; y = pd.DatetimeIndex(G['in']).year; print('per year n / mean net bp / median net bp', {int(k): (len(v), round(1e4 * v.mean()), round(1e4 * v.median())) for k, v in G.net.groupby(y)}); c = w.groupby(G.ticker).sum().sort_values(ascending=False); print('sum of size*net %.2f, top5 stocks %.2f' % (w.sum(), c.head(5).sum()), c.head(5).round(3).to_dict())
# ================= FREE HUNT (<= 80 cells). Every cell run is in the csv. =================
def top(B, n=20): B = B.get('base', B); G = B['G'].sort_values('gross', ascending=False); print(G[['in', 'ticker', 'p_in', 'p2', 'gross', 'net', 't_in', 't2', 'size']].head(n).to_string()); s = G.gross.sum(); print('share of total gross: top5 trades %.0f%% top20 %.0f%% | top5 stocks %.0f%%' % (100 * G.gross.head(5).sum() / s, 100 * G.gross.head(20).sum() / s, 100 * G.groupby('ticker').gross.sum().nlargest(5).sum() / s), G.groupby('ticker').gross.sum().nlargest(5).round(2).to_dict())
def prep(D):
    """day-t features usable at 15:49 of day t (adjusted units); e = eligible at the close of t-1"""
    P = panel(D); f = D['raw_c'] / D['c']; L1 = lib.lag; c = D['c']; Z = {k: P[k] / f for k in ('op', 'c', 'hi', 'lo', 'vwap', 'c30', 'c60', 'c29', 'pfill')}; Z['e'] = np.vstack([np.zeros((1, c.shape[1]), bool), D['elig'][:-1]]) & np.isfinite(Z['pfill']) & np.isfinite(Z['c']); pc = D['pc']; x = Z['c']
    Z.update(pc=pc, dret=x / pc - 1, gap=Z['op'] / pc - 1, dopen=x / Z['op'] - 1, loc=(x - Z['lo']) / np.maximum(Z['hi'] - Z['lo'], 1e-9), rv=P['vol'] * f / L1(lib.sma(D['v'], 50)), above=P['above'], atr=L1(D['atr']), vw=x / Z['vwap'] - 1, late=x / Z['c30'] - 1)
    Z['atrp'] = Z['atr'] / pc; h50 = L1(lib.rmax(D['h'], 50)); Z['h50'] = x / np.fmax(h50, Z['hi']) - 1; cl = pd.DataFrame(c).ffill(limit=5).values
    for n in (5, 21, 63, 126): q = np.full(c.shape, np.nan); q[n:] = x[n:] / cl[:-n] - 1; Z[f'm{n}'] = q
    Z['s20'], Z['s50'] = L1(lib.sma(c, 20)), L1(lib.sma(c, 50)); return Z
def rk(x, e): return lib.rank(x, e)
def eod(D, Z, mask, score, K, wt=None, topn=None, cap=0, id='', params='', stop=None, **ex):
    """orders filled at the first print from 15:50 on day t, ranked by score known at 15:49"""
    s = np.where(mask & Z['e'], score, np.nan); s[:D['dates'].searchsorted(pd.Timestamp('2015-01-02'))] = np.nan; r = pd.DataFrame(-s).rank(axis=1, method='first').values; t, j = np.where(r <= (topn or 3 * K)); pin = Z['pfill'][t, j]; w = 1 / K if wt is None else np.minimum(wt[t, j], 1.); xs = ex.pop('xs', None); R = carry(D, t, j, pin, stop=None if stop is None else stop[t, j], xs=xs, **ex)
    return log(D, id, params, lambda lv, nt: orders(D, t, j, pin, 380, s[t, j], w, R, lv, nt), K=K, cap=cap)
def run_a(D):
    """batch A: end-of-day strength (8), leader holds (8)"""
    Z = prep(D); trend = (Z['dret'] >= .03) & (Z['rv'] >= 1.5) & (Z['above'] >= .9) & (Z['loc'] >= .9); quiet = (Z['h50'] >= -.02) & (Z['loc'] >= .9) & (Z['dret'] > 0) & (Z['dret'] < .03) & (rk(Z['m126'], Z['e']) >= .8)
    for nm, m, sc_ in (('trend_day', trend, Z['dret'] / Z['atrp']), ('quiet_near_high', quiet, Z['m126'])):
        for xn, ex in (('next_open', dict(hold=1)), ('next_close', dict(hold=1, exit_close=True)), ('close+3', dict(hold=3, exit_close=True)), ('close+5', dict(hold=5, exit_close=True))): B = eod(D, Z, m, sc_, 5, id='F1_EOD_STRENGTH', params=f'{nm};exit={xn};K=5', **ex)
    up = (Z['c'] > Z['s50']) & (rk(Z['atrp'], Z['e']) >= .5)
    for nm, sc_ in (('m126', Z['m126']), ('m63', Z['m63'])):
        for K, H in ((3, 10), (5, 5), (5, 10), (5, 20)): B = eod(D, Z, up, sc_, K, id='F2_LEADER_HOLD', params=f'rank={nm};above_sma50;vol_top_half;K={K};hold={H}', hold=H, exit_close=True)
    top(B); flush()
def run_b(D):
    """batch B: leaders that fell today, bought at 15:50 (8)"""
    Z = prep(D); led = (rk(Z['m126'], Z['e']) >= .7) & (Z['c'] > Z['s50']) & (rk(Z['atrp'], Z['e']) >= .3); dn = -Z['dret'] / Z['atrp']
    for x in (.75, 1.25):
        for xn, ex in (('next_open', dict(hold=1)), ('close+1', dict(hold=1, exit_close=True)), ('close+3', dict(hold=3, exit_close=True)), ('close+5', dict(hold=5, exit_close=True))): B = eod(D, Z, led & (dn >= x), dn, 5, id='F3_EOD_LEADER_DIP', params=f'down>={x}ATR;mom126_top30%;above_sma50;exit={xn};K=5', **ex)
    top(B); flush()
@nb.njit(parallel=True, cache=True)
def _brk(X, r, lev, orn, atr, v50, m0, m1, rvmin):
    """first bar m in [m0,m1] closing above the trigger level (lev, or the high of the first orn bars when lev is nan) and above session VWAP, with volume so far >= rvmin * v50; buy the open of the next bar that exists. Stops tested the same day: 0 day low so far - .01, 1 entry - .5 ATR, 2 entry - 1 ATR.
    returns m_in, p_in, day low, rv, then (exit bar or -1, exit price) x 3"""
    n = len(r); A = np.full((n, 10), np.nan); A[:, 0] = -1
    for i in nb.prange(n):
        x = X[r[i]]; pv = v = 0.; dl = 1e9; hh = -1.; mi = -1
        for m in range(0, m1 + 1):
            c = x[m, 3]
            if not np.isnan(c):
                pv += x[m, 4] * (x[m, 1] + x[m, 2] + c) / 3; v += x[m, 4]; dl = min(dl, x[m, 2])
                if m < orn[i]: hh = max(hh, x[m, 1])
                L_ = lev[i] if not np.isnan(lev[i]) else hh
                if m >= m0[i] and L_ > 0 and v > 0 and c > L_ and c > pv / v and v >= rvmin[i] * v50[i]:
                    for u in range(m + 1, 390):
                        if not np.isnan(x[u, 0]): mi = u; break
                    break
        if mi < 0: continue
        p = x[mi, 0]; A[i, 0] = mi; A[i, 1] = p; A[i, 2] = dl - .01; A[i, 3] = v / v50[i]
        for k in range(3):
            st = dl - .01 if k == 0 else p - (.5 if k == 1 else 1.) * atr[i]; A[i, 4 + 2 * k] = -1
            for m in range(mi, 390):
                o = x[m, 0]
                if np.isnan(o): continue
                if x[m, 2] <= st: A[i, 4 + 2 * k] = m; A[i, 5 + 2 * k] = min(o, st) if m > mi else min(p, st); break
    return A
def scan(D, name, setups):
    """setups: name -> fn(D, Y, t, j, f) giving (mask, lev, orn, m0, rvmin) per stock-day. One pass over the cubes; result cached on disk."""
    out = {}; todo = {k: v for k, v in setups.items() if not os.path.exists(f'{WK}{name}_{k}.parquet')}
    if todo:
        acc = {k: [] for k in todo}
        for y in YRS:
            Y = cube(y, D); q = np.where(Y.el & (Y.t > 0) & (Y.j >= 0))[0]; t, j = Y.t[q], Y.j[q]; f = D['raw_c'][t, j] / D['c'][t, j]
            for k, fn in todo.items():
                m, lev, orn, m0, rv = fn(D, Y, q, t, j, f); z = np.where(m)[0]; g = lambda a: np.broadcast_to(a, len(q))[z].copy(); A = _brk(Y.X, q[z], g(lev).astype(float), g(orn).astype('int64'), Y.atr[q[z]], Y.v50[q[z]], g(m0).astype('int64'), 330, g(rv).astype(float)); h = A[:, 0] >= 0
                acc[k].append(pd.DataFrame(np.c_[t[z], j[z], f[z], A][h], columns=['t', 'j', 'f', 'm', 'p', 'dl', 'rv', 'm0', 'p0', 'm1', 'p1', 'm2', 'p2']))
            del Y
        for k in todo: pd.concat(acc[k]).reset_index(drop=True).to_parquet(f'{WK}{name}_{k}.parquet')
    for k in setups: out[k] = pd.read_parquet(f'{WK}{name}_{k}.parquet'); print(k, 'triggers', len(out[k]), 'per day', round(len(out[k]) / 1511, 2))
    return out
def ride(D, z, score, stopk, xs, id, params, risk=.01, wmax=.25, maxstop=None, hold=-1, trail=0., K=4, m_in=None, **kw):
    """turn triggers into orders: stop kind 0 day low, 1 .5ATR, 2 1ATR; size = risk/stop distance capped at wmax; ride until xs (close below average, sold next open), stop, or hold"""
    z = z.reset_index(drop=True); t, j = z.t.values.astype(int), z.j.values.astype(int); f = z.f.values; pin = z.p.values / f; at = D['atr'][t - 1, j]; st = z.dl.values / f if stopk == 0 else pin - (.5 if stopk == 1 else 1.) * at; mo, po = z[f'm{stopk}'].values, z[f'p{stopk}'].values / f; same = mo >= 0; ds = 1 - st / pin; ok = (ds > 0) & ((ds <= maxstop) if maxstop else True)
    R = carry(D, t, j, pin, stop=st, xs=xs, hold=hold, trail=trail, exit_close=hold > 0); R[same, 2] = t[same]; R[same, 3] = po[same]; R[same, 4] = 1; wt = np.minimum(risk / np.maximum(ds, 1e-6), wmax)
    def mk(lv, nt): Q = orders(D, t, j, pin, z.m.values, np.asarray(score, float), wt, R, lv, 5e4 * wt); Q.loc[same, 'm2'] = mo[same]; Q.loc[same, 'c2'] = sc(D, t[same], j[same], R[same, 3], mo[same], 'stop', lv, 5e4 * wt[same]); return Q[ok]
    return log(D, id, params, mk, **kw)
def daily(D):
    c, h, l, atr = D['c'], D['h'], D['l'], D['atr']; I_ = {}
    if '_mom6' not in D: I.year(2015, D)
    I_['e9'], I_['e21'] = ema(c, 9), ema(c, 21); I_['h50'] = lib.rmax(h, 50); I_['s50'] = lib.sma(c, 50); I_['rng3'] = (lib.rmax(h, 3) - lib.rmin(l, 3)) / atr; I_['adr'] = pd.DataFrame(h / l - 1).rolling(20, min_periods=15).mean().values; I_['brd'] = pd.DataFrame(np.where(D['elig'], c > I_['s50'], np.nan)).mean(axis=1).values; return I_
def run_c(D):
    """batch C: breakouts from bases near highs (8) and gap continuation (8), tight stops, multi-day ride"""
    J = daily(D); base = (D['_mom6'] >= .8) & (D['c'] > J['s50']) & (D['c'] >= .95 * J['h50']) & (J['adr'] >= .03); tight = base & (J['rng3'] <= 1.75)
    S = dict(near=lambda D, Y, q, t, j, f: (base[t - 1, j], D['h'][t - 1, j] * f, 0, 5, 0.), gap4=lambda D, Y, q, t, j, f: (D['o'][t, j] / D['pc'][t, j] >= 1.04, np.nan, 5, 5, .1)); Z = scan(D, 'brk', S)
    for tg in (0, 1):
        z = Z['near']; z = z[tight[z.t.astype(int) - 1, z.j.astype(int)]] if tg else z
        for sk in (0, 2):
            for xn in ('e9', 'e21'): B = ride(D, z, D['_mom6'][z.t.astype(int) - 1, z.j.astype(int)], sk, D['c'] < J[xn], 'F4_BASE_BREAKOUT', f'{"tight3d;" if tg else ""}break_prior_high;stop={["daylow", "", "1ATR"][sk]};exit=close<{xn};risk1%;max25%')
    top(B)
    for g in (.04, .08):
        z = Z['gap4']; gp = D['o'][z.t.astype(int), z.j.astype(int)] / D['pc'][z.t.astype(int), z.j.astype(int)] - 1; z, gp = z[gp >= g], gp[gp >= g]
        for sk in (0, 1):
            for xn in ('e9', 'e21'): B = ride(D, z, z.rv.values, sk, D['c'] < J[xn], 'F5_GAP_GO', f'gap>={g:.0%};break_5min_high;rv5>=10%adv;stop={["daylow", ".5ATR"][sk]};exit=close<{xn};risk1%;max25%')
    top(B); flush()
def run_d(D):
    """batch D: leaders after a 5-day pause (4), gap drift and first pullback after a held gap (4), broad-market drop (4), sector surge (4)"""
    Z = prep(D); e = Z['e']; brd = lib.lag(daily(D)['brd'][:, None], 1)[:, 0]; T, N = e.shape; lead = (rk(Z['m126'], e) >= .8) & (Z['c'] > Z['s50']); m5 = -Z['m5'] / Z['atrp']
    for reg in ('none', 'breadth>50%'):
        for H in (10, 20): B = eod(D, Z, lead & ((brd[:, None] > .5) if reg != 'none' else True), m5, 5, id='F6_LEADER_PAUSE', params=f'mom126_top20%;above_sma50;rank=lowest_5d_return/ATR;regime={reg};K=5;hold={H}', hold=H, exit_close=True)
    top(B)
    gd = (Z['gap'] >= .05) & (Z['rv'] >= 2) & (Z['dopen'] > 0) & (Z['loc'] >= .5) & e
    for H in (10, 20): B = eod(D, Z, gd, Z['gap'] / Z['atrp'], 5, id='F7_GAP_DRIFT', params=f'gap>=5%;rv>=2;closed_above_open;buy_gap_day_close;K=5;hold={H}', hold=H, exit_close=True)
    pb = np.zeros((T, N), bool); sc_ = np.full((T, N), np.nan); lo = D['l']; c = D['c']                       # first red day 3-10 sessions after a held gap whose gap-day open was never lost on a close
    for k in range(3, 11):
        g0 = np.zeros((T, N), bool); g0[k:] = gd[:-k]; op = np.full((T, N), np.nan); op[k:] = Z['op'][:-k]; mn = np.full((T, N), np.inf); red = np.zeros((T, N), bool)
        for i in range(1, k): q = np.full((T, N), np.nan); q[k:] = c[i:T - k + i]; p = np.full((T, N), np.nan); p[k:] = c[i - 1:T - k + i - 1]; mn = np.fmin(mn, q); red |= (q < p) & (i >= 3)
        pb |= g0 & (mn >= op) & (Z['c'] >= op) & (Z['dret'] < 0) & ~red
    for H in (10, 20): B = eod(D, Z, pb, -Z['dret'] / Z['atrp'], 5, id='F7_GAP_DRIFT', params=f'first_red_day_3to10d_after_held_gap;K=5;hold={H}', hold=H, exit_close=True)
    mk1 = np.nanmean(np.where(e, Z['dret'], np.nan), axis=1); mk1 = np.nan_to_num(mk1); ew = np.nan_to_num(np.nanmean(np.where(np.vstack([np.zeros((1, N), bool), D['elig'][:-1]]), D['c'] / D['pc'] - 1, np.nan), axis=1)); mk3 = mk1.copy(); mk3[2:] += ew[1:-1] + ew[:-2]
    ld = rk(Z['m126'], e) >= .7
    for nm, m in (('EW_3d<=-3%', mk3 <= -.03), ('EW_1d<=-2%', mk1 <= -.02)):
        for H in (3, 5): B = eod(D, Z, ld & m[:, None], Z['atrp'], 5, id='F8_MARKET_DROP', params=f'{nm};mom126_top30%;rank=ATR%;K=5;hold={H}', hold=H, exit_close=True)
        print(nm, 'days', int(m[D['dates'].year >= 2015].sum()))
    sic = (D['meta'].sic.fillna(0).values // 10).astype(int); gm = np.full((T, N), np.nan); med = np.nanmedian(np.where(e, Z['dret'], np.nan), axis=1)
    for g in np.unique(sic):
        q = sic == g
        if q.sum() < 5 or g == 0: continue
        x = np.where(e[:, q], Z['dret'][:, q], np.nan); n = np.isfinite(x).sum(1); gm[:, q] = np.where(n >= 5, np.nanmedian(x, axis=1), np.nan)[:, None]
    sur = (gm - med[:, None]) >= .015; dif = (Z['dret'] - gm) / Z['atrp']
    for nm, m, s_ in (('laggards', dif < 0, -dif), ('leaders', dif > 0, dif)):
        for xn, H in (('close+1', 1), ('close+3', 3)): B = eod(D, Z, sur & m, s_, 5, id='F9_SECTOR_SURGE', params=f'SIC3_median>=1.5%_above_market;{nm};K=5;exit={xn}', hold=H, exit_close=True)
    flush()
@nb.njit(parallel=True, cache=True)
def _dip(X, r, lev, m0, m1):
    """first bar in [m0,m1] whose close <= lev, buy the open of the next bar that exists. returns m_in, p_in"""
    n = len(r); A = np.full((n, 2), np.nan); A[:, 0] = -1
    for i in nb.prange(n):
        for m in range(m0, m1 + 1):
            if X[r[i], m, 3] <= lev[i]:
                for u in range(m + 1, 390):
                    if not np.isnan(X[r[i], u, 0]): A[i, 0] = u; A[i, 1] = X[r[i], u, 0]; break
                break
    return A
def dips(D, xs_=(1., 1.5)):
    P = f'{WK}dip.parquet'
    if not os.path.exists(P):
        J = daily(D); led = (D['_mom6'] >= .7) & (D['c'] > J['s50']); acc = []
        for y in YRS:
            Y = cube(y, D); q = np.where(Y.el & (Y.t > 0) & (Y.j >= 0))[0]; q = q[led[Y.t[q] - 1, Y.j[q]]]; t, j = Y.t[q], Y.j[q]
            for x in xs_: A = _dip(Y.X, q, Y.pc[q] - x * Y.atr[q], 15, 330); k = A[:, 0] >= 0; acc.append(pd.DataFrame(np.c_[t, j, D['raw_c'][t, j] / D['c'][t, j], np.full(len(q), x), A][k], columns=['t', 'j', 'f', 'x', 'm', 'p']))
            del Y
        pd.concat(acc).reset_index(drop=True).to_parquet(P)
    return pd.read_parquet(P)
def run_e(D):
    """batch E: leaders falling x ATR below the prior close during the session, bought at the next bar's open, first come first served (4); W6 sized up (4); neighbours of the two best daily rules (6)"""
    z0 = dips(D)
    for x in (1., 1.5):
        z = z0[z0.x == x]; t, j = z.t.values.astype(int), z.j.values.astype(int); pin = z.p.values / z.f.values; print('dip triggers per day', x, len(z) / 1511)
        for xn, H in (('same_day_close', 0), ('close+1', 1)):
            R = carry(D, t, j, pin, hold=1, exit_close=True)
            if H == 0: R[:, 2] = t; R[:, 3] = D['c'][t, j]; R[:, 4] = 3
            log(D, 'F10_LEADER_INTRADAY_DIP', f'{x}ATR_below_prior_close;mom126_top30%;above_sma50;09:46-15:00;K=5;exit={xn}', lambda lv, nt: orders(D, t, j, pin, z.m.values, D['_mom6'][t - 1, j], .2, R, lv, nt))
    ZX = w6_trig(D)
    for fl in (.05, .04):
        for nm, hold in (('EMA21', -1), ('none', 20)): B = w6_cell(D, ZX, nm, 'breadth>50%', fl, 0, risk=.01, wmax=.34, hold=hold, id='F11_W6_SIZED_UP', extra=f';risk1%;max34%;maxhold={hold if hold > 0 else "none"}')
    Z = prep(D); e = Z['e']; up = (Z['c'] > Z['s50']) & (rk(Z['atrp'], e) >= .5); brd = lib.lag(daily(D)['brd'][:, None], 1); gd = (Z['gap'] >= .05) & (Z['rv'] >= 2) & (Z['dopen'] > 0) & (Z['loc'] >= .5)
    eod(D, Z, up, Z['m126'], 8, id='F2_LEADER_HOLD', params='rank=m126;above_sma50;vol_top_half;K=8;hold=20', hold=20, exit_close=True)
    eod(D, Z, up & (brd > .5), Z['m126'], 5, id='F2_LEADER_HOLD', params='rank=m126;above_sma50;vol_top_half;breadth>50%;K=5;hold=20', hold=20, exit_close=True)
    for g, K, H in ((.05, 3, 20), (.05, 5, 15), (.08, 5, 20), (.03, 5, 20)): B = eod(D, Z, (Z['gap'] >= g) & (Z['rv'] >= 2) & (Z['dopen'] > 0) & (Z['loc'] >= .5), Z['gap'] / Z['atrp'], K, id='F7_GAP_DRIFT', params=f'gap>={g:.0%};rv>=2;closed_above_open;buy_gap_day_close;K={K};hold={H}', hold=H, exit_close=True)
    flush()
def pieces(D):
    """order builders of the rules that go into the stacks; each called through its own function with log() in collect mode, so the rule code is identical to the single-rule cells"""
    global _COL; Z = prep(D); e = Z['e']; ZX = w6_trig(D); J = daily(D); z = scan(D, 'brk', dict(gap4=None))['gap4']; gp = D['o'][z.t.astype(int), z.j.astype(int)] / D['pc'][z.t.astype(int), z.j.astype(int)] - 1; z = z[gp >= .08]; up = (Z['c'] > Z['s50']) & (rk(Z['atrp'], e) >= .5); gd = lambda g: (Z['gap'] >= g) & (Z['rv'] >= 2) & (Z['dopen'] > 0) & (Z['loc'] >= .5); out = {}
    def get(k, fn): global _COL; _COL = []; fn(); out[k] = _COL[0]; _COL = None
    for fl in (.05, .04): get(f'W6h20_{fl:.0%}', lambda: w6_cell(D, ZX, 'none', 'breadth>50%', fl, 0, risk=.01, wmax=.34, hold=20)); get(f'W6e21_{fl:.0%}', lambda: w6_cell(D, ZX, 'EMA21', 'breadth>50%', fl, 0, risk=.01, wmax=.34))
    for H in (15, 20): get(f'GAP{H}', lambda: eod(D, Z, gd(.05), Z['gap'] / Z['atrp'], 5, hold=H, exit_close=True))
    get('LEAD20', lambda: eod(D, Z, up, Z['m126'], 5, hold=20, exit_close=True)); get('GAPGO', lambda: ride(D, z, z.rv.values, 0, D['c'] < J['e9'], '', '')); return out
def stack(D, P, spec, params, **kw):
    """spec: list of (piece, exposure cap)"""
    return log(D, 'F12_STACK', params, lambda lv, nt: pd.concat([P[k](lv).assign(rid=i) for i, (k, _) in enumerate(spec)]), capx=[c for _, c in spec], **kw)
def run_f(D):
    P = pieces(D); W6 = ('W6h20_5%', 10.)
    for sp in ([W6, ('GAP20', .6)], [W6, ('LEAD20', .6)], [W6, ('GAP20', .35), ('LEAD20', .35)], [W6, ('GAP20', .6), ('GAPGO', .3)]): B = stack(D, P, sp, '+'.join(f'{k}[cap{c:.0%}]' if c < 9 else k for k, c in sp)); conc(B)
    flush()
NM = lambda sp: '+'.join(f'{k}[cap{c:.0%}]' if c < 9 else k for k, c in sp)
BEST = [('W6h20_5%', 10.), ('GAP20', .35), ('LEAD20', .35)]
def run_g(D):
    """last 6 cells: neighbours and ablation of the best stack (5) + 'recycle' sensitivity (1)"""
    P = pieces(D)
    for sp in ([('W6h20_4%', 10.)] + BEST[1:], [('W6e21_5%', 10.)] + BEST[1:], [BEST[0], ('GAP20', .5), ('LEAD20', .5)], [BEST[0], ('GAP15', .35), ('LEAD20', .35)], [('GAP20', .5), ('LEAD20', .5)]): stack(D, P, sp, NM(sp))
    stack(D, P, BEST, NM(BEST), mode='recycle', reuse=True); flush()
def run_check(D):
    """not new rules: luck checks on the best stack and on the best single rules (written to the csv under *_CHECK ids)"""
    P = pieces(D); d = D['dates']; m = (d >= '2015-01-02'); el = np.vstack([np.zeros((1, D['c'].shape[1]), bool), D['elig'][:-1]]); u = np.nan_to_num(np.nanmean(np.where(el, D['c'] / D['pc'] - 1, np.nan), axis=1)); ew = pd.Series(u, d)[m]; Z = prep(D); hv = pd.Series(np.nan_to_num(np.nanmean(np.where(el & (rk(Z['atrp'], el) >= .7) & (D['c'] > 0), D['c'] / D['pc'] - 1, np.nan), axis=1)), d)[m]; spy = D['SPY'].pct_change(fill_method=None)[m].fillna(0)
    for nm, sp in (('stack', BEST), ('W6h20', BEST[:1]), ('GAP20', [('GAP20', 10.)]), ('LEAD20', [('LEAD20', 10.)])):
        mk = lambda lv, ban=(), P=P, sp=sp: (lambda Q: Q[~Q.j.isin(ban)])(pd.concat([P[k](lv).assign(rid=i) for i, (k, _) in enumerate(sp)])); cp = [c for _, c in sp]; Q = mk('base'); B = mbook(D, Q, capx=cp); r = B['r']; print('=====', nm, 'day_net', round(B['s']['day_net'], 4))
        g = lambda q: 100 * np.expm1(np.log1p(q).mean()); print('  avg daily move of the account', round(100 * r.std(), 2), '% | gap to 0.30%:', round(B['s']['day_net'] - .3, 3), 'gap to 0.16%:', round(B['s']['day_net'] - .16, 3))
        for bn, x in (('EW halal universe', ew), ('high-ATR third of the universe', hv), ('SPY', spy)):
            X = np.c_[np.ones(len(r)), x.reindex(r.index).values]; c, *_ = np.linalg.lstsq(X, r.values, rcond=None); e = r.values - X @ c; se = np.sqrt(np.linalg.inv(X.T @ X)[0, 0] * (e ** 2).sum() / (len(r) - 2)); pre = r.index.year < 2020; c2, *_ = np.linalg.lstsq(X[pre], r.values[pre], rcond=None); print(f'  vs {bn}: benchmark {g(x):+.3f}%/day beta {c[1]:.2f} alpha {100*c[0]:+.3f}%/day t {c[0]/se:.1f} | 2015-2019 alpha {100*c2[0]:+.3f}%/day')
        sh = []
        for k in range(0, 20): sh.append(mbook(D, Q, capx=cp, start=str(d[d.searchsorted(pd.Timestamp('2015-01-02')) + k].date()))['s']['day_net'])
        print('  start shifted 0-19 sessions: day_net min %.3f median %.3f max %.3f' % (min(sh), np.median(sh), max(sh)))
        G = B['G']; best = (G['size'] * G.net).groupby(G.j).sum().nlargest(10).index.values; rb = {k: mbook(D, mk('base', best[:k]), capx=cp)['s'] for k in (1, 3, 5, 10)}; print('  best stocks banned and book re-run:', {k: round(v['day_net'], 3) for k, v in rb.items()})
        rng = np.random.default_rng(0); dr = [mbook(D, Q[rng.random(len(Q)) > .3], capx=cp)['s']['day_net'] for _ in range(60)]; print('  30%% of signals missed at random, 60 runs: 5th pct %.3f median %.3f 95th pct %.3f' % tuple(np.percentile(dr, [5, 50, 95])))
        L = np.log1p(r.values); bs = []
        for _ in range(2000): i = rng.integers(0, len(L), len(L) // 20 + 1); bs.append(L[((i[:, None] + np.arange(20)) % len(L)).ravel()[:len(L)]].mean())
        print('  20-day block bootstrap of day_net: 5%% %.3f 50%% %.3f 95%% %.3f | share of resamples >= 0.30: %.4f, >= 0.16: %.3f' % (*(100 * np.percentile(bs, [5, 50, 95])), np.mean(np.array(bs) >= np.log(1.003)), np.mean(np.array(bs) >= np.log(1.0016)))); print('  ', {k: round(v, 3) for k, v in robust(r, D).items()}, 'year', {y: round(g(q), 3) for y, q in r.groupby(r.index.year)})
        for k, v in (('start_shift_median', np.median(sh)), ('30pct_missed_median', np.median(dr)), ('top5_stocks_banned', rb[5]['day_net'])): _LOG.append(dict(id='F12_CHECK', params=f'{nm};{k}', mode='cash', level='base', day_net=v))
    top(mbook(D, pd.concat([P[k]('base').assign(rid=i) for i, (k, _) in enumerate(BEST)]), capx=[c for _, c in BEST])); flush()
if __name__ == '__main__':
    D = lib.load(design=True)
    for a in sys.argv[1:]: globals()['run_' + a](D)
