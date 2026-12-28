"""Greedy choice of the ranking on 2010-16 only, then checked on 2017-20. Phase and size rules are varied outside the choice."""
from feats import *
import warnings, time; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); X, m = features(P, U); T, C = U.shape; m = np.nan_to_num(m); I = load_index(dates=P.dates).close.values; r = cc(P)
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; within = lambda b, n: roll(b[:, None].astype(float), n, 'max', 1)[:, 0] > 0
D1 = (s(m, 20) > .02) | within(m < -.05, 60); D2 = (s(m, 20) > .02) | within(s(m, 10) < -.12, 60)
R = {k: np.nan_to_num(rk(x, U), nan=.5) for k, x in X.items()}
tc = np.exp(np.cumsum(np.log1p(np.where(np.isfinite(r), r, 0)), 0)); mx = lambda n: lag(roll(tc, n, 'max')); rel5 = X['mom5'] - X['sector5']; ev = lambda M, n: np.nan_to_num(roll(M.astype(float), n, 'max', 1))
nh = tc > mx(250); R['ev first 250d high'] = ev(nh & (lag(roll(nh.astype(float), 60, 'sum')) == 0), 10); R['ev quiet 60d high'] = ev((tc > mx(60)) & (lag(rk(X['range20'], U)) < .3), 10); R['ev lag in top sector'] = ev((rk(X['sector5'], U) > .8) & (rel5 < -.03), 5); R['ev dip in leader'] = ev((rk(X['mom20'], U) > .8) & (X['near_high20'] < .92), 3)
R['ev value 5x'] = ev(X['value1_20'] > 5, 5); R['ev touched limit-up'] = ev((P.high >= P.up - .35 * P.tick) & ~P.lu_close, 5); R['ev sector 20d +10%'] = (X['sector20'] > .1).astype(float); R['ev gap rebound'] = ev((P.open / P.ref < .97) & (P.close / P.open > 1.03), 10)
iB = int(np.searchsorted(P.dates[P.i0:], SPLIT))
def run(q, D, n, hold, cost=.002, k=.6):
    q = np.where(U, q, np.nan); rn = pd.DataFrame(q).rank(axis=1, pct=True).values; off = np.repeat(~D[:, None], C, 1); ex = off | (~(rn > k) & U) if hold is None else off
    e = simulate_slots(P, np.where(D[:, None], q, np.nan), ex, slots=n, hold=hold or 10 ** 6, cost=cost)['equity']; N = len(e) - 1; f = lambda i, j: 100 * (np.exp(np.log(e[j] / e[i]) / (j - i)) - 1); return f(0, iB - 1), f(iB - 1, N), f(0, N), 100 * (e / np.maximum.accumulate(e) - 1).min()
nr = 0
for dn, D in (('up20|panic60', D1), ('up20|dd60', D2)):
    for n, hold in ((6, None), (12, None), (12, 20), (12, 10)):
        cur = np.zeros((T, C)); best = -9; path = []
        for step in range(6):
            tr = []
            for k, x in R.items():
                for sg in (1, -1): a = run(cur + sg * x + 1e-9 * R['medval'], D, n, hold); nr += 1; tr.append((a[0], k, sg, a))
            tr.sort(key=lambda z: -z[0]); a = tr[0]
            if a[0] < best + .002: break
            best = a[0]; cur = cur + a[2] * R[a[1]]; path.append(('+' if a[2] > 0 else '-') + a[1])
            print(f'{dn} n={n} hold={hold} step {step + 1}: {path}  2010-16 {a[3][0]:.3f}  2017-20 {a[3][1]:.3f}  all {a[3][2]:.3f} dd {a[3][3]:.0f}', flush=True)
print('runs', nr)
