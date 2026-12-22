"""Sceptic re-code of the 'passive_scalps' rules, written from the exact_rule text only (scalp/passive_scalps.py was NOT read while writing part A).
usage: check_passive_scalps.py prep | s1 | s6 | s2 ...   2015-2020 only."""
import sys, os; sys.path.insert(0, '/home/user/My-owns/halal_quant')
import numpy as np, pandas as pd, numba as nb, lib, intra
W = '/tmp/claude-0/s/634671056335/scratchpad/work/chkps_'; YRS = range(2015, 2021); nan = np.nan
EARLY = pd.to_datetime(['2015-11-27', '2015-12-24', '2016-11-25', '2017-07-03', '2017-11-24', '2018-07-03', '2018-11-23', '2018-12-24', '2019-07-03', '2019-11-29', '2019-12-24', '2020-11-27', '2020-12-24'])

@nb.njit(cache=True)
def clean(x):
    """bad print rule: ignore a bar whose close is >20% from the last good close if the next traded bar is back within 10% of that last close. modifies a copy; returns copy"""
    y = x.copy(); last = np.nan; n = 390
    for m in range(n):
        c = y[m, 3]
        if np.isnan(c): continue
        if not np.isnan(last) and abs(c / last - 1) > .2:
            for q in range(m + 1, n):
                if not np.isnan(x[q, 3]):
                    if abs(x[q, 3] / last - 1) <= .1: y[m, :] = np.nan
                    break
        if not np.isnan(y[m, 3]): last = c
    return y

@nb.njit(parallel=True, cache=True)
def pack(X, out, C):
    for r in nb.prange(len(X)):
        y = clean(X[r].astype(np.float64)); last = np.nan
        for m in range(390):
            for k in range(5): out[r, m, k] = y[m, k]
            if not np.isnan(y[m, 3]): last = y[m, 3]
            C[r, m] = last

def prep():
    D = lib.load(design=True)
    for y in YRS:
        if os.path.exists(W + f'{y}.parquet') and os.path.exists(W + f'x{y}.npy'): continue
        Y = intra.year(y, D); assert y <= 2020
        with np.errstate(all='ignore'): u = Y.el & (Y.adv >= 1e8) & (Y.pc >= 20) & (Y.atr > 0)
        r = np.flatnonzero(u); d = pd.to_datetime(Y.d[r]); T = pd.DataFrame(dict(r=r, d=d, t=Y.t[r], j=Y.j[r], tic=Y.ticker[r], pc=Y.pc[r], atr=Y.atr[r], adv=Y.adv[r], mc=Y.mc[r], early=d.isin(EARLY)))
        f = D['raw_c'][T.t, T.j] / D['c'][T.t, T.j]
        for k in 'ohlc': T['d' + k] = D[k][T.t, T.j] * f
        out = np.empty((len(r), 390, 5), 'float32'); C = np.empty((len(r), 390), 'float32')
        for a in range(0, len(r), 4000): pack(np.asarray(Y.X[r[a]:r[min(a + 4000, len(r)) - 1] + 1])[r[a:a + 4000] - r[a]], out[a:a + 4000], C[a:a + 4000])
        lb = (~np.isnan(out[:, :, 3])).shape[1] - 1 - np.argmax(~np.isnan(out[:, ::-1, 3]), 1); T['lastbar'] = lb
        q = T.groupby('d').lastbar.max(); print(y, len(r), 'days', T.d.nunique(), 'cube days', pd.to_datetime(Y.d).nunique(), 'early by data', [str(x.date()) for x in q.index[q < 385]], 'listed', [str(x.date()) for x in EARLY if x.year == y], flush=True)
        np.save(W + f'c{y}.npy', C); np.save(W + f'x{y}.npy', out); pd.Series(np.unique(Y.d)).to_frame('d').to_parquet(W + f'days{y}.parquet'); T.to_parquet(W + f'{y}.parquet'); del out, C, Y

@nb.njit(cache=True)
def s1row(x, A, k, ab, near, END, tick, wick, arm):
    """returns arm bar, fill bar, L, first live open flag, open of fill bar, low of fill bar, close of fill bar, vol, exit px, last bar, P"""
    P = nan
    for m in range(0, ab + 1):
        if not np.isnan(x[m, 3]): P = x[m, 3]
    lb = -1
    for m in range(389, -1, -1):
        if not np.isnan(x[m, 3]): lb = m; break
    z = (-1., -1., nan, nan, nan, nan, nan, nan, float(lb), P)
    if np.isnan(P): return z
    L = P - k * A; am = ab if not arm else -1
    if arm:
        for m in range(ab + 1, END):
            if not np.isnan(x[m, 2]) and x[m, 2] <= L + near * A: am = m; break
        if am < 0: return z
    last = P
    for m in range(ab + 1, am + 1):
        if not np.isnan(x[m, 3]): last = x[m, 3]
    for m in range(am + 1, END + 1):
        if np.isnan(x[m, 0]): continue
        if x[m, 2] <= L - tick:
            ok = True
            if wick:
                b = min(x[m, 0], x[m, 3], last)
                if b - x[m, 2] > .5 * A:
                    ok = False
                    for q in range(m + 1, 390):
                        if not np.isnan(x[q, 2]): ok = x[q, 2] <= b - .5 * (b - x[m, 2]); break
            if ok: return float(am), float(m), L, x[m, 0], x[m, 2], x[m, 3], x[m, 4], x[lb, 3], float(lb), P
        last = x[m, 3]
    return float(am), -1., L, nan, nan, nan, nan, x[lb, 3], float(lb), P

