"""How the shares of alloc2.py were found: fixed shares, shares that change with the market, learned shares.   Every variant is a row of results/hybrid2/alloc2.csv (family, name, month, month at double cost, geometric month, drawdown, Sharpe, share of months >= 10%, trades per era); python3 alloc2.py loeo = two eras choose, the third one scores
python3 alloc2_study.py make ERA     small panel with the traded names only (work/hyb2/alloc2/study_<era>.pkl; nineties, old, design are needed for the rest)
python3 alloc2_study.py check        runs a few logged variants of every family again and compares them with the csv
fixed(core, swing, burst, scalp)     weights that never change
state(name, no, yes)                 (core, swing, burst) on days when the state was off / on at the close before. States: trend (SPY over its 200-day mean), vol high (20-day volatility of the average stock over its 2-year median), vol above 15%, breadth (more than half of the names over their 50-day mean),
                                     correlation high, dispersion high (against 2-year medians), night / core / swing / burst won 126 d (the style made money in the last half year), night rich 63 d
learned(eta, half)                   every month each of 80 fixed mixes counts by exp(eta x its log wealth so far: earlier eras and own past), with forgetting (half-life in days)
Result     525 fixed mixes lie on a plateau (every ceiling between .2 and .5 gives nearly the same month); neither states nor learned weights beat fixed shares by more than noise in the era that was left out: numbers in the docstring of alloc2.py"""
import os, sys, pickle; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, account2 as A2; W = f'{B.OUT}/alloc2'; ER = B.OPEN; O = ('scalp', 'burst', 'swing', 'core', 'night'); C = {}; _i = B.A.Cost.__init__
def _keep(s, D, level='base', mult=1.): _i(s, D, level, mult); s.h = D.setdefault('_hc_' + level, {})                  # half-spread of a stock-day: the same in every run
def make(e):
    import alloc2 as L; D = B.load(e); S = L.strict(D); T = {n: x.copy() for n, x in L.sleeves(D).items()}; J = np.unique(np.concatenate([x.j.values.astype(int) for x in T.values() if len(x)])); pos = np.full(len(D['meta']), -1); pos[J] = np.arange(len(J)); g = lambda k: np.asarray(D[k])[:, J]; M = {k: np.array(g(k), 'f8') for k in 'o c p0935 raw_c adv mc'.split()}; M.update(_vol=pd.DataFrame(np.log(g('c') / g('pc'))).rolling(20, min_periods=10).std().values, dates=D['dates'], lastidx=np.asarray(D['lastidx'])[J], era=e, tick_floor=D.get('tick_floor'))
    for x in T.values(): x['j'] = pos[x.j.values.astype(int)] if len(x) else x.j
    a = np.asarray; el = a(S['elig']) & (np.nan_to_num(a(D['adv'])) >= 2e7); r = np.clip(a(D['c'], 'f4') / a(D['pc'], 'f4') - 1, -.3, .3); ff = pd.DataFrame(a(D['c'], 'f4')).ffill(limit=5); s50 = (ff / ff.rolling(50, min_periods=30).mean()).values; sd = pd.DataFrame(r).rolling(60, min_periods=40).std().values; m = lambda f, x: np.array([f(x[t][el[t]]) if el[t].any() else np.nan for t in range(len(el))]); br = m(lambda v: np.mean(v[np.isfinite(v)] > 1) if np.isfinite(v).any() else np.nan, s50)
    M['state'] = pd.DataFrame(dict(mkt=m(np.nanmean, r), breadth=br, avgvol=m(np.nanmean, sd), disp=m(np.nanstd, r), spy=D['SPY'].astype(float).ffill().values), D['dates']); os.makedirs(W, exist_ok=True); pickle.dump((M, T), open(f'{W}/study_{e}.pkl', 'wb')); print(e, len(J), 'names', {n: len(x) for n, x in T.items()})
def data(e):
    if e not in C: C[e] = pickle.load(open(f'{W}/study_{e}.pkl', 'rb')); B.A.Cost.__init__ = _keep
    return C[e]
def go(e, w, mult=1., cap=.5, **k):
    D, T = data(e); w = w(e) if callable(w) else w; w = pd.DataFrame(w, index=D['dates']) if isinstance(w, dict) else w; L = [n for n in O if len(T[n])]; return A2.run(D, {n: T[n] for n in L}, w[L], mult=mult, cap=cap, **{**dict(reserve=0., topup=('core',), band=.1), **k})
