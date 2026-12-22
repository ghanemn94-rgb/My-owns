"""One harness for the frozen scalp/swing rules. It calls the exact frozen code and only changes the period.
usage: locked.py design|dry|oos|oosfix  RULE...      RULE in STACK F12 S1 W1 W1_K3_T3 W4 S5 ORB ORBX W7      then: locked.py design|dry|oos table
design: design panel, 2015-2020 (must reproduce the design numbers).  dry: FULL panel, still 2015-2020 only (proves the row mapping before the lock is opened).
oos: FULL panel, 2021-01-01 .. 2026-03-31 (last minute bar we have), $50,000 flat start. Refuses to run without FROZEN_INTRADAY.json. Every oos run is appended to results/scalp/oos_log.csv.
oosfix: the same, without three leveraged funds that were mislabelled as halal companies (data error found after the first run; both results are reported)."""
import os, sys, json, time; HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [ROOT, HERE]
import numpy as np, pandas as pd, lib, intra as I
MODE = sys.argv[1]; OOS = MODE in ('oos', 'oosfix'); FUNDS = ('GUSH', 'CWEB', 'DWTI')      # leveraged funds that the SEC ticker table links to unrelated companies; found AFTER the first oos run
YRS = range(2021, 2027) if OOS else range(2015, 2021); START, END = ('2021-01-01', '2026-03-31') if OOS else ('2015-01-01', '2020-12-31'); WK = f'{lib.ROOT}/work/lock_{MODE}_'; RES = f'{ROOT}/results/scalp'
if OOS and not os.path.exists(f'{ROOT}/FROZEN_INTRADAY.json'): raise SystemExit('locked: commit FROZEN_INTRADAY.json first')
_load = lib.load; 
def _ld(design=True, **k):
    D = _load(design=MODE == 'design', **k)
    if MODE == 'oosfix': b = np.isin(D['meta'].ticker.values, FUNDS); [D[q].__setitem__((slice(None), b), False) for q in ('elig', 'halal', 'liq')]
    return D
lib.load = _ld; LV = [('base', 'base', 1.), ('opt', 'opt', 1.), ('base_x2', 'base', 2.)]; geo = lambda r: 100 * np.expm1(np.log1p(r).mean())
def out(rule, lv, r, G, w=None, inv=np.nan, **x):
    """r daily net return of the whole account; G trades with t (entry row), gross, net, ticker, w (share of equity)"""
    r = pd.Series(np.asarray(r, float), pd.DatetimeIndex(r.index), name='r'); e = (1 + r).cumprod(); g = G.gross.values; mu = g.mean(); c = pd.Series(g - mu).groupby(np.asarray(G.t)).sum(); y = r.index.year; cov = (r.index >= '2020-02-01') & (r.index <= '2020-04-30')
    q = dict(mode=MODE, rule=rule, level=lv, day_net=geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5, days=len(r), trades=len(G), win=100 * (G.net > 0).mean(), gross_bp=1e4 * mu, net_bp=1e4 * G.net.mean(), t=mu / (np.sqrt((c ** 2).sum()) / len(g)), invested=inv, ex5days=geo(r.drop(r.nlargest(5).index)), exFA20=geo(r[~cov]), final=5e4 * e.iloc[-1], **{f'y{k}': geo(v) for k, v in r.groupby(y)}, **({'p1_21_23': geo(r[y <= 2023]), 'p2_24_26': geo(r[y >= 2024])} if OOS else {}), **x)
    r.to_frame().to_parquet(f'{WK}r_{rule}_{lv}.parquet'); G.to_parquet(f'{WK}g_{rule}_{lv}.parquet'); pd.DataFrame([q]).to_csv(f'{WK}q_{rule}_{lv}.csv', index=False)
    if OOS: L = f'{RES}/oos_log.csv'; pd.DataFrame([dict(run=time.strftime('%F %T'), mode=MODE, rule=rule, level=lv, day_net=q['day_net'], CAGR=q['CAGR'], DD=q['DD'], trades=q['trades'])]).to_csv(L, mode='a', header=not os.path.exists(L), index=False)
    print({k: round(v, 4) if isinstance(v, float) else v for k, v in q.items()}, flush=True)
