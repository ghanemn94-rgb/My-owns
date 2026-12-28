"""Deciles by feature: forward return (raw and against the equal-weight universe), by market phase."""
from feats import *
import warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); X, m = features(P, U); T, C = U.shape
m20 = roll(m[:, None], 20, 'sum')[:, 0]; up = m20 > .03; I = load_index(dates=P.dates).close.values
def nw(d, h):
    d = d[np.isfinite(d)]; e = d - d.mean(); v = (e ** 2).sum()
    for L in range(1, h): v += 2 * (1 - L / h) * (e[L:] * e[:-L]).sum()
    return d.mean(), d.mean() * len(d) / np.sqrt(max(v, 1e-12))
hs = (1, 5, 10, 20); print(f'{"feature":14s} ' + ''.join(f'| {p} h={h}: top10% bottom10% ' for p in ('A', 'B') for h in hs)); print('up-phase (EW 20d sum > 3%) raw return of top/bottom decile in the second line; share of days', [round(up[a:b].mean(), 2) for a, b in S.per])
for k, x in X.items():
    R = rk(x, U); l1, l2 = f'{k:14s} ', f'{"  in up phase":14s} '
    for a, b in S.per:
        for h in hs:
            for Q in (R > .9, R <= .1):
                f = np.nanmean(np.where(Q, S.A[h], np.nan), 1)[a:b]; mu, t = nw(f, h); l1 += f'{100 * mu / h:6.3f}({t:4.1f})'
                g = np.nanmean(np.where(Q, S.F[h], np.nan), 1)[a:b][up[a:b]]; l2 += f'{100 * np.nanmean(g) / h:6.3f}      '
            l1 += '|'; l2 += '|'
    print(l1); print(l2, flush=True)
