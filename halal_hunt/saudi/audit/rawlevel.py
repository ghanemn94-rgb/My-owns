"""Is the as-traded level right? Share of opens, highs and lows on the exchange tick grid, and known year-end closes. Then a2 without the price level or with a noisy one."""
from aud import *
import rules_a
D = load(); U = univ(D); k = D.raw / D.close; yr = D.dates.astype('datetime64[Y]').astype(int) + 1970; new = D.dates >= np.datetime64('2017-06-04'); hit = np.full((D.T, D.C), np.nan); s = np.zeros((D.T, D.C)); p = np.zeros((D.T, D.C))
def tk(p, n): return np.where(n, np.where(p < 9.9999, .01, np.where(p < 24.9999, .02, np.where(p < 49.9999, .05, np.where(p < 99.9999, .1, .2)))), np.where(p < 25.0001, .05, np.where(p < 50.0001, .1, .25)))
for x in (D.open, D.high, D.low): v = x * k; t = tk(v, new[:, None]); d = np.abs(v / t - np.round(v / t)) * t; s += np.where(np.isfinite(v), d < np.maximum(.006 * np.maximum(k, 1), .0021), 0); p += np.isfinite(v)
q = np.where(U, s / np.maximum(p, 1), np.nan); print('share of prices on the grid, by year', {int(y): round(float(np.nanmean(q[yr == y])), 3) for y in range(2010, 2021)})
b = [(int(D.codes[c]), int(y), round(float(np.nanmean(q[yr == y, c])), 2)) for c in range(D.C) for y in range(2010, 2021) if np.isfinite(q[yr == y, c]).sum() > 60 and np.nanmean(q[yr == y, c]) < .7]; print('code-years below 70%:', len(b), b[:60])
for c, d_, v in ((2010, '2010-12-29', 104.75), (1120, '2010-12-29', 83.0), (7010, '2010-12-29', 42.6), (2010, '2015-12-31', 76.6), (2280, '2019-12-31', 49.5), (2010, '2019-12-31', 93.9), (1120, '2019-12-31', 65.4)):
    t = int(np.searchsorted(D.dates, np.datetime64(d_), 'right') - 1); j = int(np.flatnonzero(D.codes == c)[0]); print(c, d_, 'recalled about', v, 'panel', str(D.dates[t]), round(float(D.raw[t, j]), 2))
S = rules_a.signals(D, 'a2'); print('a2', np.round(split(D, account(D, S[0], S[1], 12)), 4)); r0 = D.raw; z = []
for i in range(10): D.raw = r0 * np.exp(np.random.default_rng(i).normal(0, .2, D.C))[None, :]; S = rules_a.signals(D, 'a2'); z.append(split(D, account(D, S[0], S[1], 12)))
print('a2 with a price level that is wrong by a random 20% for each share: median', np.median(z, 0).round(4), 'min', np.min(z, 0).round(4))