@nb.njit(parallel=True, cache=True)
def s1all(X, A, k, ab, near, END, tick, wick, arm, shift):
    n = len(X); R = np.empty((n, 10))
    for r in nb.prange(n):
        a = s1row(X[r].astype(np.float64), A[r], k, ab, near, END[r], tick[r], wick, arm)
        for i in range(10): R[r, i] = a[i]
    return R

def load(y, minatr=0.):
    T = pd.read_parquet(W + f'{y}.parquet'); X = np.load(W + f'x{y}.npy', mmap_mode='r'); i = np.flatnonzero(T.atr.values / T.pc.values >= minatr); T = T.iloc[i].reset_index(drop=True); X = np.asarray(X[i]); X[T.early.values, 210:] = nan; return T, X      # bars after an early close are post-market
def days(): return pd.to_datetime(np.sort(np.concatenate([pd.read_parquet(W + f'days{y}.parquet').d.values for y in YRS])))
def dn(r): return 100 * (np.exp(np.log1p(r).mean()) - 1)
def summ(G, K, D, tag, net='net'):
    """day-level stats from taken trades G (d, gross, net)"""
    r = (G.groupby('d')[net].sum() / K).reindex(D, fill_value=0.); g = (G.groupby('d').gross.sum() / K).reindex(D, fill_value=0.); q = G.groupby('d').gross.agg(['sum', 'size']); n = len(G); e = (G.gross - G.gross.mean()).groupby(G.d).sum(); t = G.gross.mean() / (np.sqrt((e ** 2).sum()) / n); eq = (1 + r).cumprod(); top = r.sort_values(ascending=False).index[:5]
    yr = [dn(r[r.index.year == y]) for y in YRS]; cv = (r.index >= '2020-02-01') & (r.index < '2020-05-01'); o = dict(tag=tag, n=n, days=q.shape[0], gross_day=dn(g), net_day=dn(r), CAGR=100 * ((1 + r).prod() ** (252 / len(r)) - 1), DD=100 * (eq / eq.cummax().clip(lower=1) - 1).min(), gbp=1e4 * G.gross.mean(), nbp=1e4 * G[net].mean(), t=t, win=100 * (G[net] > 0).mean(), exCovid=dn(r[~cv]), exTop5=dn(r.drop(top)), yrs=' '.join(f'{v:+.3f}' for v in yr)); return o
def show(L):
    pd.set_option('display.width', 250, 'display.max_columns', 50); print(pd.DataFrame(L).round(4).to_string(index=False), flush=True)

def s1_orders(k=1., minatr=.04, near=.15, ab=29, arm=True, level='base', wick=True, last_entry=330, T_X=None):
    Q = []
    for y in YRS:
        T, X = load(y, minatr) if T_X is None else T_X[y]; tick = np.asarray(intra.pen(T.pc.values, T.adv.values, T.mc.values, level), float); END = np.where(T.early, 150, last_entry)
        R = s1all(X, T.atr.values, k, ab, near, END, tick, wick, arm, 0); G = T.copy()
        for i, c in enumerate(['arm', 'fill', 'L', 'fo', 'fl', 'fc', 'fv', 'px', 'lb', 'P']): G[c] = R[:, i]
        G['i'] = np.arange(len(G)); Q.append(G[G.arm >= 0])
    return pd.concat(Q, ignore_index=True)
def take_orders(Q, K, rank=None):
    Q = Q.assign(ra=Q.atr / Q.pc); Q = Q.sort_values(['d', 'arm', 'ra' if rank is None else rank, 'j'], ascending=[True, True, False, True]); return Q[Q.groupby('d').cumcount() < K]
