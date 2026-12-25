"""The one locked run of FROZEN_DEEP.json.   DEEP_MODE=oos python3 deep/oos_run.py build | run [tag] [ticker,ticker to drop]
build = every sleeve's trades on the 2013..2026 panel with the frozen code; run = the frozen lines on 2021-01-01..2026-03-31 -> results/deep/oos_log.csv"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import json, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import kit as K, book as B; assert K.MODE == 'oos'
Z = json.load(open(f'{os.path.dirname(HERE)}/FROZEN_DEEP.json')); CAP, PR = Z['caps'], Z['priority']
def build():
    import small_momentum as M, small_reversal as R, filings_earnings as F, insider_rules as N
    D = K.load(); z = F.nights(D); a = F.strict(F.simple(D, z)); a = a[a.aft == 1].reset_index(drop=True); m = F.strict(F.score(D, z)); a.to_parquet(f'{F.W}/earn_night_simple.parquet'); m.to_parquet(f'{F.W}/earn_night_ml.parquet'); print('nights', len(z), len(a), len(m), flush=True)
    N.events(D); N.study(D); print('insider events done', flush=True); del D
    D = M.data(); out = [B.earn(D, a, 0., 'E'), B.earn(D, m, .001, 'M'), B.crash(R.Ctx(D)), B.breakout(D), B.insiders(D)]; x = pd.concat(out, ignore_index=True); x.to_parquet(f'{B.WK}/trades_oos.parquet'); y = D['dates'].year.values[x.t_in.values]; print(pd.crosstab(x.sleeve, y).to_string())
def line(D, x, S, **k): return B.sim(D, pd.concat([x[x.sleeve == s] for s in S]), {s: CAP[s] for s in S}, prio=PR, **k)
def run(tag='first', drop=()):
    import small_momentum as M; D = M.data(); x = pd.read_parquet(f'{B.WK}/trades_oos.parquet'); x = x[~x.j.isin(np.where(D['meta'].ticker.isin(drop))[0])]; rows = []; R = {}
    def add(nm, var, r): s = r['s']; rows.append(dict(run=tag, book=nm, variant=var, **{k: round(float(s[k]), 4) for k in ('day_net', 'CAGR', 'DD', 'sharpe', 'trades', 'win', 'gross_bp', 'net_bp', 'expo')}, end_cash=round(float(r['eq'].iloc[-1])), **{f'y{y}': float(v) for y, v in s['by_year'].items()})); return r
    for S in ('ECB', 'ECBI', 'MCB', 'E', 'M', 'C', 'B', 'I'):
        b = add(S, 'base', line(D, x, S)); R[S] = b['r']; b['tr'].to_parquet(f'{B.WK}/oos_tr_{S}_{tag}.parquet'); add(S, 'costs x 2', line(D, x, S, mult=2.)); add(S, 'optimistic costs', line(D, x, S, level='opt'))
        if len(S) > 1:
            t = b['tr']; w = t.assign(l=t.w * t.net).groupby('j').l.sum().nlargest(5).index; add(S, 'without its best 5 names', line(D, x, S, drop=w)); r = b['r'].copy(); r[r.nlargest(5).index] = 0; q = dict(b); q['s'] = {**b['s'], 'day_net': B.geo(r)}; add(S, 'without its best 5 days (rate only)', q); add(S, 'orders at most 0.3% of volume', line(D, x, S, part=.003))
            z = x.copy(); k = z.sleeve.isin(['E', 'M']); p = np.asarray(D['p0935'])[z.t_out.values[k], z.j.values[k]]; z.loc[k, 'px_out'] = p; z.loc[k, 'kout'] = 1; add(S, 'earnings nights sold at 09:35', line(D, z, S))
    d = D['dates']; w = (d >= '2020-12-31') & (d <= K.END)
    for n in ('SPUS', 'SPY', 'QQQ'):
        p = pd.Series(np.asarray(D[n]), d)[w]; r = p.pct_change().iloc[1:]; R[n] = r; rows.append(dict(run=tag, book=n, variant='buy and hold', day_net=round(B.geo(r), 4), CAGR=round(100 * np.expm1(252 * np.log1p(r).mean()), 2), DD=round(100 * (p / p.cummax() - 1).min(), 1), end_cash=round(5e4 * (1 + r).prod()), **{f'y{y}': round(B.geo(g), 3) for y, g in r.groupby(r.index.year)}))
    pd.DataFrame(R).to_parquet(f'{B.WK}/oos_r_{tag}.parquet'); o = pd.DataFrame(rows); f = f'{B.RES}/oos_log.csv'; o.to_csv(f, mode='a', header=not os.path.exists(f), index=False); print(o.drop(columns=['run', 'gross_bp', 'win']).to_string())
if __name__ == '__main__': build() if sys.argv[1] == 'build' else run(*(sys.argv[2:3] or ['first']), *([tuple(sys.argv[3].split(','))] if len(sys.argv) > 3 else []))
