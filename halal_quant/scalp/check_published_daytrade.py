"""Sceptic's independent re-code of D1, D1X and D6 (group published_daytrade), written from the exact_rule text only.
usage: check_published_daytrade.py prep | eval     (caches: work/chkpub_*; prints tables, writes no result file)"""
import sys, os, numpy as np, pandas as pd, numba as nb
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import lib, intra as I
W = '/tmp/claude-0/s/634671056335/scratchpad/work'; O, H, L, C, V = range(5); YEARS = range(2015, 2021); DRY = False

@nb.njit(cache=True)
def clean(X):
    """bad-print rule of the text: drop a bar whose close is >20% from last accepted close unless next bar is within 10% of it; clip wicks >20% beyond the bar's own open/close range. returns count dropped, clipped"""
    nd = nc = 0
    for r in range(X.shape[0]):
        last = np.nan
        for m in range(390):
            c = X[r, m, 3]
            if np.isnan(c): continue
            if not np.isnan(last) and abs(c / last - 1) > .2:
                k = m + 1
                while k < 390 and np.isnan(X[r, k, 3]): k += 1
                if k == 390 or abs(X[r, k, 3] / c - 1) > .1: X[r, m, :] = np.nan; nd += 1; continue
            t = max(X[r, m, 0], c) * 1.2; b = min(X[r, m, 0], c) * .8
            if X[r, m, 1] > t: X[r, m, 1] = max(X[r, m, 0], c); nc += 1
            if X[r, m, 2] < b: X[r, m, 2] = min(X[r, m, 0], c); nc += 1
            last = c
    return nd, nc

@nb.njit(cache=True)
def first5(X):
    n = X.shape[0]; hh = np.full(n, np.nan); ll = np.full(n, np.nan); lc = np.full(n, np.nan); v = np.zeros(n)
    for r in range(n):
        for m in range(5):
            if np.isnan(X[r, m, 3]): continue
            hh[r] = X[r, m, 1] if np.isnan(hh[r]) else max(hh[r], X[r, m, 1]); ll[r] = X[r, m, 2] if np.isnan(ll[r]) else min(ll[r], X[r, m, 2]); lc[r] = X[r, m, 3]; v[r] += X[r, m, 4]
    return hh, ll, lc, v

@nb.njit(cache=True)
def nxt(X, r, m):
    while m < 390 and np.isnan(X[r, m, 0]): m += 1
    return m

@nb.njit(cache=True)
def run(X, rows, hh, stopmode, stopval, entry, m0, delay, ebar):
    """entry 0 buy stop at hh | 1 confirm close>hh then next open | 2 plain open of first bar >= m0. delay = extra existing bars to wait before the fill.
    stopmode 0 none, 1 fill - stopval, 2 absolute stopval. ebar 1 = stop live on the entry bar. out: m_in, m_out, p_in, p_out, entry-bar $ value, close of entry bar"""
    n = len(rows); out = np.full((n, 6), np.nan)
    for i in range(n):
        r = rows[i]; mi = -1; p = np.nan
        if entry == 2: mi = nxt(X, r, m0)
        else:
            for m in range(m0, 390):
                if np.isnan(X[r, m, 0]): continue
                if entry == 0 and X[r, m, 1] >= hh[i]: mi = m; p = max(X[r, m, 0], hh[i]); break
                if entry == 1 and X[r, m, 3] > hh[i]: mi = nxt(X, r, m + 1); break
        for _ in range(delay):
            if 0 <= mi < 390: mi = nxt(X, r, mi + 1); p = np.nan
        if mi < 0 or mi > 389: continue
        if np.isnan(p): p = X[r, mi, 0]
        s = np.nan
        if stopmode == 1: s = p - stopval[i]
        if stopmode == 2: s = stopval[i]
        if stopmode == 2 and p <= s: continue
        mo = mi; px = np.nan; hit = 0
        for m in range(mi, 390):
            if np.isnan(X[r, m, 0]): continue
            if s == s and (m > mi or ebar) and X[r, m, 2] <= s: mo = m; px = min(X[r, m, 0], s) if m > mi else min(p, s); hit = 1; break
            mo = m; px = X[r, m, 3]
        out[i, 0] = mi; out[i, 1] = mo; out[i, 2] = p; out[i, 3] = px; out[i, 4] = X[r, mi, 4] * X[r, mi, 3]; out[i, 5] = hit
    return out

@nb.njit(cache=True)
def limfill(X, rows, lim, pn, a, b):
    n = len(rows); out = np.full((n, 6), np.nan)
    for i in range(n):
        r = rows[i]
        for m in range(a, b + 1):
            if np.isnan(X[r, m, 0]) or X[r, m, 2] > lim[i] - pn[i]: continue
            k = 389
            while np.isnan(X[r, k, 3]): k -= 1
            out[i, 0] = m; out[i, 1] = k; out[i, 2] = min(lim[i], X[r, m, 0]); out[i, 3] = X[r, k, 3]; out[i, 4] = X[r, m, 4] * X[r, m, 3]; out[i, 5] = 0; break
    return out

