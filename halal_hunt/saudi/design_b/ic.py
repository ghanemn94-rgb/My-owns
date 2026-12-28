"""Daily rank correlation of every single feature with the next open-to-open return, by year, design period only."""
from feat import *
from numba import njit, prange
@njit(cache=True)
def daily_ic(a, b, m):
    T, C = a.shape; out = np.full(T, np.nan)
    for t in range(T):
        ix = np.flatnonzero(m[t] & np.isfinite(a[t]) & np.isfinite(b[t]))
        if len(ix) < 20: continue
        x = a[t][ix]; y = b[t][ix]; rx = np.empty(len(ix)); ry = np.empty(len(ix))
        for v, r in ((x, rx), (y, ry)):
            o = np.argsort(v); i = 0
            while i < len(o):
                j = i
                while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
                for k in range(i, j + 1): r[o[k]] = .5 * (i + j)
                i = j + 1
        rx -= rx.mean(); ry -= ry.mean(); d = np.sqrt((rx * rx).sum() * (ry * ry).sum())
        if d > 0: out[t] = (rx * ry).sum() / d
    return out
def decile_net(x, y, m, k=.1):
    """mean open-to-open return of the top and bottom tenth minus the mean of all"""
    r = pd.DataFrame(np.where(m & np.isfinite(y), x, np.nan)).rank(axis=1, pct=True).values; yy = np.where(m & np.isfinite(y), y, np.nan); a = np.nanmean(yy, 1)
    return np.nanmean(np.where(r > 1 - k, yy, np.nan), 1) - a, np.nanmean(np.where(r <= k, yy, np.nan), 1) - a
if __name__ == '__main__':
    P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); U = universe(P, 3e6); yr = pd.DatetimeIndex(P.dates).year.values; rows = []; ok = np.arange(len(P.dates)) >= P.i0
    for h in (1, 5, 20):
        y = target(P, h)
        for k, a in X.items():
            if k.startswith('m_'): continue
            ic = daily_ic(a.astype(float), y, U); q = ok & np.isfinite(ic); up, dn = decile_net(a, y, U)
            d = q & (yr <= 2016); v = q & (yr >= 2017); f = lambda z, w: z[w].mean() / z[w].std() * np.sqrt(w.sum() / h)
            rows.append(dict(h=h, f=k, ic_a=ic[d].mean(), t_a=f(ic, d), ic_b=ic[v].mean(), t_b=f(ic, v), top_a=1e4 * np.nanmean(up[d]) / h, top_b=1e4 * np.nanmean(up[v]) / h, bot_a=1e4 * np.nanmean(dn[d]) / h, bot_b=1e4 * np.nanmean(dn[v]) / h, yrs=int(sum(np.sign(ic[q & (yr == z)].mean()) == np.sign(ic[q].mean()) for z in range(2010, 2021)))))
    R = pd.DataFrame(rows); R.to_csv(sys.argv[1], index=False); pd.set_option('display.width', 200); pd.set_option('display.max_rows', 300)
    for h in (1, 5, 20): z = R[R.h == h]; print(z.reindex(z.ic_a.abs().sort_values(ascending=False).index).head(28).round(3).to_string(index=False))
