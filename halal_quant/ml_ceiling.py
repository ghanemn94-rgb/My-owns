"""Model-based ceiling for scalping: how much of the next 5/15/30/60/to-close return can OHLCV history predict? Gradient boosting trained on 2015-2018, scored on 2019-2020 (design years only).
Snapshot every 15 minutes for every halal stock-day; decision at the close of bar m, trade at the open of bar m+1, exit at the open of bar m+1+h (or the close)."""
import sys, numpy as np, pandas as pd, numba as nb, lib, intra as I
MS = np.arange(4, 376, 15); HZ = [5, 15, 30, 60, 999]
FN = ['r1', 'r5', 'r15', 'r30', 'r60', 'dopen', 'dvwap', 'gap', 'dhigh', 'dlow', 'rng', 'relvol', 'vol5', 'atrp', 'ladv', 'lmc', 'mom6', 'd20', 'd50', 'd200', 'tod', 'm_r15', 'm_dopen', 'spyup', 'streak']
@nb.njit(parallel=True, cache=True)
def feats(X, rows, MS, HZ, pc, atr, v50):
    n, k, q = len(rows), len(MS), len(HZ); F = np.full((n, k, 15), np.nan, np.float32); Yy = np.full((n, k, q), np.nan, np.float32)
    for i in nb.prange(n):
        r = rows[i]; c = np.empty(390); o = np.full(390, np.nan); last = np.nan
        for m in range(390):
            if not np.isnan(X[r, m, 3]): last = X[r, m, 3]
            c[m] = last
        nx = np.nan
        for m in range(389, -1, -1):                                  # next available open at or after m (the price a market order at m would really get)
            if not np.isnan(X[r, m, 0]): nx = X[r, m, 0]
            o[m] = nx
        pv = v = 0.; hi = -1e9; lo = 1e9; op = np.nan; s = 0
        for m in range(376):
            if not np.isnan(X[r, m, 0]):
                if np.isnan(op): op = X[r, m, 0]
                w = X[r, m, 4]; pv += w * (X[r, m, 1] + X[r, m, 2] + X[r, m, 3]) / 3; v += w; hi = max(hi, X[r, m, 1]); lo = min(lo, X[r, m, 2])
            if m > 0: s = s + 1 if c[m] > c[m - 1] else (0 if c[m] < c[m - 1] else s)
            if m >= MS[0] and (m - MS[0]) % 15 == 0 and v > 0:
                a = (m - MS[0]) // 15; p = c[m]; g = lambda b: p / c[m - b] - 1 if m >= b else p / op - 1; e = o[m + 1]
                v5 = 0.
                for b in range(5):
                    if not np.isnan(X[r, m - b, 4]): v5 += X[r, m - b, 4]
                F[i, a, 0] = g(1); F[i, a, 1] = g(5); F[i, a, 2] = g(15); F[i, a, 3] = g(30); F[i, a, 4] = g(60); F[i, a, 5] = p / op - 1; F[i, a, 6] = p / (pv / v) - 1; F[i, a, 7] = op / pc[i] - 1; F[i, a, 8] = p / hi - 1; F[i, a, 9] = p / lo - 1; F[i, a, 10] = (hi - lo) / atr[i]; F[i, a, 11] = v / v50[i]; F[i, a, 12] = v5 / 5 / (v / (m + 1)); F[i, a, 13] = atr[i] / pc[i]; F[i, a, 14] = s
                for z in range(q): x = m + 1 + HZ[z]; Yy[i, a, z] = (o[x] if x < 390 and not np.isnan(o[x]) else c[389]) / e - 1
    return F, Yy
def build(y, D, every=1):
    Y = I.year(y, D); rows = np.where(Y.el & (Y.nmin > 200))[0][::every]; F, G = feats(Y.X[:], rows, MS, np.array(HZ), Y.pc[rows], Y.atr[rows], Y.v50[rows]); n, k = len(rows), len(MS); f = F.reshape(n * k, -1); rp = lambda a: np.repeat(a[rows].astype('float32'), k); tod = np.tile(MS, n).astype('float32'); t = np.repeat(Y.t[rows], k)
    df = pd.DataFrame(f, columns=['r1', 'r5', 'r15', 'r30', 'r60', 'dopen', 'dvwap', 'gap', 'dhigh', 'dlow', 'rng', 'relvol', 'vol5', 'atrp', 'streak']); df['ladv'] = np.log(rp(Y.adv)); df['lmc'] = np.log(rp(Y.mc)); df['mom6'] = rp(Y.mom6); df['d20'] = rp(Y.pc / Y.s20 - 1); df['d50'] = rp(Y.pc / Y.s50 - 1); df['d200'] = rp(Y.pc / Y.s200 - 1); df['tod'] = tod; df['spyup'] = rp(Y.spyup); df['big'] = rp(Y.big); df['t'] = t; df['row'] = np.repeat(rows, k)
    gb = df.groupby(['t', 'tod']); df['m_r15'] = gb.r15.transform('mean'); df['m_dopen'] = gb.dopen.transform('mean')
    for z, h in enumerate(HZ): df[f'y{h}'] = G.reshape(n * k, -1)[:, z]
    return df[np.isfinite(df.dopen) & np.isfinite(df.y5)]
if __name__ == '__main__':
    from sklearn.ensemble import HistGradientBoostingRegressor as GB
    D = lib.load(design=True); tr = pd.concat([build(y, D, 2) for y in (2015, 2016, 2017, 2018)]); te = pd.concat([build(y, D) for y in (2019, 2020)]); print('train', len(tr), 'test', len(te), 'test days', te.t.nunique()); res = []
    for h in HZ:
        a = f'y{h}'; y = tr[a].clip(-.03, .03); m = GB(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10, random_state=0).fit(tr[FN], y); p = m.predict(te[FN]); x = te[a].values; q = pd.DataFrame(dict(t=te.t.values, tod=te.tod.values, row=te.row.values, p=p, x=x, big=te.big.values)); q.to_parquet(f'{lib.ROOT}/work/ml_{h}.parquet')
        ic = np.corrcoef(p, x)[0, 1]; o = np.argsort(-p); out = [f'h={h:3d} corr {ic:.4f}']
        for f in (.1, .01, .001, .0001): s = x[o[:int(len(o) * f)]]; b = q.iloc[o[:int(len(o) * f)]].groupby('t').x.mean(); out.append(f'top {f:.2%}: {1e4*s.mean():6.1f} bp (day-t {b.mean()/b.std()*len(b)**.5:4.1f}, n/day {len(s)/te.t.nunique():.1f})')
        print(' | '.join(out), flush=True)
