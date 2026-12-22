"""Selection step: re-runs the finalists with the exact calls that will be used in the locked test (2015-2020 only) and prints one comparable table. Writes nothing to the group CSVs.
usage: final_select.py swing | leaders | scalp | table"""
import os, sys; sys.path.insert(0, '/home/user/My-owns/halal_quant'); sys.path.insert(0, '/home/user/My-owns/halal_quant/scalp')
import numpy as np, pandas as pd, lib
W = '/tmp/claude-0/s/634671056335/scratchpad/work/fsel_'; geo = lambda r: 100 * np.expm1(np.log1p(r).mean())
def desc(n, r, g, day, x5=np.nan):
    """r daily net returns, g gross per trade, day entry-day label"""
    e = (1 + r).cumprod(); g = pd.Series(np.asarray(g, float)); mu = g.mean(); c = (g - mu).groupby(np.asarray(day)).sum(); y = r.index.year
    q = dict(rule=n, net=geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), days=len(r), n=len(g), g_bp=1e4 * mu, t=mu / (np.sqrt((c ** 2).sum()) / len(g)), ex5d=geo(r.sort_values().iloc[:-5]), ex5stk=x5, exFA20=geo(r[(r.index < '2020-02-01') | (r.index > '2020-04-30')]), ex2020=geo(r[y < 2020])); q.update({f'y{k}': geo(v) for k, v in r.groupby(y)}); return q
def done(R, S, tag): pd.DataFrame(R).to_csv(f'{W}{tag}.csv', index=False); pd.DataFrame(S).to_parquet(f'{W}{tag}.parquet'); show(R)
def show(R): pd.set_option('display.width', 300, 'display.max_columns', 40); print(pd.DataFrame(R).round(4).to_string(index=False), flush=True)
def swing():
    import check_swing_reversion as C
    S = C.Lab('tight'); R, Q = [], {}
    for n in ('STACK', 'W1_K3_T3', 'W1', 'W4'):
        kw = C.RULES[n](S); tk = S.D['meta'].ticker.values
        if 'lim' in kw: kw['lim'] = S.D['l'] * .98                         # rule text: 2% below the low of the DAILY PANEL (RULES uses the minute-cleaned low)
        kw = {k: np.where((tk == 'DWTI')[None], np.nan, v) if k in ('s1', 's2') and '--dwti' not in sys.argv else v for k, v in kw.items()}      # DWTI is an oil note mislabelled as a halal stock
        for lv, mu in (('base', 1.), ('opt', 1.), ('base', 2.)):
            o = S.run(level=lv, mult=mu, **kw); x = np.nan
            if lv == 'base' and mu == 1:
                T = o['T']; top = (T.net * T.w).groupby(T.j).sum().nlargest(5).index.astype(int); bad = np.zeros(S.D['c'].shape[1], bool); bad[top] = True; x = geo(S.run(**{k: np.where(bad[None], np.nan, v) if k in ('s1', 's2') else v for k, v in kw.items()})['r']); Q[n] = o['r']
                print(n, 'trades by book', T.bk.value_counts().to_dict(), 'sum of net x weight by book', (T.net * T.w).groupby(T.bk).sum().round(3).to_dict(), 'invested %.2f' % o['inv'])
            R.append(desc(f'{n} {lv} x{mu:g}', o['r'], o['T'].gross, o['T'].t_in, x))
    done(R, Q, 'swing')
def leaders():
    import swing_leaders_and_free as F
    D = lib.load(design=True); P = F.pieces(D); R, Q = [], {}; cp = [c for _, c in F.BEST]
    mk = lambda lv, m=1.: pd.concat([P[k](lv).assign(rid=i) for i, (k, _) in enumerate(F.BEST)])
    for lv in ('base', 'opt'):
        q = mk(lv); B = F.mbook(D, q, capx=cp); G = B['G']; x = np.nan
        if lv == 'base': Q['F12'] = B['r']; top = (G['size'] * G.net).groupby(G.j).sum().nlargest(5).index; x = geo(F.mbook(D, q[~q.j.isin(top)], capx=cp)['r'])
        R.append(desc(f'F12_STACK {lv}', B['r'], G.gross, G.t_in, x))
    done(R, Q, 'leaders')
def scalp():
    import passive_scalps as P
    c = [(P.S1, P.BEST)]; X, K, dates, days = P.run(c, 'final_select', keep=True, modes=('cash',)); R, Q = [], {}; print(X[['level', 'day_net', 'day_gross', 'DD', 'trades', 't_stat', 'ex_top5']].to_string())
    for lv in ('base', 'opt'):
        G, r = K[(0, lv)]; r = pd.Series(np.asarray(r), dates[days]); x = np.nan
        if lv == 'base': Q['S1'] = r; top = G.groupby('ticker').net.sum().nlargest(5).index; s = (G[~G.ticker.isin(top)].groupby('t').net.sum() / 2).reindex(days, fill_value=0.); x = geo(pd.Series(s.values, dates[days]))
        R.append(desc(f'S1 {lv}', r, G.gross, G.t, x))
    done(R, Q, 'scalp')
def table():
    q = pd.concat([pd.read_parquet(f'{W}{t}.parquet') for t in ('swing', 'leaders', 'scalp')], axis=1).fillna(0.); show(pd.concat([pd.read_csv(f'{W}{t}.csv') for t in ('swing', 'leaders', 'scalp')])); print('daily correlation'); print(q.corr().round(2))
    g = np.random.default_rng(0); n = len(q); L = 21
    for k in q: x = np.log1p(q[k].values); s = np.array([x[((g.integers(0, n, n // L + 1)[:, None] + np.arange(L)) % n).ravel()[:n]].mean() for _ in range(10000)]); print(f'{k:9s} block bootstrap 5/50/95%', np.round(100 * np.expm1(np.percentile(s, [5, 50, 95])), 3), 'P(>=0.16)', (s >= np.log(1.0016)).mean(), 'P(>=0.30)', (s >= np.log(1.003)).mean())
if __name__ == '__main__': globals()[sys.argv[1]]()
