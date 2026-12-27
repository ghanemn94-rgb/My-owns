"""Panels of the hybrid.   import panel as P; D = P.load('old' | 'design')      (locked: 'oos' 2021-01..2026-03, 'fresh' 2026-04..2026-12, 'nineties' 1997..2002; they refuse to load without FROZEN_HYBRID.json)
old     2003-01..2013-09, scored 2005-01..2013-09 (business screen only, repaired panel small_old2)
design  2013-10..2020-12, scored 2015-01..2020-12 (full halal screen)
Keys: see deep/kit.py, plus p1030 p1200 p1530 in every era. Row t = known after the close of t; clock prices of row t are known at that clock time. python3 panel.py clocks design|oos  adds the three clock prices to the 2013+ panels"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import pickle, numpy as np, pandas as pd, two as X; K = X.K; S = K.S; FROZEN = os.path.join(os.path.dirname(HERE), 'FROZEN_HYBRID.json')
DIR = dict(old='small_old2', design='small_design', oos='small_oos', fresh='small_fresh', nineties='small_90s'); LOCKED = ('oos', 'fresh', 'nineties'); EXTRA = ['p1030', 'p1200', 'p1530', 'fill1550']; _C = {}
X.WIN.update(oos=('2021-01-01', '2026-03-31'), fresh=('2026-04-01', '2026-12-24'), nineties=('1998-01-01', '2002-12-31'))
PX = 'o h l c pc p0935 p1000 p1030 p1200 p1530 p1550 fill1550 pre_c post_c ah30_c'.split()
ANN = dict(old=f'{S}/work/deep_filings_earnings_old/ann.parquet', design=f'{S}/work/deep_filings_earnings/ann.parquet', oos=f'{S}/work/deep_filings_earnings_oos/ann.parquet', fresh=f'{S}/small_fresh/ann.parquet')
BAD = dict(oos=dict(E='2013', ECO='2013', SAFE='2013', TASK='2026-03-20'))              # E = Eni filed under E-Smart, ECO = Okeanis under Authentic Holdings, SAFE = Safehold prices under SKYX, TASK = special dividend of 2026-03-26 adjusted twice
def load(era, raw=False):
    if era in _C and not raw: return _C[era]
    if era in LOCKED and not os.path.exists(FROZEN) and not os.environ.get('HYBRID_BUILD'): raise SystemExit(f'{era} is locked until FROZEN_HYBRID.json exists')
    p = f'{S}/{DIR[era]}'; s = pickle.load(open(f'{p}/small.pkl', 'rb')); n = int(s['dates'].searchsorted(pd.Timestamp(X.WIN[era][1]), 'right')); n = len(s['dates']) if era in ('old', 'design') else n
    D = {k: np.load(f'{p}/{k}.npy', mmap_mode='r')[:n] for k in K.KEYS + K.BOOL + EXTRA if os.path.exists(f'{p}/{k}.npy')}; D.update(s); D['dates'] = s['dates'][:n]; D['lastidx'] = np.where(np.asarray(s['lastidx']) >= n, n + 1, s['lastidx'])
    for k in ('SPY', 'SPUS', 'QQQ'): D[k] = s[k].iloc[:n]
    D['era'] = era; D['ann'] = ANN.get(era); D['src'] = p; q = f'{S}/hyb_panel/{era}'
    if os.path.exists(f'{q}/done') and not raw: D.update({f[:-4]: np.load(f'{q}/{f}', mmap_mode='r')[:n] for f in os.listdir(q) if f.endswith('.npy')}); D['src'] = q
    if raw: return D
    for n, day in BAD.get(era, {}).items():                                              # wrong company or broken adjustment found in the data check before the freeze: never eligible from that day on
        for k in ('elig', 'liq'): D[k] = np.array(D[k]); D[k][D['dates'] >= day, np.asarray(D['meta'].ticker == n)] = False
    _C[era] = X._C[era, False] = D; return D
def repair(era):
    """writes S/hyb_panel/<era>: every price column after the bad-print and false-split repairs of two_winners.ctx, so that all sleeves and the account see one and the same price history whatever is called first"""
    import inspect, two_winners as G; D = load(era, raw=True); a = "F['spy'] ="; src = inspect.getsource(G.ctx); assert src.count(a) == 1; g = dict(G.__dict__); exec(src.replace(a, "D['_P'] = P; F['spy'] ="), g); C0 = {k: D[k] for k in PX if k in D}; F = g['ctx'](D); P, ix = D['_P'], F['ix']; q = f'{S}/hyb_panel/{era}'; os.makedirs(q, exist_ok=True); f = pd.DataFrame(P['p1550'] / np.asarray(C0['p1550'][:, ix], float)).bfill().ffill().fillna(1.).values; n = 0
    for k, m in C0.items():
        z = np.array(m); new = F[k] if k in 'ohlc' else P[k] if k in P else f * np.asarray(m[:, ix], float)
        if k == 'pc': new = np.vstack([np.full(len(ix), np.nan), F['ff'][:-1]])
        old = np.asarray(m[:, ix], float); ch = np.isfinite(new) & ~(np.abs(new / old - 1) < 1e-6); n += int(ch.sum()); z[:, ix] = np.where(ch, new, old); np.save(f'{q}/{k}.npy', z)
    open(f'{q}/done', 'w').write(str(F['n_repair'])); print(era, 'repairs (single prints, false splits)', F['n_repair'], 'cells changed', n, 'names rescaled', int((np.abs(f - 1) > 1e-6).any(0).sum()))
def clocks(era):
    """p1030 p1200 p1530 from the daily bar files, matched by company ticker history and exact raw close"""
    import duckdb, lib; p = f'{S}/{DIR[era]}'; s = pickle.load(open(f'{p}/small.pkl', 'rb')); rc = np.load(f'{p}/raw_c.npy', mmap_mode='r'); c = np.load(f'{p}/c.npy', mmap_mode='r'); T, N = rc.shape; d = s['dates']; con = duckdb.connect(); con.execute("set threads=3; set memory_limit='5GB'"); con.register('dd', pd.DataFrame({'d': d.values.astype('datetime64[us]'), 't': np.arange(T)})); con.register('mm', pd.DataFrame({'cik': s['meta'].cik.values.astype('int64'), 'j': np.arange(N)}))
    th = pd.read_parquet(f'{S}/panel/ticker_hist.parquet'); con.register('th', th); M = {k: np.full((T, N), np.nan, 'f4') for k in EXTRA[:3]}; hit = np.zeros((T, N), bool); best = np.full((T, N), np.inf)
    for y in sorted(set(d.year)):
        q = con.execute(f"select dd.t, mm.j, b.c::double c, b.p1030, b.p1200, b.p1530 from read_parquet('{S}/bars/{y}-*.parquet') b join dd on b.d=dd.d::date join (select distinct cik, ticker from th) h on h.ticker=b.ticker join mm on mm.cik=h.cik").df(); t, j = q.t.values, q.j.values; e = np.abs(q.c.values / rc[t, j] - 1); ok = e < .01; q, t, j, e = q[ok], t[ok], j[ok], e[ok]; o = np.argsort(-e); q, t, j = q.iloc[o], t[o], j[o]; f = c[t, j] / rc[t, j]
        for k in EXTRA[:3]: M[k][t, j] = q[k].values * f
        hit[t, j] = True; print(era, y, len(q), flush=True)
    has = np.isfinite(rc) & np.asarray(np.load(f'{p}/liq.npy', mmap_mode='r')); print('coverage of liquid stock-days', round((hit & has).sum() / has.sum(), 4))
    for k in EXTRA[:3]: np.save(f'{p}/{k}.npy', M[k])
if __name__ == '__main__' and sys.argv[1] == 'clocks': clocks(sys.argv[2])
if __name__ == '__main__' and sys.argv[1] == 'repair': repair(sys.argv[2])
