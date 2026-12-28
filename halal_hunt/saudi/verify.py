"""Check of the finished design panel against other public sources: the official Tadawul file (to 2020-04-23) and Yahoo.
25 random share-days and 10 capital events (fixed seed), then the same comparison over every share-day."""
import os, sys, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *; from clean import yahoo_raw
P = load_panel(); T_ = pd.read_pickle(ROOT + '/tadawul_official.pkl').set_index(['code', 'date']).sort_index(); T, C = P.close.shape; rng = np.random.default_rng(2026); D = pd.DatetimeIndex(P.dates)
Y = {int(c): yahoo_raw(int(c)) for c in P.codes}; Y = {c: y[y.volume > 0].drop_duplicates('date').set_index('date') for c, y in Y.items() if y is not None}
# returns are compared (close to close, and open/high/low against the close), because the sources use different adjustment bases
def official(j, t):
    c = int(P.codes[j]); k = (c, D[t])
    return T_.loc[k] if k in T_.index and T_.loc[k].v > 0 and T_.loc[k].o > 0 else None
print('A. 25 random share-days: bar shape and value traded'); n = 0; bad = 0; out = []
cell = np.argwhere(P.tradable[P.i0:]) ; cell[:, 0] += P.i0
for t, j in cell[rng.permutation(len(cell))]:
    c = int(P.codes[j]); b = np.array([P.open[t, j], P.high[t, j], P.low[t, j]]) / P.close[t, j]; o = official(j, t); src = 'official'; tol = .0035
    if o is not None: q = np.array([o.o, o.h, o.l]) / o.c; v = o.val; tol = max(tol, .012 / o.c)
    elif c in Y and D[t] in Y[c].index and D[t] >= pd.Timestamp('2013-07-01'): o = Y[c].loc[D[t]]; q = np.array([o.open, o.high, o.low]) / o.close; v = o.volume * o.close; src = 'yahoo'
    else: continue
    e = np.abs(b / q - 1).max(); ev = abs(P.value[t, j] / v - 1); good = e < tol and ev < (.002 if src == 'official' else .03); bad += not good; n += 1
    out.append((c, str(D[t].date()), src, round(100 * e, 3), round(100 * ev, 3), 'ok' if good else 'DIFFERS'))
    if n == 25: break
print(pd.DataFrame(out, columns=['code', 'date', 'source', 'max price diff %', 'value diff %', 'result']).to_string(index=False)); print('differ:', bad, 'of 25')
print('B. 10 capital events: move over the event in the panel against Yahoo'); B = pd.read_csv(ROOT + '/rawbreaks.csv'); out = []
E = []
for c, y in Y.items():
    for e in json.load(open(f'{ROOT}/raw_yahoo/{c}.ev.json')):
        if e['kind'] == 'split' and pd.to_datetime(e['t'], unit='s') > pd.Timestamp('2013-07-01'): E.append((c, pd.to_datetime(e['t'] + 10800, unit='s').normalize(), e['num'] / e['den']))
for i in rng.permutation(len(E)):
    c, d, f = E[i]; j = P.pos[c] if c in P.pos else None
    if j is None: continue
    t = int(np.searchsorted(D, d)); t0 = t - 1
    while t < T and not P.traded[t, j]: t += 1
    while t0 > 0 and not P.traded[t0, j]: t0 -= 1
    if t >= T or t0 <= 0 or D[t] not in Y[c].index or D[t0] not in Y[c].index or not P.main[t0, j]: continue
    y = Y[c]; a = P.close[t, j] / P.close[t0, j] - 1; b = (y.close[D[t]] / y.f[D[t]]) / (y.close[D[t0]] / y.f[D[t0]]) - 1; k = B[(B.code == c) & (np.abs((pd.to_datetime(B.date) - d).dt.days) < 100) & (B.kind != 'end') & (np.abs(B.g - 1) > 1e-6)]
    out.append((c, str(d.date()), round(f, 4), round(float(k.g.iloc[0]), 4) if len(k) else np.nan, round(100 * a, 2), round(100 * b, 2), 'ok' if abs(a - b) < (.010 if D[t] < pd.Timestamp('2018-05-27') else .004) else 'DIFFERS'))      # before 27 May 2018 Yahoo's close is the last trade, the official close is an average
    if len(out) == 10: break
print(pd.DataFrame(out, columns=['code', 'date', 'ratio Yahoo', 'ratio from tick grid', 'move panel %', 'move Yahoo %', 'result']).to_string(index=False))
print('C. all share-days, close to close returns (fraction that differs by more than 0.5%)'); res = {}
for nm in ('official', 'yahoo'):
    X = np.full((T, C), np.nan)
    for j, c in enumerate(P.codes):
        c = int(c)
        if nm == 'official' and c in T_.index.get_level_values(0): z = T_.loc[c]; z = z[(z.v > 0) & (z.c > 0)].c
        elif nm == 'yahoo' and c in Y: z = Y[c].close / Y[c].f
        else: continue
        X[:, j] = z[~z.index.duplicated()].reindex(D).values
    m = P.tradable; a = np.where(m, P.close, np.nan); r1 = a[1:] / a[:-1] - 1; r2 = X[1:] / X[:-1] - 1; ok = np.isfinite(r1) & np.isfinite(r2); e = np.abs(r1 - r2) > np.maximum(.005, .012 / np.where(X[1:] > 0, X[1:], 1)); yr = D.year.values[1:]
    print(nm, {int(q): (int(ok[yr == q].sum()), round(float((e & ok)[yr == q].sum() / max(1, ok[yr == q].sum())), 4)) for q in range(2010, 2021)})
    res[nm] = (e & ok)
    if nm == 'official': w = np.argwhere(e & ok); w = w[D.year.values[w[:, 0] + 1] >= 2010]; print('   official: cases', [(int(P.codes[j]), str(D[t + 1].date()), round(100 * float(r1[t, j]), 1), round(100 * float(r2[t, j]), 1)) for t, j in w[:40]], len(w))
    else: w = np.argwhere(e & ok & (yr == 2020)[:, None] & (D[1:] > pd.Timestamp('2020-04-23'))[:, None]); print('   yahoo after 2020-04-23: cases', len(w), pd.Series(P.codes[w[:, 1]]).value_counts().head(8).to_dict(), pd.Series(D[w[:, 0] + 1].astype(str)).value_counts().head(8).to_dict())
