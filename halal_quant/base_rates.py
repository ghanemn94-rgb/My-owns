"""How often does a scalp target get hit before its stop? Every halal stock-day 2015-2020, random long entries, versus the hit rate needed to break even / to earn 0.30% a day."""
import numpy as np, pandas as pd, numba as nb, lib, intra as I
@nb.njit(parallel=True, cache=True)
def go(X, rows, ms, tp, sl):
    n = len(rows); out = np.zeros((n, 3))
    for i in nb.prange(n):
        r, m = rows[i], ms[i]; p = X[r, m, 0]
        if np.isnan(p): out[i, 2] = -1; continue
        e, q, w = I.walk(X, r, m, p, p * (1 - sl), p * (1 + tp), np.nan, 389); out[i, 0] = w; out[i, 1] = q / p - 1; out[i, 2] = e - m
    return out
if __name__ == '__main__':
    D = lib.load(design=True); rng = np.random.default_rng(0); acc = {}
    for y in (2015, 2017, 2018, 2020):
        Y = I.year(y, D); ok = np.where(Y.el)[0]; rows = rng.choice(ok, 60000); ms = rng.integers(5, 330, 60000); X = Y.X[:]
        for tp, sl in ((.003, .003), (.005, .005), (.005, .0025), (.01, .005), (.01, .01), (.02, .01)): a = go(X, rows, ms, tp, sl); acc.setdefault((tp, sl), []).append(a[a[:, 2] >= 0])
        del X
    for (tp, sl), a in acc.items():
        a = np.vstack(a); w, g = a[:, 0], a[:, 1]; f = lambda net, c: (net + 2 * c / 1e4 + sl) / (tp + sl)
        print(f'target {tp:.2%} stop {sl:.2%} | hit target {np.mean(w==2):.1%} stop {np.mean(w==1):.1%} neither {np.mean(w==3):.1%} | mean gross {1e4*g.mean():5.1f} bp | median hold {np.median(a[:,2]):.0f} min | win rate needed to break even @2bp {f(0,2):.0%} @5bp {f(0,5):.0%} @10bp {f(0,10):.0%} | for +0.30% per round trip @5bp {f(.003,5):.0%}')