def s1_cost(G, K, level='base', mult=1., fillmode='reported'):
    """fillmode reported: min(open, L) for every fill, commission only.
    honest: an order that was already resting fills AT L (the seller hits our bid before the print gaps below), an order that is marketable on arrival pays the ask = open + half spread, capped at L."""
    G = G[G.fill >= 0].copy(); no = 5e4 / K; first = G.fo.notna() & (G.fill == G.nextbar) if 'nextbar' in G else G.fill == G.arm + 1; hs = intra.half_spread(G.fo.values, G.adv.values, G.mc.values, level); f = np.maximum(.6, .6 * (390 / np.maximum(G.fill.values, 5)) ** .4)
    if fillmode == 'reported': p = np.minimum(G.fo, G.L)
    else: p = np.where(first, np.minimum(G.fo * (1 + hs * f), G.L), G.L)
    ci = intra.side_cost(p, G.adv.values, G.mc.values, G.fill.values, 'limit', level, no) * mult; co = intra.side_cost(G.px.values, G.adv.values, G.mc.values, 389, 'close', level, no) * mult
    G['p'] = p; G['gross'] = G.px / p - 1; G['ci'] = ci; G['co'] = co; G['net'] = G.px * (1 - co) / (p * (1 + ci)) - 1; return G

# ---------- S6 and S2, from the rule text ----------
@nb.njit(cache=True)
def nxt(x, m, last):
    """first bar > m that has a trade (within the session) or -1"""
    for q in range(m + 1, last + 1):
        if not np.isnan(x[q, 0]): return q
    return -1
def s6(U=.4, minra=.03, level='base', delay=0, hold=None, universe_shuffle=None):
    """checkpoint residual losers; entries are the open of the first traded bar at or after c+1+delay"""
    Q = []
    for y in YRS:
        T, X = load(y); C = np.load(W + f'c{y}.npy', mmap_mode='r'); ra = T.atr.values / T.pc.values; op = X[:, :, 0]; has = ~np.isnan(op); fo = op[np.arange(len(T)), has.argmax(1)]; ok = has.any(1) & (abs(fo / T.pc.values - 1) < .04) & (ra >= minra); lb = 389 - has[:, ::-1].argmax(1); px = X[np.arange(len(T)), lb, 3]
        for c in (59, 119, 179, 239, 299):
            q = np.where(T.early, 209, 389) - 1 > c; R = np.where(q, C[:, c] / C[:, c - 30] - 1, nan); med = pd.Series(R).groupby(T.d.values).transform('median').values; u = (R - med) / ra; i = np.flatnonzero(ok & q & (u <= -U))
            if len(i) == 0: continue
            h = has[i, c + 1 + delay:]; e = c + 1 + delay + h.argmax(1); g = h.any(1); i, e = i[g], e[g]; G = T.iloc[i].copy(); G['i'] = i; G['c'] = c; G['u'] = u[i]; G['fill'] = e; G['p'] = op[i, e]; G['px'] = px[i]; G['yr'] = y; Q.append(G)
    Q = pd.concat(Q); return Q[Q.fill < np.where(Q.early, 209, 389)]
def s6_take(Q, K=5):
    Q = Q.sort_values(['d', 'c', 'u']).drop_duplicates(['d', 'j']); return Q[Q.groupby('d').cumcount() < K].copy()
def mkt_cost(G, K, level='base', mult=1.):
    no = 5e4 / K; ci = intra.side_cost(G.p.values, G.adv.values, G.mc.values, G.fill.values, 'market', level, no) * mult; co = intra.side_cost(G.px.values, G.adv.values, G.mc.values, 389, 'close', level, no) * mult; G['gross'] = G.px / G.p - 1; G['net'] = G.px * (1 - co) / (G.p * (1 + ci)) - 1; return G

@nb.njit(cache=True)
def s2row(x, C, A, pc, xx, hold, last, mlast, tick, delay):
    """returns signal bar, entry bar, entry px, exit bar, exit px, reason(1 stop 2 target 3 time 4 close), flush size"""
    n = last + 1; v = np.zeros(n); cv = 0.
    for m in range(n):
        if not np.isnan(x[m, 4]): cv += x[m, 4]
        v[m] = cv
    m = 15
    while m <= mlast:
        if np.isnan(x[m, 3]) or np.isnan(C[m - 5]): m += 1; continue
        r = C[m] / C[m - 5] - 1; v5 = v[m] - v[m - 5]
        if not (r <= -xx * A / pc and v5 >= 3 * 5 * v[m] / (m + 1)): m += 1; continue
        F = np.inf
        for q in range(m - 5, m + 1):
            if not np.isnan(x[q, 2]): F = min(F, x[q, 2])
        ph = x[m, 1]; trig = -1
        for b in range(m + 1, min(m + 10, last) + 1):
            if np.isnan(x[b, 3]): continue
            F = min(F, x[b, 2])
            if x[b, 3] > ph: trig = b; break
            ph = x[b, 1]
        if trig < 0: m += 11; continue
        e = nxt(x, trig + delay, last)
        if e < 0: return -1., -1., nan, -1., nan, 0., 0.
        p = x[e, 0]; st = F - .05 * A; tg = p + .5 * (C[m - 5] - p); l = p; lm = e
        for q in range(e, last + 1):
            if np.isnan(x[q, 0]): continue
            if q > e and q >= e + hold: return float(m), float(e), p, float(q), x[q, 0], 3., r * pc / A
            if x[q, 2] <= st: return float(m), float(e), p, float(q), min(x[q, 0], st), 1., r * pc / A
            if q > e and x[q, 1] >= tg + tick: return float(m), float(e), p, float(q), max(x[q, 0], tg), 2., r * pc / A
            l = x[q, 3]; lm = q
        return float(m), float(e), p, float(lm), l, 4., r * pc / A
    return -1., -1., nan, -1., nan, 0., 0.
