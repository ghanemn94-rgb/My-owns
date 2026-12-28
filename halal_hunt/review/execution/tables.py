"""Tables for steps 2 and 3 from A.pkl (size_and_price.py) and the lead's trade list."""
import os, sys, warnings; warnings.filterwarnings('ignore'); os.environ['HUNT_UNLOCK'] = '1'; sys.dont_write_bytecode = True
from size_and_price import *
A = pd.read_pickle(TMP + '/A.pkl'); t = pd.read_csv(H + '/results/sealed_trades_b2_ml_buffer_market.csv'); t['j'] = t.code.map(pos)
E = pd.concat([pd.DataFrame(dict(j=t.j, code=t.code, row=t.entry_row, sar=t.paid, side=1)), pd.DataFrame(dict(j=t.j, code=t.code, row=t.exit_row, sar=t.got, side=-1))[t.why.values != 'delisted or merged']]).reset_index(drop=True)
E['year'] = D.year[E.row]; E['o'] = P.open[E.row, E.j]; E['med'] = P.med20[E.row - 1, E.j]; E['value'] = P.value[E.row, E.j]; E['vwap'] = P.vwap[E.row, E.j] / E.o - 1; E['close'] = P.close[E.row, E.j] / E.o - 1; E['pc'] = E.o / P.close_ff[E.row - 1, E.j] - 1
E['ishi'] = E.o >= P.high[E.row, E.j] * (1 - 1e-6); E['islo'] = E.o <= P.low[E.row, E.j] * (1 + 1e-6); E['eqpc'] = abs(E.pc) < 1e-6; E['nominal'] = P.raw_close[E.row, E.j]; E['tick'] = P.tick[E.row, E.j] / E.nominal
U = lib.universe(P, 3.75e6); mk = {}
for r in np.unique(E.row):                                                      # same-day mean of the shares b2 may buy
    m = U[r - 1] & P.tradable[r] & np.isfinite(P.open[r]); mk[r] = (np.nanmean(P.vwap[r, m] / P.open[r, m] - 1), np.nanmean(P.close[r, m] / P.open[r, m] - 1), np.nanmean(P.open[r, m] / P.close_ff[r - 1, m] - 1))