# ---------------------------------------------------------------- swing rules on the limit-order book (STACK = primary)
_L = {}
def lab():
    import check_swing_reversion as C
    if not _L:
        C.W = WK + 'sr_'; C.YRS = range(2020, 2027) if OOS else range(2015, 2021)                      # 2020 only warms the 63-day ATR up
        if not os.path.exists(f'{C.W}{C.YRS[-1]}.npz'): C.build()
        S = C.Lab('tight'); d = S.D['dates']; S.t0 = d.searchsorted(pd.Timestamp(START)); S.t1 = d.searchsorted(pd.Timestamp(END), side='right'); S.days = d[S.t0:S.t1]; _L.update(C=C, S=S)
    return _L['C'], _L['S']
def kw_of(n):
    C, S = lab(); kw = C.RULES[n](S); tk = S.D['meta'].ticker.values
    if 'lim' in kw: kw['lim'] = S.D['l'] * .98
    return {k: np.where((tk == 'DWTI')[None], np.nan, v) if k in ('s1', 's2') else v for k, v in kw.items()}
def swing(n):
    C, S = lab(); kw = kw_of(n)
    for nm, lv, mu in LV:
        o = S.run(level=lv, mult=mu, **kw); T = o['T'].rename(columns={'t_in': 't'}); T['usd'] = T.net * T.w; x = {}
        if nm == 'base':
            f = lambda j: geo(S.run(**{k: np.where(np.isin(np.arange(S.D['c'].shape[1]), j)[None], np.nan, v) if k in ('s1', 's2') else v for k, v in kw.items()})['r']); x = dict(ex5stocks=f(T.groupby('j').usd.sum().nlargest(5).index.astype(int)), book1=T[T.bk == 1].usd.sum(), book2=T[T.bk == 2].usd.sum(), n1=int((T.bk == 1).sum()), n2=int((T.bk == 2).sum()), fill=o['fill'])
        out(n, nm, o['r'], T, inv=o['inv'], **x)
def pieces3(F, D):
    """the three order builders of F.BEST, same calls as F.pieces() (which also builds pieces the frozen stack does not use)"""
    Z = F.prep(D); ZX = F.w6_trig(D); up = (Z['c'] > Z['s50']) & (F.rk(Z['atrp'], Z['e']) >= .5); gd = (Z['gap'] >= .05) & (Z['rv'] >= 2) & (Z['dopen'] > 0) & (Z['loc'] >= .5); P = {}
    for k, fn in {'W6h20_5%': lambda: F.w6_cell(D, ZX, 'none', 'breadth>50%', .05, 0, risk=.01, wmax=.34, hold=20), 'GAP20': lambda: F.eod(D, Z, gd, Z['gap'] / Z['atrp'], 5, hold=20, exit_close=True), 'LEAD20': lambda: F.eod(D, Z, up, Z['m126'], 5, hold=20, exit_close=True)}.items(): F._COL = []; fn(); P[k] = F._COL[0]; F._COL = None
    return P
def F12():
    import swing_leaders_and_free as F
    F.WK = WK + 'slf_'; F.YRS = YRS; D = lib.load(); P = pieces3(F, D); cp = [c for _, c in F.BEST]; st = str(max(D['dates'][D['dates'] >= START][0], pd.Timestamp('2015-01-02')).date())
    for nm, lv, mu in LV:
        Q = pd.concat([P[k](lv).assign(rid=i) for i, (k, _) in enumerate(F.BEST)]); Q = Q.assign(c_in=Q.c_in * mu, c1=Q.c1 * mu, c2=Q.c2 * mu); Q = Q[Q.t_in < D['dates'].searchsorted(pd.Timestamp(END), side='right')]; B = F.mbook(D, Q, capx=cp, start=st, end=END); G = B['G'].rename(columns={'t_in': 't'}); G['w'] = G['size']; G['usd'] = G.w * G.net; x = {}
        if nm == 'base': top = G.groupby('j').usd.sum().nlargest(5).index; x = dict(ex5stocks=geo(F.mbook(D, Q[~Q.j.isin(top)], capx=cp, start=st, end=END)['r']), **{f'usd_{k[0]}': G[G.rid == i].usd.sum() for i, k in enumerate(F.BEST)})
        out('F12', nm, B['r'], G.drop(columns=['in']), inv=B['s']['deployment'], **x)
