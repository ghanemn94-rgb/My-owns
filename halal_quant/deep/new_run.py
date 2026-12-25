"""Second untouched period: 2026-04-01..2026-12-21 (after the end of every earlier test). DEEP_MODE=oos python3 deep/new_run.py
Frozen earnings-night rules E and M and the crash dip C, unchanged. No minute data here: the 15:50 purchase becomes the closing print (the order is decided a day earlier) and the breakout, which needs 10:00 prices, cannot be run. Names that vanished inside these nine months are missing."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]; os.environ['DEEP_MODE'] = 'oos'
import json, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import kit as K
K.END = '2026-12-21'; K.SFX = '_new'; _l = K.load
def load(mode='oos'):
    D = _l('oos'); p = np.array(D['p1550'], 'f8'); a = D['dates'].searchsorted(pd.Timestamp('2026-04-01')); p[a:] = np.asarray(D['c'])[a:]; D['p1550'] = p; return D
K.load = load
import book as B, filings_earnings as F, small_momentum as M, small_reversal as R
A0, A1 = '2026-04-01', '2026-12-21'; Z = json.load(open(f'{os.path.dirname(HERE)}/FROZEN_DEEP.json')); CAP, PR = Z['caps'], Z['priority']
def go():
    if not os.path.exists(f'{F.W}/ann.parquet'): F.get()
    D = K.load(); z = F.nights(D); a = F.strict(F.simple(D, z)); a = a[a.aft == 1].reset_index(drop=True); m = F.strict(F.score(D, z)); a.to_parquet(f'{F.W}/earn_night_simple.parquet'); m.to_parquet(f'{F.W}/earn_night_ml.parquet'); D = M.data(); x = pd.concat([B.earn(D, a, 0., 'E'), B.earn(D, m, .001, 'M'), B.crash(R.Ctx(D), start=A0, end=A1)], ignore_index=True); x.to_parquet(f'{B.WK}/trades_new.parquet'); rows = []
    for S in ('EC', 'MC', 'E', 'M', 'C'):
        for var, k in (('base', {}), ('costs x 2', dict(mult=2.)), ('optimistic costs', dict(level='opt'))):
            r = B.sim(D, x[x.sleeve.isin(list(S))], {s: CAP[s] for s in S}, prio=PR, start=A0, end=A1, **k); s = r['s']; rows.append(dict(book=S, variant=var, **{q: round(float(s[q]), 4) for q in ('day_net', 'DD', 'sharpe', 'trades', 'win', 'gross_bp', 'net_bp', 'expo')}, end_cash=round(float(r['eq'].iloc[-1]))))
            if var == 'base': r['tr'].to_parquet(f'{B.WK}/new_tr_{S}.parquet'); r['r'].rename('r').to_frame().to_parquet(f'{B.WK}/new_r_{S}.parquet')
    d = D['dates']; w = (d >= '2026-03-31') & (d <= A1)
    for n in ('SPUS', 'SPY', 'QQQ'): p = pd.Series(np.asarray(D[n]), d)[w]; r = p.pct_change().iloc[1:]; rows.append(dict(book=n, variant='buy and hold', day_net=round(B.geo(r), 4), DD=round(100 * (p / p.cummax() - 1).min(), 1), end_cash=round(5e4 * (1 + r).prod())))
    o = pd.DataFrame(rows); o.to_csv(f'{B.RES}/new_log.csv', index=False); print(o.to_string())
if __name__ == '__main__': go()
