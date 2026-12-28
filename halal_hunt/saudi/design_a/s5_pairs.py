"""Scan of all pairs of 'top or bottom fifth' conditions, inside three market phases. Found on 2010-16, checked on 2017-20.
Value of a pair: average gross return per session of an account that is spread over the qualifying shares and in cash when there are none."""
from feats import *
from numba import njit, prange
import warnings, numba; warnings.filterwarnings('ignore'); numba.set_num_threads(2)
P = load_panel(); U = universe(P); S = Study(P, U); X, m = features(P, U); T, C = U.shape
I = load_index(dates=P.dates).close.values; m20 = roll(m[:, None], 20, 'sum')[:, 0]; eem = ext('eem', P.dates); e60 = roll(eem[:, None], 60)[:, 0]; t50 = roll(I[:, None], 50)[:, 0]
ph = {'all': np.ones(T, bool), 'up': (m20 > .03), 'up+world': (m20 > .02) & (I > t50) & (eem > e60)}
names, Q = [], []
for k, x in X.items():
    R = rk(x, U)
    for nm, q in ((k + ' hi', R > .8), (k + ' lo', R <= .2)): names.append(nm); Q.append(q)
names.append('any'); Q.append(U.copy()); Q = np.array(Q); print(len(names), 'conditions')
@njit(parallel=True, cache=True)
def scan(Q, F, D, i0, i1, minn):
    K, T, C = Q.shape; A = np.zeros((K, K)); N = np.zeros((K, K)); V = np.zeros((K, K))
    for a in prange(K):
        for b in range(a, K):
            s = 0.; n = 0; v = 0.
            for t in range(i0, i1):
                if not D[t]: continue
                x = 0.; k = 0
                for c in range(C):
                    if Q[a, t, c] and Q[b, t, c] and F[t, c] == F[t, c]: x += F[t, c]; k += 1
                if k >= minn: s += x / k; v += (x / k) ** 2; n += 1
            A[a, b] = s; N[a, b] = n; V[a, b] = v
    return A, N, V
for pn, D in ph.items():
    for h in (1, 5, 10, 20):
        F = S.F[h]; r = []
        for i0, i1 in S.per:
            i1 = min(i1, T - h - 1); A, N, V = scan(Q, F, D, i0, i1, 2); n = (D[i0:i1]).sum(); r.append((A / h / (i1 - i0) * 100, N / n, A / np.maximum(N, 1) / h * 100))
        iu = np.triu_indices(len(names)); a, b = r[0][0][iu], r[1][0][iu]; ok = (r[0][1][iu] > .5) & (r[1][1][iu] > .5)
        o = np.argsort(-np.where(ok, a, -9))[:8]; c = np.corrcoef(a[ok], b[ok])[0, 1]
        print(f'\n== phase {pn}, hold {h}: EW universe {r[0][0][-1, -1]:.3f} / {r[1][0][-1, -1]:.3f} % per session incl. idle days; pairs {ok.sum()}, corr of the two parts {c:.2f}; median of the 50 best in part 1: {np.median(a[np.argsort(-np.where(ok, a, -9))[:50]]):.3f} then {np.median(b[np.argsort(-np.where(ok, a, -9))[:50]]):.3f}; max with hindsight over both parts {np.where(ok, (a * 1704 + b * 1000) / 2704, -9).max():.3f}')
        for k in o: print(f'   {names[iu[0][k]]:20s} & {names[iu[1][k]]:20s} {a[k]:.3f} -> {b[k]:.3f}   on active days {r[0][2][iu][k]:.3f} -> {r[1][2][iu][k]:.3f}')
        w = np.argsort(-np.where(ok, np.minimum(a, b), -9))[:6]; print('   best worst-part:')
        for k in w: print(f'   {names[iu[0][k]]:20s} & {names[iu[1][k]]:20s} {a[k]:.3f} -> {b[k]:.3f}   on active days {r[0][2][iu][k]:.3f} -> {r[1][2][iu][k]:.3f}', flush=True)
