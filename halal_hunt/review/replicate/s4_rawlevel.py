"""Is the as-traded price level of 2021-2026 (raw) right? It feeds the facts 'price' and the tick, and the limit prices. Test: raw opens and closes must lie on the exchange's tick grid.
A share whose later split is missing from Yahoo's list would show a level that already knows the split. usage: python3 s4_rawlevel.py"""
from aud import *
D = load(); a = D.i1; k = D.raw / D.close; T3 = np.datetime64('2025-06-29')
def tick(p, new): return np.where(new, np.select([p < 24.9999, p < 49.9999, p < 99.9999, p < 249.999, p < 499.999], [.01, .02, .05, .1, .2], .5), np.select([p < 9.9999, p < 24.9999, p < 49.9999, p < 99.9999], [.01, .02, .05, .1], .2))
U = univ(D); new = np.repeat((D.dates >= T3)[:, None], D.C, 1); O = D.open * k; x = np.stack([D.open * k, D.high * k, D.low * k]); t = tick(x, new[None]); off = np.abs(x / t - np.round(x / t)) * t > np.maximum(.12 * t, 2e-4 * x); ok = U.copy(); ok[:a] = False
y = D.dates.astype('datetime64[Y]').astype(int) + 1970; o2 = off.sum(0) >= 2
print('universe rows 2021+ with two of open/high/low off the tick grid: %.3f%%' % (100 * o2[ok].mean()), {int(v): round(100 * float(o2[ok & (y == v)[:, None]].mean()), 2) for v in range(2021, 2027)})
r = []
for c in range(D.C):
    m = ok[:, c]
    if m.sum() > 20: r.append((int(D.codes[c]), D.name[c][:30], int(m.sum()), 100 * o2[m, c].mean(), float(np.nanmin(k[m, c])), float(np.nanmax(k[m, c]))))
r = pd.DataFrame(r, columns='code name rows off_pct k_min k_max'.split()).sort_values('off_pct', ascending=False); print(r.head(45).round(3).to_string()); r.to_csv(TMP + '/rawlevel.csv', index=False)