# ---------------------------------------------------------------- same-day rules
def S1():
    import passive_scalps as P
    P.W = WK + 'ps'; P.YEARS = YRS; P.END = END; X, K, dates, days = P.run([(P.S1, P.BEST)], 'locked', keep=True, modes=('cash',)); print(X[['level', 'day_net', 'day_net_volcap', 'deployment', 'fill_rate']]); d = dates[days]; cap = X.set_index('level').day_net_volcap
    for nm, lv, mu in LV:
        G = K[(0, lv)][0].copy(); G['net'] = G.po * (1 - mu * G.c_out) / (G.pi * (1 + mu * G.c_in)) - 1; r = lambda g, c='net': pd.Series((g.groupby('t')[c].sum() / 2).reindex(days, fill_value=0.).values, d); L = np.full(len(G), np.nan)
        for y in YRS: m = (pd.DatetimeIndex(G.d).year == y); c = np.load(f'{P.W}/x{y}.npy', mmap_mode='r')[G.row.values[m], :30, 3]; ix = pd.read_parquet(f'{P.W}/i{y}.parquet').atr.values[G.row.values[m]]; L[m] = pd.DataFrame(c.T).ffill().values[-1] - ix
        G['lim_px'] = L; G['w'] = .5; G['usd'] = G.w * G.net; G['strict'] = G.po * (1 - mu * G.c_out) / (np.maximum(G.pi, L) * (1 + mu * G.c_in)) - 1; x = {}
        if nm == 'base': x = dict(ex5stocks=geo(r(G[~G.ticker.isin(G.groupby('ticker').usd.sum().nlargest(5).index)])))
        out('S1', nm, r(G), G.drop(columns=['d']), inv=len(G) / len(days) / 2, strict_fill=geo(r(G, 'strict')), volcap1pct=cap[dict(base='base', opt='opt', base_x2='basex2')[nm]], **x)
def S5():
    import open_vwap as V
    V.WK = WK + 'ov_'; V.YRS = YRS; V.START, V.END = START, END; D = lib.load(); days = V.alldays(D); A = {'base': [], 'opt': []}; p = dict(V.BEST, fm=1)      # fm=1: a resting order never fills better than its own limit
    for y in YRS: X, F = V.prep(y, D); [A[l].append(V.x5(X, F, p, l)) for l in A]; del X
    for nm, lv, mu in LV: b = V.book_w(pd.concat(A[lv]), 10, 1 / 3, lv, mu, days); G = b['G']; G['ticker'] = D['meta'].ticker.values[G.j.values.astype(int)]; out('S5', nm, pd.Series(b['r'].values, D['dates'][days]), G[['t', 'j', 'ticker', 'm_in', 'm_out', 'p_in', 'p_out', 'gross', 'net', 'w']], inv=b['s']['deployment'])
_B = {}
def orb(n):
    import check_published_daytrade as B
    B.W = WK + 'pub'; os.makedirs(B.W, exist_ok=True); B.YEARS = YRS; B.DRY = True
    if not os.path.exists(f'{B.W}/chkpub_X_{YRS[-1]}.npy'): B.prep()
    P, X, days = B.load(); days = np.sort(days); dt = lib.load()['dates'][days]; k, stop, K = dict(ORB=('D1', 'atr10', 20), ORBX=('D1X', 'none', 5))[n]; T = B.trades(P, X, B.pick(P, k, 1, K), 'buystop', stop); b = B.summ(T, K, days, 'stop', n)
    for nm, lv, mu in LV: G = b[lv if mu == 1 else 'basex2']['G']; out(n, nm, pd.Series(b[lv if mu == 1 else 'basex2']['r'].values, dt), G[['t', 'tk', 'm_in', 'm_out', 'p_in', 'p_out', 'gross', 'net']].rename(columns={'tk': 'ticker'}), inv=len(G) / K / len(days))
