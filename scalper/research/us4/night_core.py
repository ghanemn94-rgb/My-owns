"""Night stocks: which stocks to own from the closing bell to the next opening bell, on evenings when the two funds are not bought.

Pool: the 100 most traded US stocks (20-day average dollar volume, price above 5 USD, no funds). Every stock gets 18 facts known a few minutes before the close:
its own past overnight moves, its own past daytime moves, today's path, volume, risk. Each fact becomes a rank inside the pool (-0.5 .. 0.5).
Score = sum of rank x coefficient. The coefficients come from a ridge regression of past overnight returns on the same ranks, past days only.
Only numpy. The backtest, the sealed test and the live signal call the same functions."""
import numpy as np
nan = np.nan
NAMES = ["on0", "on1", "on2_4", "on5_20", "on21_62", "on63_251", "id1", "id2_4", "id5_20", "id21_62", "id63_251", "p0930", "p1000", "p1300", "p1500", "rangepos", "dvshock", "vol"]


def lag(x, k):
    z = np.full(x.shape, nan); z[k:] = x[:-k]; return z


def rolling_mean(x, k, least):
    """mean of the last k rows, today included; NaN with fewer than `least` values"""
    m = np.isfinite(x); a = np.cumsum(np.where(m, x, 0.), 0); n = np.cumsum(m, 0).astype(float)
    a[k:] -= a[:-k].copy(); n[k:] -= n[:-k].copy(); return np.where(n >= least, a/np.maximum(n, 1), nan)


def rank(x, pool):
    """position of every pool member in the pool, -0.5 (lowest) .. 0.5 (highest); missing = 0"""
    out = np.zeros(x.shape)
    for d in range(len(x)):
        g = np.nonzero(pool[d] & np.isfinite(x[d]))[0]
        if len(g) > 20: out[d, g[np.argsort(x[d, g], kind="stable")]] = np.arange(len(g))/(len(g)-1)-.5
    return out


def features(night, day, today, volume_ratio, pool):
    """night, day: (days, stocks) overnight and open-to-close returns, split adjusted. today: dict of (days, stocks) prices at open, 10:00, 13:00, 15:00, now, high, low."""
    dm = lambda x: (lambda y: y-np.nanmean(np.where(pool, y, nan), 1, keepdims=True))(np.clip(np.where(np.abs(x) > 1, nan, x), -.1, .1))
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore", RuntimeWarning)
        n, i = dm(night), dm(day); span = lambda x, a, b: rolling_mean(lag(x, a), b-a, max(1, int((b-a)*.4))); t = today
        F = [n, lag(n, 1), span(n, 2, 5), span(n, 5, 21), span(n, 21, 63), span(n, 63, 252), lag(i, 1), span(i, 2, 5), span(i, 5, 21), span(i, 21, 63), span(i, 63, 252),
             t["p10"]/t["open"]-1, t["p13"]/t["p10"]-1, t["p15"]/t["p13"]-1, t["now"]/t["p15"]-1, (t["now"]-t["low"])/(t["high"]-t["low"]), volume_ratio, volatility(night, day)]
    return np.stack([rank(f, pool) for f in F], -1)


def volatility(night, day): return lag(np.sqrt(np.maximum(rolling_mean(np.clip((1+night)*(1+day)-1, -.3, .3)**2, 63, 30), 0)), 1)


def moments(X, target, vol, pool):
    """daily sums for the regression: overnight return minus the pool mean, clipped at 8 %, weight 1/volatility"""
    D, N, K = X.shape; XX = np.zeros((D, K, K)); Xy = np.zeros((D, K))
    for d in range(D):
        g = pool[d] & np.isfinite(target[d]) & np.isfinite(vol[d])
        if g.sum() < 50: continue
        x = X[d, g]-X[d, g].mean(0); y = np.clip(target[d, g]-target[d, g].mean(), -.08, .08); y = y-y.mean(); w = 1/np.maximum(vol[d, g], .005); w /= w.mean(); XX[d] = (x*w[:, None]).T@x; Xy[d] = (x*w[:, None]).T@y
    return XX, Xy


def fit(XX, Xy, lam=1e3): return np.linalg.solve(XX+lam*np.eye(len(Xy)), Xy)


def pick(score, k=10): return np.argsort(-score, kind="stable")[:k]