@nb.njit(parallel=True, cache=True)
def s2all(X, C, A, pc, xx, hold, last, mlast, tick, delay):
    R = np.empty((len(X), 7))
    for r in nb.prange(len(X)):
        a = s2row(X[r].astype(np.float64), C[r].astype(np.float64), A[r], pc[r], xx, hold, last[r], mlast[r], tick[r], delay)
        for i in range(7): R[r, i] = a[i]
    return R
def s2(xx=.75, hold=30, level='base', delay=0, mult=1.):
    Q = []
    for y in YRS:
        T, X = load(y); C = np.asarray(np.load(W + f'c{y}.npy', mmap_mode='r')); tick = np.asarray(intra.pen(T.pc.values, T.adv.values, T.mc.values, level), float); R = s2all(X, C, T.atr.values, T.pc.values, xx, hold, np.where(T.early, 209, 389), np.where(T.early, 150, 330), tick, delay); G = T.copy()
        for i, c in enumerate(['sig', 'fill', 'p', 'xb', 'px', 'why', 'fl']): G[c] = R[:, i]
        Q.append(G[G.fill >= 0])
    G = pd.concat(Q).sort_values(['d', 'fill', 'fl']); G = G[G.groupby('d').cumcount() < 5].copy(); no = 1e4; a = (G.adv.values, G.mc.values); ci = intra.side_cost(G.p.values, *a, G.fill.values, 'market', level, no); f = lambda o, m: intra.side_cost(G.px.values, *a, m, o, level, no); w = G.why.values; co = np.select([w == 1, w == 2, w == 3], [f('stop', G.xb.values), f('limit', G.xb.values), f('market', G.xb.values)], f('close', 389)); G['gross'] = G.px / G.p - 1; G['net'] = G.px * (1 - co * mult) / (G.p * (1 + ci * mult)) - 1; return G

if __name__ == '__main__':
    a = sys.argv[1]
    if a == 'prep': prep()
    if a == 's1':
        D = days(); print('days', len(D)); out = []
        for lv in ['base', 'opt']:
            Q = s1_orders(level=lv); G = s1_cost(take_orders(Q, 2), 2, lv); out.append(summ(G, 2, D, f'S1 best {lv} as reported'))
            if lv == 'base': G.to_parquet(W + 's1.parquet'); Q.to_parquet(W + 's1q.parquet'); out.append(summ(s1_cost(take_orders(Q, 2), 2, lv, 2.), 2, D, 'S1 base x2')); print('orders', len(Q), 'slots', len(take_orders(Q, 2)), 'fills', len(G))
            out.append(summ(s1_cost(take_orders(Q, 2), 2, lv, 1., 'honest'), 2, D, f'S1 best {lv} honest fill price'))
            Q = s1_orders(k=.75, minatr=0., arm=False, level=lv); Q.to_parquet(W + f's1r_{lv}.parquet')
        show(out)
    if a == 'others':
        D = days(); out = []
        for lv in ['base', 'opt']:
            Q = s1_orders(k=.75, minatr=0., arm=False, level=lv); G = s1_cost(take_orders(Q, 5), 5, lv); out.append(summ(G, 5, D, f'S1 resting k.75 K5 {lv}')); out.append(summ(s1_cost(take_orders(Q, 5), 5, lv, 1., 'honest'), 5, D, f'S1 resting honest {lv}'))
            for dl in (0, 1): G = mkt_cost(s6_take(s6(level=lv, delay=dl)), 5, lv); out.append(summ(G, 5, D, f'S6 best {lv} delay{dl}')); (G.to_parquet(W + 's6.parquet') if lv == 'base' and dl == 0 else 0)
            for dl in (0, 1): G = s2(level=lv, delay=dl); out.append(summ(G, 5, D, f'S2 best {lv} delay{dl}')); (G.to_parquet(W + 's2.parquet') if lv == 'base' and dl == 0 else 0)
        show(out)