def W7(seeds=(0, 1, 2, 3), H=5, N=2):
    """walk-forward random forest: each year is predicted by a model trained on the 3 years before it. Average of the four seeds' accounts, each reported."""
    import ml, swing as W
    ml.TEST = YRS if OOS else range(2017, 2021); D = lib.load(); c = pd.DataFrame(D['c']).ffill(limit=5).values; o = D['o']; dt = D['dates']; e = dt.searchsorted(pd.Timestamp(END), side='right'); T, J = c.shape; U = D['elig'] & ml.AB(D['adv'], D['mc']) & (D['raw_c'] >= 20); U[:242] = False; U[e:] = False; t, j = np.where(U); days = np.where(np.isin(dt.year, list(ml.TEST)) & (dt <= END))[0]
    q = pd.DataFrame({f'b{m}': c[t, j] / c[t - m, j] - 1 for m in ml.LAGS}); fe = list(q); y = np.full(len(t), np.nan); a = t + 1 + H < e; y[a] = o[t[a] + 1 + H, j[a]] / o[t[a] + 1, j[a]] - 1; lab_ = (pd.Series(y) - pd.Series(y).groupby(t).transform('median')).values; q['t'] = t; q['j'] = j; R = {k[0]: [] for k in LV}; TR = {k[0]: [] for k in LV}
    for sd in seeds:
        p = ml.wf(q, fe, lab_, 'forest', D, purge=H + 1, seed=sd); v = np.isfinite(p); S = np.full((T, J), np.nan); S[t[v], j[v]] = p[v]; M = np.full((T, J), np.nan); rec = []
        for s in range(days[0] - 1, days[-1]):
            x = S[s].copy(); [x.__setitem__(z, np.nan) for z in rec[-H:]]; k = np.where(np.isfinite(x))[0]; k = k[np.argsort(-x[k])][:N]; rec.append(k); M[s, k] = x[k]
        for nm, lv, mu in LV: b = W.run(D, M, K=N * H, hold=H, level=lv, mult=mu, start=str(dt[days[0]].date()), end=END); R[nm].append(pd.Series(b['r'].values, dt[days])); G = b['tr'].rename(columns={'t_in': 't'}); G['gross'] = G.p_out / G.p_in - 1; TR[nm].append(G.assign(seed=sd))
        print('seed', sd, {k: round(geo(R[k][-1]), 4) for k in R}, flush=True)
    for nm in R: G = pd.concat(TR[nm]); G['ticker'] = D['meta'].ticker.values[G.j.values.astype(int)]; out('W7', nm, sum(R[nm]) / len(seeds), G, **{f'seed{s}': geo(x) for s, x in zip(seeds, R[nm])})
def table():
    import glob
    q = pd.concat([pd.read_csv(f) for f in glob.glob(f'{WK}q_*.csv')], ignore_index=True); order = ['STACK', 'F12', 'S1', 'W1', 'W1_K3_T3', 'W4', 'S5', 'ORB', 'ORBX', 'W7']; q['o'] = q.rule.map(order.index); q = q.sort_values(['o', 'level']).drop(columns='o')
    D = lib.load(); d = D['dates']; m = (d >= START) & (d <= END); el = np.vstack([np.zeros((1, D['c'].shape[1]), bool), D['elig'][:-1]]); u = pd.Series(np.nanmean(np.where(el[1:], D['c'][1:] / D['pc'][1:] - 1, np.nan), axis=1), d[1:]); B = []
    for n, r in [(k, D[k].pct_change(fill_method=None)) for k in ('SPY', 'SPUS', 'QQQ')] + [('HALAL_EQUAL_WEIGHT', u)]:
        r = pd.Series(np.asarray(r), d if len(r) == len(d) else d[1:]).loc[START:END].dropna(); e = (1 + r).cumprod(); y = r.index.year; B.append(dict(mode=MODE, rule=n, level='gross', day_net=geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5, days=len(r), final=5e4 * e.iloc[-1], **{f'y{k}': geo(v) for k, v in r.groupby(y)}, **({'p1_21_23': geo(r[y <= 2023]), 'p2_24_26': geo(r[y >= 2024])} if OOS else {})))
    q = pd.concat([q, pd.DataFrame(B)], ignore_index=True); q.round(5).to_csv(f'{RES}/locked_{MODE}.csv', index=False); pd.set_option('display.width', 320, 'display.max_columns', 60, 'display.max_rows', 99); c = ['rule', 'level', 'day_net', 'CAGR', 'DD', 'sharpe', 'days', 'trades', 'win', 'gross_bp', 'net_bp', 't', 'invested', 'ex5days', 'ex5stocks'] + [k for k in q if k[0] == 'y' or k[:2] in ('p1', 'p2')]; print(q[c].round(3).to_string(index=False))
if __name__ == '__main__':
    for n in sys.argv[2:]:
        t0 = time.time(); {'F12': F12, 'S1': S1, 'S5': S5, 'W7': W7, 'table': table}.get(n, (lambda: orb(n)) if n[:3] == 'ORB' else (lambda: swing(n)))(); print(n, round(time.time() - t0), 's', flush=True)
