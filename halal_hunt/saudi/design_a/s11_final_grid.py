"""Overlays (Ramadan end, days after Eid, closures), concentration, daily-turnover ceiling at zero cost, then neighbourhoods of three finalists."""
from feats import *
import warnings, itertools; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); X, m = features(P, U); T, C = U.shape; m = np.nan_to_num(m); r = cc(P)
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; within = lambda b, n: roll(b[:, None].astype(float), n, 'max', 1)[:, 0] > 0
R = {k: np.nan_to_num(rk(x, U), nan=.5) for k, x in X.items()}; v5 = np.nan_to_num(roll((X['value1_20'] > 5).astype(float), 5, 'max', 1))
SC = {'cheap+beta': 2 - R['price'] + R['beta60'], 'wide range, no surge': R['range60'] - v5, 'quiet+old+range': R['range60'] + R['age'] - R['value5_60'], 'cheap+beta+range, no surge': 1 - R['price'] + R['beta60'] + R['range60'] - v5, 'cheap+beta+sector20+range-quiet': 1 - R['price'] + R['beta60'] + R['range60'] + R['sector20'] - R['value5_60']}
iB = int(np.searchsorted(P.dates[P.i0:], SPLIT)); N0 = 0
def run(q, D, n=12, k=.6, UU=U, cost=.002, **kw):
    global N0; N0 += 1; q = np.where(UU, q, np.nan); rn = pd.DataFrame(q).rank(axis=1, pct=True).values; ex = np.repeat(~D[:, None], C, 1) | (~(rn > k) & UU)
    A = simulate_slots(P, np.where(D[:, None], q, np.nan), ex, slots=n, cost=cost, **kw); e = A['equity']; N = len(e) - 1; f = lambda i, j: 100 * (np.exp(np.log(e[j] / e[i]) / (j - i)) - 1); return f(0, iB - 1), f(iB - 1, N), f(0, N), 100 * (e / np.maximum.accumulate(e) - 1).min(), len(A['trades'])
def phase(n=20, z=.02, pz=-.05, pw=60): return (s(m, n) > z) | within(m < pz, pw)
D0 = phase(); fm = lambda a: f'{a[0]:.3f} {a[1]:.3f} all {a[2]:.3f} dd {a[3]:.0f} trades {a[4]}'
ram_end = np.array(['2010-09-09', '2011-08-29', '2012-08-18', '2013-08-07', '2014-07-27', '2015-07-16', '2016-07-05', '2017-06-24', '2018-06-14', '2019-06-03', '2020-05-23'], 'datetime64[D]'); late, post = np.zeros(T, bool), np.zeros(T, bool)
for x in ram_end: j = np.searchsorted(P.dates, x, 'right'); late[j - 8:j - 1] = 1; post[j - 1:j + 9] = 1
print('--- overlays and concentration')
for k, q in SC.items():
    print(k, '| base', fm(run(q, D0)), '| + end of Ramadan and 10 after Eid', fm(run(q, D0 | late | post)), '| only up20', fm(run(q, s(m, 20) > .02)))
    print('     slots', {n: round(run(q, D0, n)[2], 3) for n in (1, 2, 3, 4, 6, 8, 10, 12, 15, 20, 30)}, ' small account 50k SAR', round(run(q, D0, capital=5e4)[2], 3), ' 20k SAR n=3', round(run(q, D0, 3, capital=2e4)[2], 3))
print('--- zero cost, hold one day (ceiling of daily turnover)')
for nm, q in (('closed at high', R['clv']), ('closed at high + 60d residual', R['clv'] + R['resid60']), ('closed at high + 120_20 momentum', R['clv'] + R['mom120_20']), ('closed above day average + range60', R['gap_vwap'] + R['range60'])):
    for pn, D in (('always', np.ones(T, bool)), ('EW>10avg', np.cumsum(m) > roll(np.cumsum(m)[:, None], 10)[:, 0]), ('last day up', m > 0)):
        o = []
        for n in (6, 12):
            for cost in (0., .002): e = simulate_slots(P, np.where(U & D[:, None], q, np.nan), None, slots=n, hold=1, cost=cost)['equity']; N0 += 1; o.append(round(100 * (np.exp(np.log(e[-1] / e[0]) / (len(e) - 1)) - 1), 3))
        print(f'   {nm:36s} {pn:9s} n=6 zero/base cost {o[0]} {o[1]}   n=12 {o[2]} {o[3]}')
print('--- neighbourhoods: 60 random settings each'); rg = np.random.default_rng(5); UM = {v: universe(P, v) for v in (1e6, 2e6, 5e6)}
sets = [dict(n=int(rg.choice([15, 20, 25, 30])), z=float(rg.choice([.01, .02, .03])), pz=float(rg.choice([-.04, -.05, -.06])), pw=int(rg.choice([40, 60, 80])), slots=int(rg.choice([6, 8, 12, 16])), k=float(rg.choice([.5, .6, .7, .8])), v=float(rg.choice([1e6, 2e6, 5e6]))) for _ in range(60)]
for k, q in SC.items():
    Z = np.array([run(q, phase(z['n'], z['z'], z['pz'], z['pw']), z['slots'], z['k'], UM[z['v']])[:4] for z in sets]); print(f'{k:34s} median A {np.median(Z[:, 0]):.3f} B {np.median(Z[:, 1]):.3f} all {np.median(Z[:, 2]):.3f}  10%-90% {np.percentile(Z[:, 2], 10):.3f}-{np.percentile(Z[:, 2], 90):.3f} max {Z[:, 2].max():.3f}  dd {np.median(Z[:, 3]):.0f}', flush=True)
print('runs', N0)
