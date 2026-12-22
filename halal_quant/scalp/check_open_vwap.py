"""Sceptic's independent re-code of the two best 'open_vwap' rules (S5 gap-down, spec cell and deep-limit cell). Written from the rule text, not from open_vwap.py.
actions: ext (pull the pool and candidate bars from the year cubes) | run (rules, costs, stress tests)"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/My-owns/halal_quant'); import lib, intra
W = '/tmp/claude-0/s/634671056335/scratchpad/work/ckov_'; YR = range(2015, 2021); EQ = 5e4

def ext():
    D = lib.load(design=True); assert D['dates'][-1] <= pd.Timestamp('2020-12-31')
    on = D['o'] / D['pc'] - 1                                             # overnight returns, adjusted panel; row t known at the open of t
    sd = pd.DataFrame(on).rolling(40, min_periods=30).std().shift(1).values   # last 40 up to t-1
    pd.Series(D['dates']).to_frame('d').to_parquet(W + 'dates.parquet')
    for y in YR:
        Y = intra.year(y, D); ok = (Y.t > 0) & (Y.j >= 0); s = np.where(ok, sd[np.where(ok, Y.t, 1), np.where(ok, Y.j, 0)], np.nan)
        pool = np.where(Y.el & (Y.pc >= 20) & (((Y.mc >= 10e9) & (Y.adv >= 1e8)) | (Y.adv >= 1e9)))[0]
        X = np.array(Y.X[pool]); q = pd.DataFrame(dict(y=y, d=Y.d[pool], t=Y.t[pool], j=Y.j[pool], tk=Y.ticker[pool], pc=Y.pc[pool], atr=Y.atr[pool], adv=Y.adv[pool], mc=Y.mc[pool], s200=Y.s200[pool], sd=s[pool], or5=Y.or5[pool], nmin=Y.nmin[pool]))
        q['o0'] = X[:, 0, 0]; q['v5'] = np.nansum(X[:, :5, 4], 1); q['gap'] = q.o0 / q.pc - 1; q['z'] = q.gap / q.sd
        q['po'] = D['o'][q.t, q.j] * D['raw_c'][q.t, q.j] / D['c'][q.t, q.j]; q['pcl'] = D['raw_c'][q.t, q.j]
        np.save(W + f'O{y}.npy', X[:, :, 0]); c = np.where(q.z <= -1.5)[0]; np.save(W + f'X{y}.npy', X[c]); q['cx'] = -1; q.loc[c, 'cx'] = np.arange(len(c)); q.to_parquet(W + f'q{y}.parquet'); print(y, len(pool), 'cand', len(c), 'days', q.t.nunique(), 'panel days', (D['dates'].year == y).sum(), flush=True); del X, Y

if __name__ == '__main__' and sys.argv[1] == 'ext': ext()

def load():
    q = pd.concat([pd.read_parquet(W + f'q{y}.parquet') for y in YR], ignore_index=True); return q, {y: np.load(W + f'X{y}.npy') for y in YR}, np.sort(q.t.unique())
def nxt(x, m, last=389):
    """first existing bar at or after m"""
    for i in range(m, last + 1):
        if x[i, 0] == x[i, 0]: return i
    return -1
def orders(q, Z, n=10, trend=False, bar0=True):
    s = q[(q.z <= -Z) & (q.gap > -.15)]
    if trend: s = s[s.pc > s.s200]
    return s.sort_values(['t', 'z']).groupby('t').head(n).copy()
def rule(q, Xs, Z, k, live, H, trend, wcap, level, delay=0, fillpx='open', mk1=False, xlag=0, stake=None, xo='market', cancelopen=False):
    """returns filled orders with entry, exit, weights, costs. delay = extra bars before the order goes live; fillpx 'limit' = never better than the limit; mk1 = buy at market at the open of the next bar after the trade-through"""
    s = orders(q, Z, trend=trend); n = s.groupby('t').t.transform('size'); s['w'] = .1 if wcap is None else np.minimum(wcap, 1 / n); s['n'] = n; L = s.o0 - k * s.atr; pn = intra.pen(L.values, s.adv.values, s.mc.values, level); out = []
    for (i, r), l, p in zip(s.iterrows(), L.values, pn):
        x = Xs[r.y][r.cx]; e = -1; px = np.nan; mkt = False
        for m in range(1 + delay, live + 1):
            if x[m, 0] == x[m, 0] and x[m, 2] <= l - p: e = m; px = min(x[m, 0], l) if fillpx == 'open' else l; mkt = x[m, 0] <= l; break
        if e < 0: continue
        if mk1: e = nxt(x, e + 1); px = x[e, 0]; mkt = True
        if e >= H: continue
        b = nxt(x, H + xlag); po = x[b, 0] if b >= 0 else x[np.where(np.isfinite(x[:, 3]))[0][-1], 3]; out.append((i, e, px, b if b >= 0 else 389, po, mkt, l, b < 0))
    T = pd.DataFrame(out, columns=['i', 'a', 'pi', 'b', 'po_', 'mkt', 'lim', 'cl']); T = s.loc[T.i].reset_index(drop=True).assign(a=T.a.values, pi=T.pi.values, b=T.b.values, px=T.po_.values, mkt=T.mkt.values, lim=T.lim.values, cl=T.cl.values); T['Nord'] = len(s)
    N = EQ * T.w.values; pl = (T.gap.abs() >= .04) | (T.v5 / T.or5 >= 2)
    ci = intra.side_cost(T.pi, T.adv, T.mc, T.a, 'limit' if not mk1 else 'market', level, N, pl); co = np.where(T.cl, intra.side_cost(T.px, T.adv, T.mc, T.b, 'close', level, N, pl), intra.side_cost(T.px, T.adv, T.mc, T.b, xo, level, N, pl))
    if mk1: pass
    T['ci'], T['co'] = ci, co; T['g'] = T.px / T.pi - 1; T['net'] = T.px * (1 - T.co) / (T.pi * (1 + T.ci)) - 1; T['netx2'] = T.px * (1 - 2 * T.co) / (T.pi * (1 + 2 * T.ci)) - 1; T['cimk'] = intra.side_cost(T.pi, T.adv, T.mc, T.a, 'market', level, N, pl); return T
def acct(T, days, col='net', w=None):
    return (T[col] * (T.w if w is None else w)).groupby(T.t).sum().reindex(days, fill_value=0.)
def gm(r): return 100 * (np.exp(np.log1p(r).mean()) - 1)
def rep(T, days, col='net'):
    r = acct(T, days, col); e = (1 + r).cumprod(); dd = 100 * (e / e.cummax().clip(lower=1) - 1).min(); dg = (T.g - T.g.mean()).groupby(T.t).sum(); tc = T.g.mean() / (np.sqrt((dg ** 2).sum()) / len(T)); yy = T.drop_duplicates('t').set_index('t').y
    return dict(day_net=round(gm(r), 4), day_gross=round(gm(acct(T, days, 'g')), 4), DD=round(dd, 2), n=len(T), win=round(100 * (T.net > 0).mean(), 1), g_bp=round(1e4 * T.g.mean(), 2), net_bp=round(1e4 * T[col].mean(), 2), t_day=round(tc, 2), t_acct=round(r.mean() / r.std() * len(r) ** .5, 2), dep=round((T.w.groupby(T.t).sum().reindex(days, fill_value=0)).mean(), 4))
S5A = dict(Z=2, k=1., live=119, H=240, trend=False, wcap=1 / 3); S5B = dict(Z=3, k=.25, live=30, H=120, trend=True, wcap=None)
def byyear(T, days, q, col='net'):
    r = acct(T, days, col); y = q.drop_duplicates('t').set_index('t').y.reindex(days); return [round(gm(g), 4) for _, g in r.groupby(y)]

def run():
    q, Xs, days = load(); print('days', len(days))
    for nm, R in [('deep', S5A), ('spec', S5B)]:
        print('=====', nm)
        for lv in ['base', 'opt']:
            T = rule(q, Xs, level=lv, **R); print(lv, rep(T, days), byyear(T, days, q)); print('   x2', rep(T, days, 'netx2')['day_net']) if lv == 'base' else 0
            if lv == 'base': B = T; B.to_parquet(W + nm + '.parquet'); print('orders', T.Nord.iloc[0], 'days with fills', T.t.nunique(), 'max day weight', T.w.groupby(T.t).sum().max(), 'marketable at fill bar open', T.mkt.mean().round(3), 'fills in bar1', (T.a == 1).sum(), 'close exits', T.cl.sum(), 'ci', 1e4 * T.ci.mean(), 'co', 1e4 * T.co.mean(), 'median entry', T.a.median())
        for lv in ['base', 'opt']:
            for lab, kw in [('fill at limit only', dict(fillpx='limit')), ('order one bar later', dict(delay=1)), ('order 2 later', dict(delay=2)), ('market buy next bar', dict(mk1=True)), ('exit 1 bar later', dict(xlag=1)), ('exit 5 later', dict(xlag=5))]:
                T = rule(q, Xs, level=lv, **R, **kw); print(lv, lab, rep(T, days))
if __name__ == '__main__' and sys.argv[1] == 'run': run()

def proper(T, level):
    """resting limits are filled AT the limit; an order already marketable when it arrives (bar 1) is a market buy: bar open plus half-spread"""
    T = T.copy(); m = T.mkt.values & (T.a.values == 1); T['pi'] = np.where(m, T.pi, T.lim); T['ci'] = np.where(m, intra.side_cost(T.pi, T.adv, T.mc, T.a, 'market', level, EQ * T.w.values, True), T.ci); T['g'] = T.px / T.pi - 1; T['net'] = T.px * (1 - T.co) / (T.pi * (1 + T.ci)) - 1; T['netx2'] = T.px * (1 - 2 * T.co) / (T.pi * (1 + 2 * T.ci)) - 1; return T
def fcfs(T, K):
    """no resting orders: buy at market after the trade-through, first come first served, 1/K each, at most K a day"""
    T = T.sort_values(['t', 'a', 'z']); T = T[T.groupby('t').cumcount() < K].copy(); T['w'] = 1 / K; return T
def stress():
    q, Xs, days = load(); dt = pd.Series(q.drop_duplicates('t').set_index('t').d).reindex(days); rng = np.random.default_rng(7); Os = {y: np.load(W + f'O{y}.npy') for y in YR}; q['ix'] = q.groupby('y').cumcount()
    bf = {y: pd.DataFrame(Os[y]).bfill(axis=1).values for y in YR}                          # price at the next existing open
    print('o0 vs panel open >1%:', (abs(q.o0 / q.po - 1) > .01).mean(), 'among z<=-2:', (abs(q.o0 / q.po - 1)[q.z <= -2] > .01).mean())
    for nm, R in [('deep', S5A), ('spec', S5B)]:
        print('\n=====', nm)
        for lv in ['base', 'opt']:
            T = proper(rule(q, Xs, level=lv, **R), lv); P = T if lv == 'base' else P; print(lv, 'PROPER FILL', rep(T, days), byyear(T, days, q), 'x2', rep(T, days, 'netx2')['day_net'])
            T1 = proper(rule(q, Xs, level=lv, delay=0, xlag=1, **R), lv); print(lv, '  +exit one bar later', rep(T1, days)['day_net'])
            r = acct(T, days); fa = ((dt >= '2020-02-01') & (dt <= '2020-04-30')).values; top = r.sort_values(ascending=False).index; print('  exFebApr20', round(gm(r[~fa]), 4), 'ex2020', round(gm(r[(dt < '2020-01-01').values]), 4), 'exTop5d', round(gm(r.drop(top[:5])), 4), 'exTop10d', round(gm(r.drop(top[:10])), 4), 'exTop5/Bot5', round(gm(r.drop(top[:5]).drop(top[-5:])), 4))
            s = (T.net * T.w).groupby(T.tk).sum().sort_values(ascending=False); print('  exTop5stocks', round(gm(acct(T[~T.tk.isin(s.index[:5])], days)), 4), list(s.index[:5]), 'share of profit from top5 days', round(r[top[:5]].sum() / r.sum(), 2), [str(dt[x].date()) for x in top[:5]])
            bs = np.array([gm(r.values[(rng.integers(0, len(r), len(r) // 5 + 1)[:, None] + np.arange(5)).ravel()[:len(r)] % len(r)]) for _ in range(4000)]); print('  bootstrap day_net 5/50/95%', np.percentile(bs, [5, 50, 95]).round(4), 'P(<=0)', (bs <= 0).mean())
        T = P; G = {t: g for t, g in q[(q.pc >= 20) & np.isfinite(q.o0)].groupby('t')}; M = np.zeros((len(T), 40)); EW = np.zeros(len(T))
        for i, r in enumerate(T.itertuples()):
            g = G[r.t]; b = bf[r.y][g.ix.values]; x = b[:, r.b] / b[:, r.a if (r.mkt and r.a == 1) else min(r.a + 1, 389)] - 1; x = x[np.isfinite(x) & (g.tk.values != r.tk)]; EW[i] = x.mean(); M[i] = rng.choice(x, 40)
        ts = lambda v: v.mean() / (np.sqrt((pd.Series(v - v.mean()).groupby(T.t.values).sum() ** 2).sum()) / len(v))
        rd = np.array([gm(pd.Series((M[:, k] - T.ci.values - T.co.values) * T.w.values).groupby(T.t.values).sum().reindex(days, fill_value=0.)) for k in range(40)])
        print('  random eligible name, same time/hold: gross bp', round(1e4 * M.mean(), 2), 'EW pool', round(1e4 * EW.mean(), 2), '| rule', round(1e4 * T.g.mean(), 2), 'excess', round(1e4 * (T.g.values - EW).mean(), 2), 't', round(ts(T.g.values - EW), 2), '| random day_net mean', rd.mean().round(4), 'max', rd.max().round(4))
        dw = lambda v: round(1e4 * (v * T.w).sum() / T.w.sum(), 1); print('  per dollar: gross', dw(T.g), 'net', dw(T.net), 'excess', dw(T.g - EW))
        # scramble: everything after the entry bar replaced -> orders and entries must not move
        Z = {y: x.copy() for y, x in Xs.items()}
        for r in P.itertuples(): Z[r.y][r.cx, r.a + 1:, :4] *= np.exp(rng.normal(0, .05, (389 - r.a, 1)))
        A = rule(q, Xs, level='base', **R); B = rule(q, Z, level='base', **R); m = A.merge(B, on=['t', 'j'], how='outer', indicator=True); print('  scramble after entry: unmatched', (m._merge != 'both').sum(), 'entry changed', (m.a_x != m.a_y).sum(), (abs(m.pi_x / m.pi_y - 1) > 1e-6).sum(), 'exit changed', (abs(m.px_x / m.px_y - 1) > 1e-6).sum())
        print('  trades > +15%:', (T.g > .15).sum(), ' < -15%:', (T.g < -.15).sum()); print(T.sort_values('g').assign(d=T.d.dt.date)[['tk', 'd', 'gap', 'z', 'a', 'pi', 'px', 'g', 'w', 'o0', 'po', 'lim']].iloc[np.r_[-20:0, 0:6]].round(3).to_string())
        # bar-level sanity near the entry of every fill: the 3 closes before/after
        w = []
        for r in T.itertuples():
            x = Xs[r.y][r.cx]; c = pd.Series(x[:, 3]).ffill().values; w.append((c[r.a] / c[max(r.a - 1, 0)] - 1, x[r.a, 2] / min(x[r.a, 0], x[r.a, 3]) - 1, np.nanmin(x[r.a:min(r.a + 3, 390), 3]) / r.lim - 1))
        w = np.array(w); print('  entry-bar close move <-5%:', (w[:, 0] < -.05).sum(), 'lower wick >3%:', (w[:, 1] < -.03).sum(), 'fills whose next 3 closes never at/below limit', (w[:, 2] > 0).sum()); 
        for lv in ['base', 'opt']:
            T = rule(q, Xs, level=lv, mk1=True, **{**R, 'wcap': 1 / 3})
            for K in (1, 2, 3, 5): F = fcfs(T, K); print(lv, 'watch-and-buy, first come K', K, rep(F, days))
if __name__ == '__main__' and sys.argv[1] == 'stress': stress()

def ext2():
    """every pool stock-day (no gap filter): first bar 1..119 that trades through open - 1 ATR, market buy at the next existing open, sale at bar 240"""
    for y in YR:
        q = pd.read_parquet(W + f'q{y}.parquet'); D = lib.load(design=True) if y == 2015 else D; Y = intra.year(y, D); pool = np.where(Y.el & (Y.pc >= 20) & (((Y.mc >= 10e9) & (Y.adv >= 1e8)) | (Y.adv >= 1e9)))[0]; assert len(pool) == len(q); X = np.array(Y.X[pool]); pn = intra.pen((q.o0 - q.atr).values, q.adv.values, q.mc.values, 'base')
        lo = X[:, :, 2]; hit = lo[:, 1:120] <= (q.o0 - q.atr - pn).values[:, None]; e = np.where(hit.any(1), 1 + hit.argmax(1), -1); bo = pd.DataFrame(X[:, :, 0]).bfill(axis=1).values; mb = np.where(np.isfinite(X[:, :, 0]), np.arange(390), 390); mb = np.minimum.accumulate(mb[:, ::-1], 1)[:, ::-1]
        r = np.arange(len(q)); q['e'] = e; q['a'] = np.where(e > 0, mb[r, np.minimum(e + 1, 389)], 389); q['pi'] = bo[r, np.minimum(e + 1, 389)]; q['px'] = bo[r, 240]; q['b'] = np.minimum(mb[r, 240], 389); q[(e > 0) & (q.a < 240) & np.isfinite(q.px)].to_parquet(W + f'e{y}.parquet'); print(y, (e > 0).sum(), flush=True); del X, Y, bo, mb
def cost(T, w, level, order_in='market'):
    N = EQ * np.broadcast_to(w, len(T)); pl = ((T.gap.abs() >= .04) | (T.v5 / T.or5 >= 2)).values; T = T.copy(); T['w'] = w; T['ci'] = intra.side_cost(T.pi, T.adv, T.mc, T.a, order_in, level, N, pl); T['co'] = intra.side_cost(T.px, T.adv, T.mc, T.b, 'market', level, N, pl); T['g'] = T.px / T.pi - 1; T['net'] = T.px * (1 - T.co) / (T.pi * (1 + T.ci)) - 1; T['netx2'] = T.px * (1 - 2 * T.co) / (T.pi * (1 + 2 * T.ci)) - 1; return T
def more():
    q, Xs, days = load(); dt = pd.Series(q.drop_duplicates('t').set_index('t').d).reindex(days); P = rule(q, Xs, level='base', **S5A); h = P[P.d.dt.strftime('%m-%d').isin(['12-24', '07-03']) | ((P.d.dt.month == 11) & (P.d.dt.dayofweek == 4) & (P.d.dt.day >= 23))]; print('fills on half days', len(h), h.d.dt.date.astype(str).tolist())
    T = proper(rule(q, Xs, level='base', delay=1, **S5A).assign(a=lambda x: x.a - 1), 'base'); print('proper fill, order one bar later', rep(T, days)); r = acct(proper(P, 'base'), days); print('2015-17', round(gm(r[(dt < '2018').values]), 4), '2018-20', round(gm(r[(dt >= '2018').values]), 4))
    out = []
    for Z in (2, 2.5, 3):
        for k in (.75, 1., 1.25):
            for live in (59, 119, 179):
                for H in (180, 240, 300): T = proper(rule(q, Xs, Z, k, live, H, False, 1 / 3, 'base'), 'base') if live < H else None; out.append((Z, k, live, H, *([rep(T, days)[c] for c in ('day_net', 'n', 'net_bp', 't_acct')] if T is not None else [np.nan] * 4)))
    N = pd.DataFrame(out, columns=['Z', 'k', 'live', 'H', 'day_net', 'n', 'net_bp', 't']).dropna(); print('neighbourhood', len(N), 'cells: median', N.day_net.median(), 'min', N.day_net.min(), 'max', N.day_net.max(), 'share>0', (N.day_net > 0).mean()); [print(N.groupby(c).day_net.agg(['median', 'max']).round(4).T.to_string()) for c in ('Z', 'k', 'live', 'H')]
    A = pd.concat([pd.read_parquet(W + f'e{y}.parquet') for y in YR]); A = A[np.isfinite(A.z) & (A.gap > -.15)]; print('all pool names falling 1 ATR below the open by 11:29:', len(A)); A['g'] = A.px / A.pi - 1
    for lab, m in [('z<=-2', A.z <= -2), ('-2<z<=-1', (A.z > -2) & (A.z <= -1)), ('-1<z<=0', (A.z > -1) & (A.z <= 0)), ('0<z<=1', (A.z > 0) & (A.z <= 1)), ('z>1', A.z > 1)]: s = A[m]; dg = (s.g - s.g.mean()).groupby(s.t).sum(); print(f'  {lab:9s} n {len(s)} gross bp {1e4 * s.g.mean():.1f} day-t {s.g.mean() * len(s) / np.sqrt((dg ** 2).sum()):.2f}')
    for lab, m in [('z<=-2', A.z <= -2), ('z<=-1', A.z <= -1), ('any gap', A.z < 99)]:
        for K in (1, 2, 3, 5):
            for lv in ('base', 'opt'): F = cost(fcfs(A[m], K), 1 / K, lv); r = acct(F, days); top = r.sort_values(ascending=False).index[:5]; fa = ((dt >= '2020-02-01') & (dt <= '2020-04-30')).values; print(f'watch-and-buy {lab} K={K} {lv}', {k: float(v) for k, v in rep(F, days).items() if k in ('day_net', 'DD', 'n', 'net_bp', 't_acct', 'dep')}, 'x2', round(gm(acct(F, days, 'netx2')), 4), 'exTop5', round(gm(r.drop(top)), 4), 'exFebApr20', round(gm(r[~fa]), 4), [float(v) for v in byyear(F, days, q)])
if __name__ == '__main__' and sys.argv[1] == 'more': ext2() if not os.path.exists(W + 'e2020.parquet') else None; more()
