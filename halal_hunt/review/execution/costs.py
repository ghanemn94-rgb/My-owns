"""Step 3 (is the open odd?) and step 4 (tick, spread, own price effect). After the result; checks only."""
from tables import *
import glob
q5 = lambda x: f"{x.quantile(.25):.3f} | {x.median():.3f} | {x.quantile(.75):.3f}"
sel = np.zeros((T, C), bool); r0 = int(E.row.min()); X = U[:-1] & P.tradable[1:] & np.isfinite(P.open[1:]); X = np.vstack([np.zeros((1, C), bool), X]); X[:r0] = False; r, c = np.nonzero(X)
Z = pd.DataFrame(dict(row=r, j=c, pc=P.open[r, c] / P.close_ff[r - 1, c] - 1, vw=P.vwap[r, c] / P.open[r, c] - 1, hi=P.open[r, c] >= P.high[r, c] * (1 - 1e-6), lo=P.open[r, c] <= P.low[r, c] * (1 + 1e-6))); Z = Z[abs(Z.pc) < .12]
Z['d'] = Z.vw - Z.groupby('row').vw.transform('mean'); Z['g'] = Z.pc - Z.groupby('row').pc.transform('mean')
print('all shares b2 may buy: share-days', len(Z), 'open=high', round(Z.hi.mean(), 3), 'open=low', round(Z.lo.mean(), 3), 'open=last close', round((abs(Z.pc) < 1e-6).mean(), 3), 'open to day average %', round(100 * Z.vw.mean(), 3))
b = np.polyfit(Z.g, Z.d, 1); print('all shares: of an opening gap against the market, part taken back by the day average:', round(-b[0], 3))
E['d'] = E.vwap - E.m_vwap; E['g'] = E.pc - E.m_pc
bins = [-1, -.01, -.003, .003, .01, 1]; lab = ['open 1%+ low', '0.3-1% low', 'near', '0.3-1% high', '1%+ high']; Z['b'] = pd.cut(Z.g, bins, labels=lab); E['b'] = pd.cut(E.g, bins, labels=lab)
o = pd.DataFrame({'all n%': 100 * Z.b.value_counts(normalize=True), 'all, open to day avg': 100 * Z.groupby('b', observed=False).d.mean()})
for s, n in ((1, 'buys'), (-1, 'sales')): x = E[E.side == s]; o[n + ' n%'] = 100 * x.b.value_counts(normalize=True); o[n + ', open to day avg'] = 100 * x.groupby('b', observed=False).d.mean()
print('opening gap against the market of the day, and the later move against the market (%, plain sign)'); print(o.loc[lab].round(3).to_string())
B = E[E.side == 1]; z = B.d - np.polyval(b, B.g); print('buys: open to day average beyond market', round(100 * B.d.mean(), 3), ' of which explained by the usual gap reversal', round(100 * np.polyval(b, B.g).mean(), 3), ' rest', round(100 * z.mean(), 3), '+-', round(100 * se(z), 3))
g0 = (E.eqpc).values; print('buys where open = last close:', g0[E.side == 1].mean().round(3), 'open to avg excess', round(100 * B.d[B.eqpc].mean(), 3), ' others', round(100 * B.d[~B.eqpc].mean(), 3))
print('average of the worst-of-two penalty, % a side: buys', round(100 * np.maximum(B.vwap, 0).mean(), 3), 'sales', round(100 * np.maximum(1 - 1 / (1 / (1 + E[E.side == -1].vwap)), 0).mean(), 3), '; for all shares buys', round(100 * np.maximum(Z.vw, 0).mean(), 3), 'sales', round(100 * np.maximum(-Z.vw, 0).mean(), 3))
# leg by leg: gross trade = entry day open->avg, rest
print('mean gross trade %', round(100 * ((t.got / .998) / (t.paid / 1.002) - 1).mean(), 3), ' open to day average on the entry day', round(100 * B.vwap.mean(), 3))
print('\n== 4. COST PARTS'); per = np.where(P.dates[E.row] < np.datetime64('2025-06-29'), '2021-Jun 2025', 'after new ticks')
P.tick[np.isclose(P.tick, 0)] = np.nan; rl = E.nominal; tk1 = np.select([rl < 10, rl < 25, rl < 50, rl < 100], [.01, .02, .05, .1], .2); tk2 = np.select([rl < 25, rl < 50, rl < 100, rl < 250, rl < 500], [.01, .02, .05, .1, .2], .5); E['tk'] = np.where(per == 'after new ticks', tk2, tk1) / rl
print('tick as % of the price (25% | 50% | 75%):', {k: q5(100 * E.tk[per == k]) for k in np.unique(per)}, 'means', {k: round(100 * E.tk[per == k].mean(), 3) for k in np.unique(per)})
ro = []
for f in glob.glob(TMP + '/1m/*.csv'):
    k = int(os.path.basename(f)[:-4]); d = bars(f); d = d[(d.m >= 5) & (d.volume > 0)]
    if k not in pos or not U[-9:, pos[k]].any(): continue
    x = np.log(d.close).groupby(d.day).diff(); cv = pd.concat([x, x.groupby(d.day).shift()], axis=1).dropna(); cc = cv.cov().iloc[0, 1]; pr = P.raw_close[-1, pos[k]]; tt = np.select([pr < 25, pr < 50, pr < 100, pr < 250, pr < 500], [.01, .02, .05, .1, .2], .5) / pr
    ro.append((k, 200 * np.sqrt(max(-cc, 0)), 100 * tt, np.nanmedian(P.med20[-9:, pos[k]]) / 1e6))
ro = pd.DataFrame(ro, columns=['code', 'roll', 'tick', 'med']); ro['bk'] = pd.cut(ro.med, [0, 5, 10, 20, 50, 1e5]); print('spread from 1-minute bars (Roll), last 7 sessions, full spread %'); print(ro.groupby('bk', observed=True)[['roll', 'tick']].median().assign(n=ro.groupby('bk', observed=True).size()).round(3).to_string(), '\nall', ro[['roll', 'tick']].median().round(3).to_dict())
rr = np.log(P.close_ff[1:] / P.close_ff[:-1]); sd = pd.DataFrame(np.vstack([np.full((1, C), np.nan), rr])).rolling(60, min_periods=40).std().values; E['sd'] = sd[E.row - 1, E.j]
for nm, qv in (('b2 orders as simulated', E.sar), ('SAR 37,500', 37500.), ('SAR 60,000', 60000.)): x = 100 * E.sd * np.sqrt(qv / E.med); print('own price effect, square-root rule (daily move x root of order/day value) % :', nm, q5(x), 'mean', round(x.mean(), 3), '; half of it', round(x.mean() / 2, 3))
print('daily move of the shares %', q5(100 * E.sd))
R = pd.read_pickle(TMP + '/A.pkl')['1m']; R = R.copy(); m = lambda dd: R[(R.day == dd) & R.uni]; x = m('2026-12-21'); print('\n2026-12-21, first minute dropped in the 1-minute bars: volume in no bar = opening auction + first minute + closing auction + trade at last, % of day', q((1 - x.vall / x.vday) * 100), 'n', len(x))
for dd in sorted(R.day.unique()): x = m(dd); print(pd.Timestamp(dd).date(), 'first minute %', q(100 * x.v1 / x.vday), ' in no bar %', q(100 * (1 - x.vall / x.vday)))
