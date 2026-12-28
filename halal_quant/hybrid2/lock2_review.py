"""Checks asked for by the two final reviewers (AI agents) of section I. Everything here was computed AFTER all periods had been opened: nothing below is a test, it only tells how to read the results.
python3 lock2_review.py ERA   old | design | oos | fresh -> results/hybrid2/review_<era>.csv        python3 lock2_review.py pool -> review_pooled.csv, review_months.csv        python3 lock2_review.py first -> lock2_v1_fresh.* with the right purchase price
Simple overnight rules: every evening whose market move since the open passes the same filter, 2 or 3 of the 30 most traded halal names (dollar volume of the evening before), 15:50 -> next open, same account and costs as the overnight style."""
import os, sys, pickle; os.environ.setdefault('OMP_NUM_THREADS', '2'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, account2 as A2, alloc2 as L, night2 as N, warnings; warnings.filterwarnings('ignore')
REJ = 'PL CRWV AXTI FROG ACMR GWRE ITRI REAL LASR SMCI VST'.split()                       # section H: not halal or doubtful at Abyan in December 2026
def simple(D, K, by, names=None, flt=True):
    """trades of a simple overnight rule. by = 'mom' (126-day return) | 'vol' (20-day volatility), known at the close of the evening before; names = fixed list instead of the ranking"""
    e = D['era']; d = D['dates']; T = len(d); h = L.mask(D); el = np.asarray(D['elig']) & h; adv = np.asarray(D['adv'], float); o = np.asarray(D['o'], float); f = np.asarray(D['fill1550'] if 'fill1550' in D else D['p1550'], float); c = pd.DataFrame(np.asarray(D['c'], float)); m = N.mood(e); tk = D['meta'].ticker.values
    S = c.ffill(limit=5).pct_change(126, fill_method=None).values if by == 'mom' else np.log(c / np.asarray(D['pc'], float)).rolling(20, min_periods=10).std().values; a, b = (d.searchsorted(pd.Timestamp(z)) for z in B.X.WIN[e]); R = []
    for x in range(a, min(b + 1, T - 1)):
        t = x - 1
        if flt and not m[t] > N.X_: continue
        k = np.where(el[t] & np.isfinite(f[x]) & np.isfinite(o[x + 1]) & (adv[t] >= N.LO))[0]
        if names is not None: q = [j for n in names for j in k[tk[k] == n][:1]]
        else: k = k[np.argsort(-adv[t, k], kind='stable')[:30]]; k = k[np.isfinite(S[t, k])]; q = k[np.argsort(-S[t, k], kind='stable')[:K]]
        for i, j in enumerate(q): R.append((x, 6, j, x + 1, 0, f[x, j], o[x + 1, j], 'close', 'moo' if adv[x, j] >= N.E.ADV_OPEN else 'open', -float(i), 1. / K))
    return pd.DataFrame(R, columns='t_in s_in j t_out s_out px_in px_out k_in k_out score w'.split())
def main(e):
    D = B.load(e); d = D['dates']; full = L.trades(D); tr = full['night'].reset_index(drop=True); W = pd.DataFrame({'night': 1.}, index=d); rows, keep = [], {}; tk = D['meta'].ticker.values; run = lambda x, **k: A2.run(D, dict(night=x), W, **{'cap': .5, **k})
    def add(n, r, x=None): s = A2.stats(r); rows.append(dict(era=e, row=n, month=round(float(s['month']), 3), geo=float(s['month_geo']), DD=float(s['DD']), sharpe=float(s['sharpe']), end=int(s['end']), losing=float(s['mneg']), trades=x)); keep[n] = r; print(rows[-1], flush=True)
    b = run(tr); add('model', b['r'], len(b['tr'])); add('model, costs x 2', run(tr, mult=2.)['r']); print('largest name on average, % of nights with 45% or more in one name', L.largest(D, b)); x = b['tr']; g = x.groupby('j').pnl.sum().sort_values(ascending=False); print('profit', round(x.pnl.sum()), 'by name', [(tk[j], round(v)) for j, v in g.head(8).items()], 'top five share', round(g.head(5).sum() / x.pnl.sum(), 2))
    for n, q in (('2 best 6-month returns of 30', simple(D, 2, 'mom')), ('3 best 6-month returns of 30', simple(D, 3, 'mom')), ('2 most volatile of 30', simple(D, 2, 'vol')), ('3 most volatile of 30', simple(D, 3, 'vol')), ('2 best 6-month returns of 30, no market filter', simple(D, 2, 'mom', flt=False))) + ((('NVDA and TSLA', simple(D, 2, 'mom', names=('NVDA', 'TSLA'))),) if e in ('oos', 'fresh') else ()): z = run(q); add(n, z['r'], len(z['tr'])); add(n + ', costs x 2', run(q, mult=2.)['r'])
    q = simple(D, 2, 'mom'); z = run(q); g = z['tr'].groupby('j').pnl.sum().sort_values(ascending=False); print('simple rule: profit', round(g.sum()), [(tk[j], round(v)) for j, v in g.head(6).items()], 'top five share', round(g.head(5).sum() / g.sum(), 2)); n = 'simple rule'
    for t, r in (('without its best 5 names', run(q, drop=g.index[:5])), ('without names rejected at Abyan', run(q, drop=np.where(np.isin(tk, REJ))[0])), ('settled money only, settlement of the time', run(q, settle='then')), ('one step later', run(L.later(D, {**{k: q.iloc[:0] for k in L.ORDER}, 'night': q})['night'])), ('at most 25% per name', run(q, cap=.25))): add(f'{n}, {t}', r['r'], len(r['tr']))
    out = [j for j in np.where(np.isin(tk, ['SMCI', 'AXTI']))[0]]; add('model without SMCI and AXTI', run(tr, drop=out)['r']); add('model without NVDA and TSLA', run(tr, drop=np.where(np.isin(tk, ['NVDA', 'TSLA']))[0])['r'])
    if e == 'oos':
        c = '2024-05-27'; r1 = A2.run(D, dict(night=tr), W, cap=.5, end=c, settle='then'); r2 = A2.run(D, dict(night=tr), W, cap=.5, start='2024-05-28', cash0=float(r1['eq'].iloc[-1])); add('model, cash-account rules in force at the time', pd.concat([r1['r'], r2['r']])); r1 = A2.run(D, dict(night=tr), W, cap=.5, end=c, settle='then', mult=2.); r2 = A2.run(D, dict(night=tr), W, cap=.5, start='2024-05-28', cash0=float(r1['eq'].iloc[-1]), mult=2.); add('model, cash-account rules in force at the time, costs x 2', pd.concat([r1['r'], r2['r']]))
        late = L.later(D, {**{n: full[n].iloc[:0] for n in full}, 'night': tr})['night'].reset_index(drop=True); ix = pd.MultiIndex.from_frame(tr[['t_in', 'j']]); q = tr.copy(); l = late.set_index(['t_in', 'j']).reindex(ix); ok = l.px_out.notna().values
        for k in ('t_out', 's_out', 'px_out', 'k_out'): q[k] = np.where(ok, l[k].values, q[k].values)
        q = q.astype({'t_out': int, 's_out': int, 'px_out': float}); add('model, only the sale later (09:35)', run(q)['r']); add('model, only the sale later (09:35), costs x 2', run(q, mult=2.)['r'])
        for n, t in pickle.load(open(f'{B.OUT}/screen/v1s_oos.pkl', 'rb')).items():
            if len(t): z = B.alone(D, t); add(f'first hybrid, strict screen: {n}', z['r'], len(z['tr'])); add(f'first hybrid, strict screen: {n}, costs x 2', B.alone(D, t, mult=2.)['r'])
    pd.DataFrame(rows).to_csv(f'{B.RES}/review_{e}.csv', index=False); pd.DataFrame(keep).to_parquet(f'{B.OUT}/review_{e}.parquet')
def first():
    """the first hybrid with the new overnight orders in April-December 2026, purchases at the closing print. execution.night (frozen) fills them at D['p1550'], which in this panel is only a stand-in equal to the 15:30 price that the signal has just used: that made the published 5.2% a month too good. Overwrites lock2_v1_fresh.*"""
    import execution as E, lock2 as Z; old = E.upgrade
    def up(D, t, **k):
        x = old(D, t, **k); f = np.asarray(D['fill1550'], float)
        for n in ('night', 'calm'): y = x[n].copy(); p = f[y.t_in.values.astype(int), y.j.values.astype(int)]; ok = np.isfinite(p) & (y.s_in == 6).values; print(n, 'purchases', len(y), 'moved to the close', int(ok.sum()), 'mean bp', round(1e4 * float((p[ok] / y.px_in.values[ok] - 1).mean()), 1)); y['px_in'] = np.where(ok, p, y.px_in.values); x[n] = y
        return x
    E.upgrade = up; Z.v1('fresh'); D = B.load('fresh'); tk, d = D['meta'].ticker.values, D['dates']
    for e in ('oos', 'fresh'): D = B.load(e); tk, d = D['meta'].ticker.values, D['dates']; x = pd.read_parquet(f'{B.OUT}/alloc2/v1_{e}_v1_auction_universal_trades.parquet').sort_values('pnl', ascending=False); print(e, 'profit', round(x.pnl.sum()), [(tk[int(r.j)], str(d[int(r.t_in)])[:10], round(r.pnl), round(float(r.net), 2)) for r in x.head(4).itertuples()])
def pool():
    P = {e: pd.read_parquet(f'{B.OUT}/review_{e}.parquet') for e in ('oos', 'fresh')}; S = {}
    for e in P: q = pd.read_parquet(f'{B.RES}/lock2_{e}_daily.parquet'); q.columns = [c.split('|', 1)[1] for c in q]; S[e] = q
    mon = lambda r: 100 * ((1 + r).groupby([r.index.year, r.index.month]).prod() - 1); f = mon(pd.concat([S[e]['SPUS|held'] for e in P])); g = np.random.default_rng(0); out = []; H = {}
    C = [c for c in P['oos'] if c in P['fresh']]; R = {c: pd.concat([P[e][c].fillna(0.) for e in P]) for c in C}; R['second hybrid'] = pd.concat([S[e]['main|base'] for e in P]); base = mon(R['model'])
    for c, r in R.items():
        m = mon(r); n = len(m); ix = (g.integers(0, n, (10000, n // 3))[:, :, None] + np.arange(3)) % n; z = A2.stats(r); o = dict(row=c, month=round(m.mean(), 3), DD=float(z['DD']), end=int(z['end']))
        for k, v in (('fund', (m - f).values), ('model', (m - base).values)): q = v[ix].reshape(10000, -1).mean(1); o.update({f'minus_{k}': round(v.mean(), 2), f'lo_{k}': round(np.quantile(q, .025), 2), f'hi_{k}': round(np.quantile(q, .975), 2)})
        out.append(o); H[c] = m
    o = pd.DataFrame(out); o.to_csv(f'{B.RES}/review_pooled.csv', index=False); print(o.to_string()); H['SPUS'] = f; h = pd.DataFrame(H)[['second hybrid', 'model', 'SPUS']].round(2); h.index.names = ['year', 'month']; h.to_csv(f'{B.RES}/review_months.csv'); print(h.tail(9).to_string(), '\nmedian', h.tail(9).median().to_dict()); x = base - f; r = x.rolling(6).mean().dropna(); print('sd of the monthly gap to the fund', round(x.std(), 1), '| 6-month stretches behind the fund', round((r < 0).mean(), 2), '| months for t = 2', round((2 * x.std() / x.mean()) ** 2))
if __name__ == '__main__': {'pool': pool, 'first': first}.get(sys.argv[1], lambda: main(sys.argv[1]))()