def daily(D):
    """lagged daily features I compute myself (row t = known at the close of t)"""
    roll = lambda a, n, k: pd.DataFrame(a).rolling(n, min_periods=k).mean().values; pc = D['pc']; tr = np.fmax(D['h'], pc) - np.fmin(D['l'], pc)
    ff = pd.DataFrame(D['c']).ffill(limit=5); rt = ff.pct_change(fill_method=None).values
    return dict(a14=roll(tr, 14, 10), v14=roll(D['v'], 14, 11), o14=roll(D['orv5'], 14, 11), s90=pd.DataFrame(rt).rolling(90, min_periods=60).std().values, low=D['l'])

def features(Y, D, F, X, rows):
    """everything known at the close of bar 4, from the cube X of `rows`"""
    t, j = Y.t[rows], Y.j[rows]; f = D['raw_c'][t, j] / D['c'][t, j]; g = lambda a: a[t - 1, j]; hh, ll, lc, v5 = first5(X); o0 = X[:, 0, O].astype(float)
    return pd.DataFrame(dict(row=rows, k=np.arange(len(rows)), t=t, d=Y.d[rows], tk=Y.ticker[rows], o0=o0, hh=hh, ll=ll, c4=lc, v5=v5, pc=Y.pc[rows], adv=Y.adv[rows], mc=Y.mc[rows], a20=Y.atr[rows], a14=g(F['a14']) * f, v14=g(F['v14']) / f, rv=v5 / (g(F['o14']) / f), rvY=v5 / Y.or5[rows], s90=g(F['s90']), pl=g(F['low']) * f, s20=Y.s20[rows], s200=Y.s200[rows]))

def uni(P): return (P.o0 > 5) & np.isfinite(P.pc) & np.isfinite(P.a20) & (P.v14 >= 1e6) & (P.a14 > .5) & np.isfinite(P.rv)
def top(P, K): return P.sort_values(['t', 'rv'], ascending=[True, False], kind='stable').groupby('t').head(K)
def pick(P, kind, floor, K):
    if kind == 'D1': q = top(P[uni(P) & (P.rv >= floor)], K); return q[q.c4 > q.o0]
    if kind == 'D1X': return top(P[uni(P) & (P.rv >= floor) & (P.adv >= 1e8) & (P.mc < 10e9) & (P.c4 > P.o0)], K)

def prep():
    D = lib.load(design=True); F = daily(D); assert max(YEARS) > 2020 or D['dates'][-1] < pd.Timestamp('2021-01-01') or DRY
    for y in YEARS:
        Y = I.year(y, D); rows = np.where(Y.el & np.isfinite(Y.pc))[0]; np.save(f'{W}/chkpub_days_{y}.npy', np.unique(Y.t[Y.t > 0])); X = np.array(Y.X[rows]); raw5 = X[:, :5].copy(); nd, nc = clean(X); P = features(Y, D, F, X, rows); P = P[np.isfinite(P.o0)]
        assert max(YEARS) > 2020 or (P.d < '2021').all()
        # benchmark paths: sum and count of gross returns from the open of minute m (last close if no bar) to the closing print, per day: mid-cap pools and the whole eligible universe
        u = P[P.adv >= 1e8]; o = pd.DataFrame(X[u.k.values, :, O].T); c = pd.DataFrame(X[u.k.values, :, C].T).ffill(); q = o.fillna(c.shift()).values.T; q = c.values.T[:, -1:] / q - 1; mid = (uni(u) & (u.mc < 10e9)).values; up = (u.c4 > u.o0).values
        B = {nm: (pd.DataFrame(q[m]).groupby(u.t.values[m]).sum(), pd.Series(u.t.values[m]).value_counts().sort_index()) for nm, m in dict(mkt=np.ones(len(u), bool), mid=mid, mid_up=mid & up, mid_down=mid & ~up).items()}; pd.to_pickle(B, f'{W}/chkpub_bench_{y}.pkl')
        keep = P[(uni(P) & (P.rv >= 1)) | ((P.adv >= 1e8) & (P.o0 >= 10) & (P.o0 / P.pl - 1 < -P.s90))].copy(); Z = X[keep.k.values]; keep['k'] = np.arange(len(keep)); keep.reset_index(drop=True).to_parquet(f'{W}/chkpub_P_{y}.parquet'); np.save(f'{W}/chkpub_X_{y}.npy', Z)
        # scramble test: noise from bar 5 on must not change any pick
        S = np.array(Y.X[rows[:20000]]); S[:, 5:] *= np.random.default_rng(0).uniform(.5, 1.5, S[:, 5:].shape).astype('f4'); clean(S); PS = features(Y, D, F, S, rows[:20000]); PS = PS[np.isfinite(PS.o0)]; P0 = P[P.row.isin(rows[:20000])]; res = []
        for kd, fl, K in [('D1', 1, 20), ('D1X', 1, 5), ('D1X', 2, 5)]: a, b = pick(P0, kd, fl, K), pick(PS, kd, fl, K); res.append((len(a), len(set(a.row) ^ set(b.row))))
        m = P.adv > 0; print(y, 'rows', len(rows), 'kept', len(keep), 'dropped bars', nd, 'clipped', nc, 'scramble (n, changed)', res, 'rv vs rvY equal', float(np.isclose(P.rv, P.rvY, rtol=1e-3).mean().round(4)), flush=True); del X, Z, Y

