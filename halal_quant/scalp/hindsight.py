"""NOT a test of any rule: an upper bound. Runs whole parameter families on 2021-01..2026-03 AFTER the locked test and reports the best cell somebody could have picked with perfect hindsight. Nothing here may be used to choose a rule.
usage: hindsight.py scalps | gaps | swing | orb | leaders | lab"""
import sys; W_ = sys.argv[1]; sys.argv = [sys.argv[0], 'oosfix']
import itertools, numpy as np, pandas as pd, locked as K, lib, intra as I
def done(tag, R):
    R = pd.DataFrame(R); R.to_csv(f'{K.RES}/hindsight_{tag}.csv', index=False, float_format='%.5g')
    for l, g in R.groupby('level'): b = g.loc[g.day_net.idxmax()]; print(f"{tag} {l}: {len(g)} cells, net>0 {100 * (g.day_net > 0).mean():.0f}%, median {g.day_net.median():.4f}, best {b.day_net:.4f} [{b.params}] CAGR {b.CAGR:.1f}% DD {b.DD:.0f}%, cells >=0.16: {(g.day_net >= .16).sum()}, >=0.30: {(g.day_net >= .30).sum()}", flush=True)
if W_ == 'scalps':
    import passive_scalps as P; P.W = K.WK + 'ps'; P.YEARS = K.YRS; P.END = K.END; C = P.grid() + P.improve1() + P.improve2() + P.improve3(); X, *_ = P.run(C, 'hindsight', modes=('cash', 'recycle')); done('scalps', X.assign(level=X.level + '_' + X['mode'], params=X.id.str[:2] + ' ' + X.params))
if W_ == 'gaps':
    import open_vwap as V; V.WK = K.WK + 'ov_'; V.YRS = K.YRS; V.START, V.END = K.START, K.END; D = lib.load(); days = V.alldays(D); L = V.DELAY + V.R1 + V.R2; A = {}; G = V.grid_cells(); B = {}
    for y in K.YRS:
        X, F = V.prep(y, D); [A.setdefault((i, l), []).append(V.x5(X, F, p, l)) for i, (n, c, p) in enumerate(L) for l in ('base', 'opt')]
        for i, (s, n, p) in enumerate(G): b = V.one(X, F, s, p, 'base'); B.setdefault((i, 'base'), []).append(b); B.setdefault((i, 'opt'), []).append(V.one(X, F, s, p, 'opt') if p.get('passive') or p.get('k') or p.get('R') else b)
        del X
    R = [dict(params='S5 ' + n, level=lv, **V.book_w(pd.concat(A[i, lv]), p.get('K', 10), c, lv, 1., days)['s']) for i, (n, c, p) in enumerate(L) for lv in ('base', 'opt')] + [dict(params=f'{s[:2]} {n}', level=lv, **V.book(pd.concat(B[i, lv]), V.KS[s[:2]], 'cash', lv, 1., days)['s']) for i, (s, n, p) in enumerate(G) for lv in ('base', 'opt')]; done('gaps', R)
if W_ == 'swing':
    C, S = K.lab(); bad = (S.D['meta'].ticker.values == 'DWTI')[None]; nn = lambda a: np.where(bad, np.nan, a); w4 = nn(S.w4()); R = []
    def go(par, **kw):
        for lv in ('base', 'opt'): o = S.run(level=lv, **kw); r = o['r']; e = (1 + r).cumprod(); R.append(dict(params=par, level=lv, day_net=K.geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), trades=len(o['T']), inv=o['inv']))
    for r_, q in itertools.product((10, 20, 30), (0., .01, .02, .04)):
        s1 = nn(S.w1(R=r_)[0]); lim = S.D['l'] * (1 - q)
        for k, tg, h in itertools.product((2, 3, 5), (1.0175, 1.03, 1.06), (5, 10, 20)): go(f'W1 R={r_} q={q} K={k} tgt={tg} hold={h}', s1=s1, lim=lim, K=k, tgt=tg, hold1=h)
        for k, cp in ((3, 2), (4, 3), (5, 3), (5, 5)): go(f'STACK R={r_} q={q} K={k} cap2={cp}', s1=s1, lim=lim, s2=w4, K=k, tgt=1.03, hold1=10, hold2=10, cap2=cp, entry2=1, cancel=True)
    for v, gt, k, h in itertools.product((.6, .8), (True, False), (2, 3, 5, 8), (5, 10, 20)): go(f'W4 vol={v} gate={gt} K={k} hold={h}', s2=nn(S.w4(v, gt)), K=k, entry2=0, hold2=h)
    done('swing', R)
if W_ == 'orb':
    import check_published_daytrade as B; B.W = K.WK + 'pub'; B.YEARS = K.YRS; B.DRY = True; P, X, days = B.load(); days = np.sort(days); R = []
    for kd, fl, k in itertools.product(('D1', 'D1X'), (1, 2, 5), (3, 5, 20)):
        sel = B.pick(P, kd, fl, k)
        for en, st in itertools.product(('buystop', 'confirm', 'open'), ('none', 'atr10', 'atr50', 'orlow')):
            T = B.trades(P, X, sel, en, st); b = B.summ(T, k, days, 'stop' if en == 'buystop' else 'market', '', quiet=True, lv=('base', 'opt')); [R.append(dict(params=f'{kd} rv>={fl} K={k} {en} stop={st}', level=l, **b[l]['s'])) for l in b]
    done('orb', R)
if W_ == 'leaders':
    import swing as SW; D = lib.load(); c = D['c']; atr = lib.rank(D['atr'] / c, D['elig']); s50 = lib.sma(c, 50); R = []
    for n, tr_, v in itertools.product((21, 63, 126, 252), (True, False), (True, False)):
        m = lib.ret(c, n); m = np.where((~np.isnan(m)) & ((c > s50) | (not tr_)) & ((atr >= .5) | (not v)) & (D['meta'].ticker.values != 'DWTI'), m, np.nan)
        for k, h in itertools.product((1, 2, 3, 5), (5, 10, 20, 40)):
            for lv in ('base', 'opt'): b = SW.run(D, m, K=k, hold=h, level=lv, start=K.START, end=K.END); r = b['r']; e = (1 + r).cumprod(); R.append(dict(params=f'top mom{n} above50={tr_} volatile={v} K={k} hold={h}', level=lv, day_net=K.geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), trades=len(b['tr'])))
    done('leaders', R)
if W_ == 'lab':
    import engine; D = lib.load(); c, h, l, pc = D['c'], D['h'], D['l'], D['pc']; tr = np.fmax(h, pc) - np.fmin(l, pc); a = lambda n: pd.DataFrame(tr).rolling(n, min_periods=n).mean().values; q = lib.lag(a(10) / a(50)); hh = lambda n: lib.lag(lib.rmax(h, n)); R = []
    for x, n, t in itertools.product((.5, .6, .7, .8), (10, 20), (2., 3., 4.)):
        s = np.where((q < x) & (c > hh(n)), -q, np.nan); o = engine.Book(D).run(s, [dict(trail=t)], K=5, park=False, start=K.START, end=K.END); b = o.stats(); g = o.tr.p_out / o.tr.p_in - 1; R.append(dict(params=f'ATR10/50<{x} {n}d high trail {t}', level='base', day_net=b['net_day_geo'], CAGR=b['CAGR'], DD=b['maxDD'], trades=len(g), avg_pct=100 * g.mean(), win=b['win'], expo=b['expo']))
    done('lab', R); print(pd.DataFrame(R).round(3).to_string(index=False))