E[['m_vwap', 'm_close', 'm_pc']] = [mk[r] for r in E.row]
q = lambda x: f"{x.quantile(.1):.3g} | {x.median():.3g} | {x.quantile(.9):.3g}"; se = lambda x: x.std() / np.sqrt(x.notna().sum())
if __name__ == '__main__':
    print('\n== 2. ORDER SIZE'); print('b2 orders, SAR: 10% | median | 90%', q(E.sar), ' first 50 orders', q(E.sar.sort_index()[:50])); print('median value traded of the share (m SAR)', q(E.med / 1e6)); E['pmed'] = E.sar / E.med; print('order / median daily value, %', q(100 * E.pmed), ' at SAR 37,500:', q(100 * 37500 / E.med)); print('orders at 0.9% of the median or more:', round((E.pmed > .009).mean(), 3))
    for k, cols in (('1m', ['v1', 'v5', 'v15', 'v60']), ('5m', ['v5', 'v15', 'v60']), ('1h', ['v60'])):
        R = A[k]; R = R[(R.value > 0) & (R.vday > 0)].copy(); full = R.v0 > 0; R['miss'] = 1 - R.vall / R.vday; B = E.merge(R.drop(columns=['value', 'med', 'vwap', 'o', 'j']), on=['code', 'row'])
        for nm, X in (('all shares b2 may buy', R[full & R.uni]), ('b2 orders', B[B.v0 > 0])):
            print(k, nm, 'n', len(X), ' share of day volume, %: ', {c: q(100 * X[c] / X.vday) for c in cols}, 'not in any bar', q(100 * X.miss))
            if nm == 'b2 orders': print('    order as % of the value traded in the window:', {c: q(100 * X.sar / (X[c] / X.vday * X.value)) for c in cols}, ' order of SAR 37,500:', {c: q(3.75e6 / (X[c] / X.vday * X.value)) for c in cols})
            else: print('    1% of the median daily value as % of the window:', {c: q(X.med / (X[c] / X.vday * X.value)) for c in cols}, ' SAR 37,500:', {c: q(3.75e6 / (X[c] / X.vday * X.value)) for c in cols})
    R = A['5m']; z = R.groupby('day').v0.transform(lambda x: (x == 0).mean()) > .9; R['miss'] = 1 - R.vall / R.vday; f = R[R.uni & (R.vday > 0)]; z = z[f.index]; print('days on which Yahoo drops the first bar: volume in no bar', round(100 * f.miss[z].median(), 2), '% ; other days', round(100 * f.miss[~z].median(), 2), '% -> first 5 minutes with auction about', round(100 * (f.miss[z].median() - f.miss[~z].median()), 2), '% of a day')
    print('\n== 3. PRICE AFTER THE OPEN, % , positive = worse for the trader who comes later than the open')
    sg = lambda x, s: 100 * (np.where(s > 0, x, 1 / (1 + x) - 1))
    for s, nm in ((1, 'BUYS '), (-1, 'SALES')):
        X = E[E.side == s]; g = X.groupby('year')
        T_ = pd.DataFrame({'n': g.size(), 'open->day avg': g.apply(lambda x: s * 100 * x.vwap.mean()), 'market same day': g.apply(lambda x: s * 100 * x.m_vwap.mean()), 'excess': g.apply(lambda x: s * 100 * (x.vwap - x.m_vwap).mean()), 'se': g.apply(lambda x: 100 * se(x.vwap - x.m_vwap)), 'open->close excess': g.apply(lambda x: s * 100 * (x.close - x.m_close).mean()), 'gap last close->open': g.apply(lambda x: 100 * x.pc.mean()), 'gap excess': g.apply(lambda x: 100 * (x.pc - x.m_pc).mean()), 'open=day high': g.ishi.mean(), 'open=day low': g.islo.mean(), 'open=last close': g.eqpc.mean()})
        T_.loc['all'] = [len(X), s * 100 * X.vwap.mean(), s * 100 * X.m_vwap.mean(), s * 100 * (X.vwap - X.m_vwap).mean(), 100 * se(X.vwap - X.m_vwap), s * 100 * (X.close - X.m_close).mean(), 100 * X.pc.mean(), 100 * (X.pc - X.m_pc).mean(), X.ishi.mean(), X.islo.mean(), X.eqpc.mean()]; print(nm); print(T_.round(3).to_string())
    for k, cols in (('1h', ['h1', 'end60']), ('5m', ['avg5', 'avg15', 'avg60', 'end5', 'end60']), ('1m', ['avg1', 'avg5'])):
        R = A[k].copy(); M = R[R.uni].groupby('row')[cols].mean().add_prefix('m_').reset_index(); B = E.merge(R[['code', 'row', 'o', 'oday'] + cols], on=['code', 'row'], suffixes=('', '_y')).merge(M, on='row')
        for s, nm in ((1, 'buys '), (-1, 'sales')):
            X = B[B.side == s]; print(k, nm, 'n', len(X), {c: f"{s*100*(X[c]-1).mean():.3f} (same-day average share {s*100*(X['m_'+c]-1).mean():.3f}, excess {s*100*(X[c]-X['m_'+c]).mean():.3f} +- {100*se(X[c]-X['m_'+c]):.3f})" for c in cols})
        Z = R[R.uni]; print(k, 'random halal share-days', len(Z), {c: f'{100*(Z[c]-1).mean():.3f}' for c in cols})
        if k == '1h': print(B.assign(x=B.side * 100 * (B.h1 - 1), e=B.side * 100 * (B.h1 - B.m_h1)).groupby(['side', 'year'])[['x', 'e']].agg(['mean', 'sem', 'size']).round(3).to_string())
