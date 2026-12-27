"""After the locked runs: checks and diagnosis only, no rule is changed.   python3 lock_after.py
independent simulator (check_hybrid.simulate) on the same trades and weights; months pooled over the three eras; block bootstrap; relation to SPY; largest trades; 'fresh' without the weight of a sleeve that could not trade, and without UTZ (debt data missing)"""
import os, sys, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, panel as P, account as A; X = P.X; S = X.K.S; RES = os.path.join(os.path.dirname(HERE), 'results', 'hybrid'); ERAS = ['nineties', 'oos', 'fresh']
mon = lambda r: (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
def boot(m, k=3, n=10000, seed=0): g = np.random.default_rng(seed); m = np.asarray(m); i = g.integers(0, len(m) - k + 1, (n, -(-len(m) // k)))[:, :, None] + np.arange(k); b = m[i.reshape(n, -1)[:, :len(m)]].mean(1); return [round(100 * float(q), 2) for q in np.percentile(b, [2.5, 50, 97.5])], float((b >= .10).mean())
def pooled():
    T = {e: pd.read_parquet(f'{RES}/lock_{e}_daily.parquet') for e in ERAS}; rows = []
    for rule in ('universal|base', 'universal|costs x 2', 'universal|one step later', 'universal|without its best 5 names', 'universal|optimistic costs', 'calm|base', 'calm|costs x 2', 'simple|base', 'equal|base', 'SPY|held', 'QQQ|held'):
        R = [T[e][rule].dropna() for e in ERAS if rule in T[e] and T[e][rule].notna().any()]; r = pd.concat(R); m = mon(r); ci, p = boot(m); y = r.groupby(r.index.year).apply(lambda q: 100 * mon(q).mean()); eq = (1 + r).cumprod(); roll = m.rolling(12).mean()
        rows.append(dict(rule=rule, eras=len(R), months=len(m), avg_month=round(100 * m.mean(), 2), ci95=ci, median_month=round(100 * m.median(), 2), geo_month=round(100 * np.expm1(np.log1p(m).mean()), 2), months_ge_10=round(100 * (m >= .1).mean(), 1), losing=round(100 * (m < 0).mean(), 1), best_year_avg=(int(y.idxmax()), round(y.max(), 2)), best_12m_avg=round(100 * roll.max(), 2), p_boot_ge_10=p))
        s = T['nineties'].get('SPY|held')
    o = pd.DataFrame(rows); print(o.to_string()); o.to_csv(f'{RES}/lock_pooled.csv', index=False)
    for rule in ('universal|base', 'calm|base'):
        for e in ERAS:
            y = T[e][rule]; x = T[e]['SPY|held'].reindex(y.index).fillna(0); b = np.cov(y, x)[0, 1] / x.var(); a = y - b * x; print(rule, e, 'beta to SPY', round(b, 2), 'alpha % a day', round(100 * a.mean(), 3), 't', round(a.mean() / a.std() * len(a) ** .5, 2))
def sleeves(era):
    """the trades of the locked run, rebuilt from the cached predictions"""
    sys.argv = ['x', era]; import importlib, lock_hybrid as K; importlib.reload(K); D = K.load(); K.models(D); t = None if era != 'nineties' else ['old', 'design']; raw = K.L.sleeves_for(D, 'base', False, t); return K, D, K.refill(D, raw)
def simulator(era):
    import check_hybrid as H, s_alloc as L; K, D, tr = sleeves(era); W = pd.read_parquet(f'{S}/work/hyb_alloc/lock_{era}_universal_W.parquet').reindex(D['dates']).fillna(0.); r = pd.read_parquet(f'{RES}/lock_{era}_daily.parquet')['universal|base'].dropna()
    q = H.simulate(D, tr, W, own_px=era != 'fresh', strict=True); m = q['r'] if 'r' in q else q['eq'].pct_change(); a, b = (1 + r).prod(), (1 + m).prod(); print(era, 'locked run ends at', round(5e4 * a), '| independent simulator', round(5e4 * b), '| average month', round(100 * mon(r).mean(), 2), round(100 * mon(m).mean(), 2), {k: q[k] for k in q if k in ('diff', 'n')}, flush=True)
    t = pd.read_parquet(f'{S}/work/hyb_alloc/lock_{era}_universal.parquet'); d = D['dates']; M = D['meta']; t['name'] = M.ticker.values[t.j]; t['buy'] = d[t.t_in].date; t['sell'] = d[t.t_out].date; print('profit by sleeve', t.groupby('sleeve').pnl.sum().round(0).to_dict()); g = t.groupby('name').pnl.sum().sort_values(ascending=False); print('best names', g.head(8).round(0).to_dict(), 'worst', g.tail(4).round(0).to_dict(), 'total', round(t.pnl.sum())); print(t.sort_values('net', ascending=False)[['sleeve', 'name', 'buy', 'sell', 'px_in', 'px_out', 'cost', 'net']].head(14).round(3).to_string())
    if era == 'fresh':
        R = L.history(D, tr, 'base', 1., False)
        for n, x, rr in (('burst given no weight (it had no data)', {k: v for k, v in tr.items() if k != 'burst'}, R.drop(columns='burst')), ('without UTZ', tr, R)): A.show(n, L.hybrid(D, 'universal', trades=x, R=rr, drop=np.where(M.ticker.values == 'UTZ')[0] if 'UTZ' in n else None))
NOT_TODAY = ['PL', 'CRWV', 'AXTI', 'FROG', 'ACMR', 'GWRE', 'ITRI', 'REAL', 'LASR', 'SMCI', 'VST']   # rated not halal or doubtful by Abyan on 2026-12-27 (looked up for the 24 names with the largest profit, plus BE and two names found earlier)
def strict(eras):
    """effect of leaving those names out: a harsh check, because only names that made money were looked up"""
    for era in eras:
        import s_alloc as L; K, D, tr = sleeves(era); R = L.history(D, tr, 'base', 1., False); M = D['meta']; j = np.where(M.ticker.isin(NOT_TODAY))[0]; q = L.hybrid(D, 'universal', trades=tr, R=R, drop=j); A.show(era + ' without names not halal today', q); q['r'].to_frame('r').to_parquet(f'{S}/work/hyb_alloc/strict_{era}.parquet'); t = pd.read_parquet(f'{S}/work/hyb_alloc/lock_{era}_universal.parquet'); e = np.asarray(D['elig']); print(era, 'share of trades that passed the screen on the day before the purchase', round(float(e[np.maximum(t.t_in.values - 1, 0), t.j.values].mean()), 4), 'or on the day', round(float((e[np.maximum(t.t_in.values - 1, 0), t.j.values] | e[t.t_in.values, t.j.values]).mean()), 4), flush=True)
    if eras == ['fresh']: m = mon(pd.concat([pd.read_parquet(f'{S}/work/hyb_alloc/strict_{e}.parquet').r for e in ('oos', 'fresh')])); print('2021-01..2026-12 average month without them', round(100 * m.mean(), 2), 'geo', round(100 * float(np.expm1(np.log1p(m).mean())), 2))
if __name__ == '__main__': pooled() if len(sys.argv) < 2 else strict([sys.argv[2]]) if sys.argv[1] == 'strict' else simulator(sys.argv[1])
