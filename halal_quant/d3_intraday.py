"""Design pass 3 (2015-2020 only): overnight and opening-range edges, measured per trade in basis points before and after costs (long-only, unlevered)."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); from lib import *; import strategies as S
D = load(design=True); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2015-01-01')); E = D['elig']; Ey = np.vstack([np.zeros((1, E.shape[1]), bool), E[:-1]]); T = len(d); nxt = lambda a: np.vstack([a[1:], np.full((1, a.shape[1]), np.nan)]); cost = D['cost'] * 1e4
def book(sc, r, c, n, tag):
    """each day: top-n by sc, equal 1/n slots (empty slots stay in cash); r = gross return, c = per-side cost (bp)."""
    k = pd.DataFrame(np.where(np.isfinite(r) & np.isfinite(sc), -sc, np.nan)).rank(axis=1, method='first').values <= n; g = np.where(k, r, 0.)[t0:]; cc = np.where(k, c, 0.)[t0:]; m = k[t0:]; day = g.sum(1) / n; f = lambda q: 252 * np.log1p(np.clip(day - q * 2 * cc.sum(1) / n / 1e4, -.99, None)).mean() * 100
    x = r[t0:][m]; net = day - 2 * cc.sum(1) / n / 1e4; print(f'{tag:34s} n={n:2d} trades/day {m.sum(1).mean():5.1f} | gross bp/trade {x.mean()*1e4:7.1f} (t={x.mean()/x.std()*len(x)**.5:5.1f}) | r-trip cost bp {2*cc[m].mean():5.1f} | log-CAGR gross {f(0):7.1f}% net {f(1):7.1f}% net@2x {f(2):7.1f}% | net Sharpe {net.mean()/net.std()*252**.5:5.2f} | 15-17 {252*net[:755].mean()*100:6.1f} 18-20 {252*net[755:].mean()*100:6.1f}')
print('--- overnight: buy 15:50 print, sell next open (signal uses data to 15:50)')
on = nxt(D['o']) / D['p1550'] - 1; on[~E] = np.nan; pc = D['pc']; day = D['p1550'] / pc - 1; intr = D['p1550'] / D['o'] - 1; mom = S.RK(D, 126); lagm = lag(mom); x = D['v'] / lag(S.AV(D, 50)); g = D['o'] / pc - 1
base = on[t0:][np.isfinite(on[t0:])]; oc = (D['c'] / D['o'] - 1); oc = np.where(Ey, oc, np.nan)[t0:]; print('all eligible: overnight mean bp %.2f, open-to-close mean bp %.2f' % (np.nanmean(base) * 1e4, np.nanmean(oc) * 1e4))
for n in (5, 20): book(lagm, on, cost, n, 'ON 6m winners'); book(np.where(day > .05, day, np.nan), on, cost, n, 'ON day gainers >5%'); book(np.where(day < -.05, -day, np.nan), on, cost, n, 'ON day losers >5%'); book(np.where((g > .05) & (D['p1550'] > D['o']), x, np.nan), on, cost, n, 'ON gap>5% & strong (EP close)')
print('--- opening range breakouts (buy stop at range high, stop at range low, exit at close); cost = spread/fees per side + 5 bp stop-order slippage per side')
for k in (5, 30):
    e, xx = D[f'orb{k}_e'], D[f'orb{k}_x']; r = xx / e - 1; rv = D[f'orv{k}'] / lag(sma(D[f'orv{k}'], 14)); up = D['p0935' if k == 5 else 'p1000'] > D['o']; el = Ey & np.isfinite(D[f'orh{k}'])
    r0 = np.where(el & np.isfinite(r), r, np.where(el, 0., np.nan)); c0 = np.where(np.isfinite(r), cost + 5, 0.)
    for n in (5, 20):
        book(np.where(el & (rv > 1), rv, np.nan), r0, c0, n, f'ORB{k} rel-vol'); book(np.where(el & (rv > 2) & up, rv, np.nan), r0, c0, n, f'ORB{k} rel-vol>2, green'); book(np.where(el & (g > .04) & (rv > 2), rv, np.nan), r0, c0, n, f'ORB{k} gap>4% rel-vol>2'); book(np.where(el & (rv > 2), lagm, np.nan), r0, c0, n, f'ORB{k} momentum & rel-vol>2')
print('--- gap day intraday: buy 10:00 print, sell close'); r = D['c'] / D['p1000'] - 1; rv = D['orv30'] / lag(S.AV(D, 50)); r[~Ey] = np.nan
for n in (5, 20): book(np.where((g > .05) & (rv > .3), rv, np.nan), r, cost + 5, n, 'gap>5% up, hold to close'); book(np.where((g < -.05) & (rv > .3), rv, np.nan), r, cost + 5, n, 'gap<-5% reversal'); book(np.where((g > .02) & (lagm > .9), g, np.nan), r, cost + 5, n, 'leaders gap>2%')
