"""Replication on years no search ever opened: the frozen third-search rules, unchanged, on 2005-01-01..2013-09-30.   DEEP_MODE=oos python3 deep/old_run.py
Only the period and the data source change (old_panel.py). The business screen replaces the full halal screen because debt ratios were not yet filed as data."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]; os.environ['DEEP_MODE'] = 'oos'
import json, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import kit as K
K.END = '2013-09-30'; K.SFX = '_old'; K.PANEL = f'{K.S}/old'; K.path = lambda mode: f'{K.S}/small_old'; _l = K.load; K.load = lambda mode='old': _l('old')
import book as B, filings_earnings as F, small_momentum as M, small_reversal as R
A0, A1 = '2005-01-01', '2013-09-30'; F.YEARS = range(2005, 2014); Z = json.load(open(f'{os.path.dirname(HERE)}/FROZEN_DEEP.json')); CAP, PR = Z['caps'], Z['priority']; M.SPLIT = []
def prep():
    a = pd.read_parquet(f'{K.S}/old/ann.parquet'); a = a[pd.to_datetime(a.fts) <= pd.Timestamp(K.END)]; a['has'] = a['items'].fillna('').str.contains('2.02', regex=False); a.to_parquet(f'{F.W}/ann.parquet')
    pd.DataFrame(columns=['accession_number', 'period_end', 'st_acc']).astype({'accession_number': str, 'period_end': 'datetime64[ns]', 'st_acc': 'datetime64[ns]'}).to_parquet(f'{F.W}/earn.parquet')
    c = 'rev ni oi gp eps sh cfo at be csh'.split() + [k + s for s in ('_4', '_1', '_5') for k in 'rev ni oi gp eps sh cfo at'.split()] + 'g g1 ga dm dom dgm dni drev sue srev ttm_ni ttm_rev ttm_oi ttm_gp ttm_cfo shg'.split()
    q = pd.DataFrame({'cik': pd.Series([0], dtype='int64'), 'period': pd.to_datetime(['1990-01-01']).astype('datetime64[ns]'), 'acc': pd.to_datetime(['1990-01-01']).astype('datetime64[ns]'), **{k: [np.nan] for k in c}, 'firstprof': [False]}); q.to_parquet(f'{F.W}/q.parquet')
    pd.DataFrame({'cik': pd.Series([0], dtype='int64'), 'accepted': pd.to_datetime(['1990-01-01'])}).to_parquet(f'{K.PANEL}/filings.parquet')
def build():
    prep(); D = K.load(); z = F.nights(D); a = F.strict(F.simple(D, z)); a = a[a.aft == 1].reset_index(drop=True); m = F.strict(F.score(D, z, ys=F.YEARS)); a.to_parquet(f'{F.W}/earn_night_simple.parquet'); m.to_parquet(f'{F.W}/earn_night_ml.parquet'); print('nights', len(z), len(a), len(m), flush=True)
    del D; D = M.data(); out = [B.earn(D, a, 0., 'E'), B.earn(D, m, .001, 'M'), B.crash(R.Ctx(D), start=A0, end=A1), B.breakout(D)]; x = pd.concat(out, ignore_index=True); x.to_parquet(f'{B.WK}/trades_old.parquet'); print(pd.crosstab(x.sleeve, D['dates'].year.values[x.t_in.values]).to_string(), flush=True); return D, x
def run(D, x):
    rows = []
    def add(nm, var, r): s = r['s']; rows.append(dict(book=nm, variant=var, **{k: round(float(s[k]), 4) for k in ('day_net', 'CAGR', 'DD', 'sharpe', 'trades', 'win', 'gross_bp', 'net_bp', 'expo')}, end_cash=round(float(r['eq'].iloc[-1])), **{f'y{y}': float(v) for y, v in s['by_year'].items()})); return r
    for S in ('ECB', 'MCB', 'E', 'M', 'C', 'B'):
        L = lambda **k: B.sim(D, x[x.sleeve.isin(list(S))], {s: CAP[s] for s in S}, prio=PR, start=A0, end=A1, **k); b = add(S, 'base', L()); b['tr'].to_parquet(f'{B.WK}/old_tr_{S}.parquet'); b['r'].rename('r').to_frame().to_parquet(f'{B.WK}/old_r_{S}.parquet'); add(S, 'costs x 2', L(mult=2.)); add(S, 'optimistic costs', L(level='opt'))
        t = b['tr']; w = t.assign(l=t.w * t.net).groupby('j').l.sum().nlargest(5).index; add(S, 'without its best 5 names', L(drop=w))
    d = D['dates']; w = (d >= '2004-12-31') & (d <= A1)
    for n in ('SPY', 'QQQ'): p = pd.Series(np.asarray(D[n]), d)[w]; r = p.pct_change().iloc[1:]; rows.append(dict(book=n, variant='price only, no dividends', day_net=round(B.geo(r), 4), CAGR=round(100 * np.expm1(252 * np.log1p(r).mean()), 2), DD=round(100 * (p / p.cummax() - 1).min(), 1), end_cash=round(5e4 * (1 + r).prod()), **{f'y{y}': round(B.geo(g), 3) for y, g in r.groupby(r.index.year)}))
    o = pd.DataFrame(rows); o.to_csv(f'{B.RES}/old_log.csv', index=False); print(o.drop(columns=['win']).to_string())
if __name__ == '__main__': run(*build())