def load():
    P = []; X = {}
    for y in YEARS: p = pd.read_parquet(f'{W}/chkpub_P_{y}.parquet'); p['y'] = y; P.append(p); X[y] = np.load(f'{W}/chkpub_X_{y}.npy')
    return pd.concat(P, ignore_index=True), X, np.concatenate([np.load(f'{W}/chkpub_days_{y}.npy') for y in YEARS])

def trades(P, X, sel, entry='buystop', stop='none', m0=5, delay=0, ebar=1):
    out = []
    for y, g in sel.groupby('y'):
        sm, sv = dict(none=(0, g.a14 * 0), atr10=(1, .1 * g.a14), atr50=(1, .5 * g.a14), orlow=(2, g.ll))[stop]; r = run(X[y], g.k.values, g.hh.values, sm, sv.values.astype(float), dict(buystop=0, confirm=1, open=2)[entry], m0, delay, ebar); q = g.copy(); q[['m_in', 'm_out', 'p_in', 'p_out', 'ebv', 'hit']] = r; out.append(q)
    T = pd.concat(out); T = T[np.isfinite(T.m_in)].copy(); T['score'] = T.rv; return T

def cost(T, level, K, entry, notional=None):
    lv = 'base' if level != 'opt' else 'opt'; n = 5e4 / K; play = ((T.o0 / T.pc - 1).abs() >= .04) | (T.rv >= 2); a = (T.adv.values, T.mc.values)
    ci = I.side_cost(T.p_in.values, *a, T.m_in.values, entry, lv, n, play.values); st = T.hit.values == 1
    co = np.where(st, I.side_cost(T.p_out.values, *a, T.m_out.values, 'stop', lv, n, play.values), I.side_cost(T.p_out.values, *a, T.m_out.values, 'close', lv, n)); f = 2 if level == 'basex2' else 1; return T.assign(c_in=ci * f, c_out=co * f)

def summ(T, K, days, entry, tag, quiet=False, lv=('base', 'opt', 'basex2')):
    out = {}
    for l in lv:
        b = I.book(cost(T, l, K, entry), K=K, mode='cash', days=days); out[l] = b
    G, s = b['G'], b['s']; x = G.gross; dm = G.groupby('t').gross.agg(['sum', 'size']); e = (dm['sum'] - x.mean() * dm['size']); tcl = x.mean() / (np.sqrt((e ** 2).sum()) / len(x))
    if not quiet: print(f"{tag:58s} n {len(G):5d} gross {s['gross_bp']:6.1f}bp tcl {tcl:5.2f} dayG {s['day_gross']:7.4f} | " + ' '.join(f"{l} {out[l]['s']['day_net']:8.4f}" for l in lv) + f" | cost rt bp " + ' '.join(f"{1e4*(out[l]['G'].gross-out[l]['G'].net).mean():5.1f}" for l in lv) + f" depl {len(G)/K/len(days):.2f}", flush=True)
    return out
def geo(r): return 100 * np.expm1(np.log1p(r).mean())

if __name__ == '__main__' and sys.argv[1] == 'prep': prep()
if __name__ == '__main__' and sys.argv[1] == 'eval':
    P, X, days = load()
    for a in [('D1X', 'buystop', 'none', 1, 5), ('D1X', 'confirm', 'none', 2, 5), ('D1X', 'buystop', 'none', 2, 5), ('D1X', 'open', 'none', 1, 5), ('D1', 'buystop', 'none', 1, 5), ('D1', 'buystop', 'atr10', 1, 20), ('D1', 'buystop', 'orlow', 30, 20)]: summ(trades(P, X, pick(P, a[0], a[3], a[4]), a[1], a[2]), a[4], days, 'stop' if a[1] == 'buystop' else 'market', str(a))
