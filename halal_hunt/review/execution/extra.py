"""Three more checks after the result: (1) is the break in 2024 larger than the best of five possible breaks by chance, (2) the first minutes after the open for the five best scores of every day of the last 60 days
(more cases than the 39 real buys), (3) first-hour figures on days whose hourly open equals the panel open."""
from sims import *
import tables as TB
L = pd.read_csv(H + '/results/sealed_saudi_daily.csv', index_col=0, parse_dates=True); lr = lambda s: np.diff(np.log(np.r_[lib.CAPITAL, s.values])); r = 100 * lr(L.iloc[:, 0]); x = r - 100 * lr(L['equal-weight halal basket']); yy = L.index.year.values; cut = [int((yy < k).sum()) for k in range(2022, 2027)]; rng = np.random.default_rng(3)
def mx(v): sd = v.std(); return [(v[c:].mean() - v[:c].mean()) / (sd * np.sqrt(1 / c + 1 / (len(v) - c))) for c in cut]
for nm, v in (('b2', r), ('b2 minus basket', x)):
    t0 = np.array(mx(v)); n = len(v); Lb = 20; hits = [0, 0, 0]
    for _ in range(4000):
        w = np.concatenate([v[i:i + Lb] for i in rng.integers(0, n - Lb, n // Lb + 1)])[:n]; z = np.array(mx(w)); hits[0] += abs(z).max() >= abs(t0).max(); hits[1] += abs(z[2]) >= abs(t0[2]); hits[2] += z.min() <= t0.min()
    print(nm, 'break at each new year, t', t0.round(2), '| chance of a break as large at ANY new year', hits[0] / 4000, '| at 2024 fixed', hits[1] / 4000)
A5 = pd.read_pickle(TMP + '/A.pkl')['5m']; st = S[0]; UU = lib.universe(P, 3.75e6); se = lambda v: v.std() / np.sqrt(len(v)); cols = ['avg5', 'avg15', 'avg60', 'end60']; rows = []; Rk = {}
for n in (5, 20):
    got = []
    for row, g in A5[A5.uni].groupby('row'):
        s = np.where(np.isfinite(st[row - 1]) & (UU[row - 1]), G.score[row - 1] + .0008 * G.state[row - 1], np.nan); k = np.flatnonzero(np.isfinite(s)); k = k[np.argsort(-s[k])[:n]]; m = g[cols].mean()
        if len(k): q = g[g.j.isin(k)][cols].mean() - m; got.append(q)
    B = pd.DataFrame(got).dropna(); print(f'{n} best scores of each day, {len(B)} days, open to later average beyond the market, %:', {c: f'{100*B[c].mean():.3f} +- {100*se(B[c]):.3f}' for c in cols})
A1 = pd.read_pickle(TMP + '/A.pkl')['1h']; A1['ok'] = abs(A1.o / A1.oday - 1) < 5e-4; m = A1[A1.uni].groupby('row').h1.mean(); B = TB.E.merge(A1[['code', 'row', 'h1', 'ok']], on=['code', 'row']); B['e'] = B.side * 100 * (B.h1 - m.reindex(B.row).values)
print('b2 orders, first hour beyond market, only days with matching opens:', B[B.ok].groupby('side').e.agg(['mean', 'sem', 'size']).round(3).to_dict('index'))
# same for the 5 best scores on the hourly data, 2024-26, by year
got = []
for row, g in A1[A1.uni].groupby('row'):
    s = st[row - 1]; k = np.flatnonzero(np.isfinite(s)); k = k[np.argsort(-s[k])[:5]]
    if len(k): w = g[g.j.isin(k)]; got.append((D.year[row], 100 * (w.h1.mean() - g.h1.mean()), 100 * (w.vwap.mean() - g.vwap.mean()), 100 * (w.end60.mean() - g.end60.mean())))
B = pd.DataFrame(got, columns=['year', 'first hour avg', 'day avg', 'end of hour']); print('five best scores a day, beyond market %'); print(B.groupby('year').agg(['mean', 'sem']).round(3).to_string()); print('all', B.drop(columns='year').agg(['mean', 'sem']).round(3).to_string())
e, R0 = sim(B2=H1, mode=2, a=a24); print('2024-26 share of buy value that needs money from the same auction', round(1 - R0[7][1] / R0[7][0], 3))