def fixed(core, swing, burst, scalp=.5): return dict(scalp=scalp, burst=burst, swing=swing, core=core, night=1.)
def paper(e, n): D, T = data(e); return np.log1p(A2.run(D, {n: T[n]}, pd.DataFrame({n: 1.}, index=D['dates']), start=D['dates'][1], end=D['dates'][-1], cap=.5)['r']) if len(T[n]) else pd.Series(0., D['dates'][1:])
def states(e):
    """known at the close of the day before"""
    s = data(e)[0]['state']; d = s.index; o = {}; v = s.mkt.rolling(20).std(); med = lambda x: x > x.rolling(504, min_periods=120).median(); o['trend'] = s.spy > s.spy.rolling(200, min_periods=150).mean(); o['vol high'] = med(v); o['vol above 15%'] = v * 252 ** .5 > .15; o['breadth'] = s.breadth > .5; o['correlation high'] = med(s.mkt.rolling(63, min_periods=40).var() / s.avgvol ** 2); o['dispersion high'] = med(s.disp.rolling(20).mean())
    for n in ('night', 'core', 'swing', 'burst'): w = paper(e, n).reindex(d).fillna(0.); o[f'{n} won 126 d'] = w.rolling(126, min_periods=60).sum() > 0; o.update({'night rich 63 d': med(w.rolling(63, min_periods=40).mean())} if n == 'night' else {})
    return {k: x.shift(1).fillna(False).astype(bool).values for k, x in o.items()}
_ST = {}
def state(name, no, yes):
    def f(e): _ST.setdefault(e, None); _ST[e] = _ST[e] or states(e); g = _ST[e][name][:, None]; w = pd.DataFrame(np.where(g, np.array(yes)[None], np.array(no)[None]), data(e)[0]['dates'], ['core', 'swing', 'burst']); return w.assign(scalp=.5, night=1.)
    return f
MIX = [(c, s, b) for c in (0., .2, .4, .6) for s in (0., .2, .4, .6) for b in (0., .25, .5, 1.)]
def wealth():
    """daily log returns of the 80 mixes in every era, from the first day on which all styles can trade"""
    f = f'{W}/study_mix.pkl'
    if not os.path.exists(f): pickle.dump({e: pd.DataFrame({i: np.log1p(go(e, fixed(*m), start=data(e)[0]['dates'][260 if e != 'nineties' else 200], end=data(e)[0]['dates'][-1])['r']) for i, m in enumerate(MIX)}) for e in ER}, open(f, 'wb'))
    return pickle.load(open(f, 'rb'))
def learned(eta, half=None, prior=True):
    def f(e):
        L = wealth(); d = data(e)[0]['dates']; H = [L[q] for q in dict(nineties=[], old=['nineties'], design=['nineties', 'old'])[e] if prior] + [L[e]]; H = pd.concat([h[h.index < H[k + 1].index[0]] if k + 1 < len(H) else h for k, h in enumerate(H)]); g = .5 ** (1 / half) if half else 1.; c = H.values.copy(); V = np.array(MIX); out = np.empty((len(d), 3)); last = None
        for t in range(1, len(c)): c[t] += g * c[t - 1]
        for i, t in enumerate(d):
            if t.month != last: last = t.month; k = H.index.searchsorted(t); x = eta * (c[k - 1] if k else np.zeros(len(V))); x = np.exp(x - x.max()); w = x @ V / x.sum()                    # rows before t only
            out[i] = w
        return pd.DataFrame(out, d, ['core', 'swing', 'burst']).assign(scalp=.5, night=1.)
    return f
def check():
    R = pd.read_csv(f'{B.RES}/alloc2.csv').drop_duplicates(['family', 'name'], keep='last').set_index(['family', 'name']); a = 'fixed shares grid 2'; b = 'shares by market state'; z = ' (core, swing, burst)'
    for k, w in {(a, 'core 0.2 swing s1 0.4 burst 0.25 scalp 0.5'): fixed(.2, .4, .25), (a, 'core 0 swing s1 0.4 burst 0.75 scalp 1.0'): fixed(0., .4, .75, 1.), (b, f'dispersion high: no (0.4, 0.4, 0.25) yes (0.0, 0.4, 0.75){z}'): state('dispersion high', (.4, .4, .25), (0., .4, .75)), (b, f'breadth: no (0.4, 0.2, 0.25) yes (0.0, 0.4, 0.75){z}'): state('breadth', (.4, .2, .25), (0., .4, .75)), (b, f'burst won 126 d: no (0.0, 0.4, 0.75) yes (0.2, 0.4, 0.25){z}'): state('burst won 126 d', (0., .4, .75), (.2, .4, .25)), ('learned', 'learned eta 1000.0 half-life None'): learned(1e3), ('learned', 'learned eta 2.0 half-life 126'): learned(2., 126)}.items():
        for e in ER:
            m = [go(e, w, q)['s']['month'] for q in (1., 2.)]; r = R.loc[k]; ok = max(abs(m[0] - r[f'{e}_month']), abs(m[1] - r[f'{e}_month_x2'])) < .015; print('same' if ok else 'DIFFERENT', k, e, m, r[f'{e}_month'], r[f'{e}_month_x2'], flush=True)
if __name__ == '__main__': make(sys.argv[2]) if sys.argv[1] == 'make' else check()
