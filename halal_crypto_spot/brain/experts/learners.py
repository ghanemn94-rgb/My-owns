"""Machine-learning experts, all strictly walk-forward inside experts(D). Rules and settings were chosen on 2014-2017 only.
Shared rules: a row is used for training only if its outcome was complete before the refit day (purged by the horizon). The target is the next h-day log return in units of recent volatility, clipped at 3.
Every forecast = learned deviation from the average + HALF of the historical average: the 2012-13 boom must not make a learner long for ever. Buy when the forecast gain beats the 0.40% round trip (IN), sell when it is gone (OUT).
 outside  linear (ridge) on chain activity, valuation, stocks, fear index, euro and real yields; no price momentum in it      monthly refit, 5 and 10 days ahead
 trees    gradient-boosted small trees on price, volatility and volume shape                                                 quarterly, 3, 5 and 10 days ahead
 analog   'which past days looked like today': the nearest past price paths vote on the next 5 and 10 days                   learns every day
 regime   hidden-Markov regimes (3 and 4 states) from trend, distance to the high and volatility; each regime's record votes quarterly, 5 days ahead
 net4h    small random-feature neural nets on 4-hour bars, averaged over seeds and horizons 1, 2 and 3 days                  monthly, trades on the 4h clock
 policy   learns the position itself (0..1) by maximising past log growth after cost, no forecast in between                 quarterly
 jump     after an unusually strong 4h or 12h rise, learns whether it follows through for the next 3 days; mostly in cash    monthly, trades on the 4h clock"""
import sys, pathlib, numpy as np, pandas as pd, numba as nb
from scipy.optimize import minimize
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import lib
START, IN, OUT = "2013-01-01", .004, 0.


# ---------- decision rules
@nb.njit(cache=True)
def hyst(f, a, b):                                                    # 1 above a, 0 below b, otherwise keep; NaN until the first forecast
    s = 0.; o = np.empty(len(f)); on = False
    for i in range(len(f)):
        if not np.isnan(f[i]):
            on = True
            if f[i] > a: s = 1.
            elif f[i] < b: s = 0.
        o[i] = s if on else np.nan
    return o


@nb.njit(cache=True)
def band(f, d):                                                       # follow a continuous weight only when it has moved by more than d
    s = 0.; o = np.empty(len(f)); on = False
    for i in range(len(f)):
        if not np.isnan(f[i]):
            on = True
            if abs(f[i] - s) > d: s = f[i]
        o[i] = s if on else np.nan
    return o


# ---------- walk-forward engine
def blocks(idx, freq):
    ed = pd.date_range(START, idx[-1] + pd.Timedelta("1D"), freq=freq); p = list(idx.searchsorted(ed)) + [len(idx)]; return [(a, b) for a, b in zip(p[:-1], p[1:]) if b > a]


def walk(X, y, h, fit, freq="MS", minrows=200):
    V, Y = X.to_numpy(float), y.to_numpy(float); out = np.full(len(X), np.nan); ok = ~np.isnan(Y)
    for p, q in blocks(X.index, freq):
        tr = np.flatnonzero(ok[:max(0, p - h)])                       # t + h <= p - 1: the outcome is known at the refit
        if len(tr) >= minrows: out[p:q] = fit(V[tr], Y[tr], V[p:q])
    return pd.Series(out, X.index)


def scaled(X, Z): mu, sd = X.mean(0), X.std(0) + 1e-9; return np.clip((X - mu) / sd, -4, 4), np.clip((np.where(np.isnan(Z), mu, Z) - mu) / sd, -4, 4)


def ridge(X, y, Z, lam=.5):
    ok = ~np.isnan(X).any(1); y = y[ok]; A, B = scaled(X[ok], Z); m = y.mean(); return B @ np.linalg.solve(A.T @ A + lam * len(y) * np.eye(A.shape[1]), A.T @ (y - m)) + .5 * m


def boost(X, y, Z, seeds=3):
    m = y.mean(); return .5 * m + sum(HistGradientBoostingRegressor(max_depth=3, learning_rate=.03, max_iter=80, min_samples_leaf=60, l2_regularization=20, max_features=.4, early_stopping=False, random_state=s).fit(X, y - m).predict(Z) for s in range(seeds)) / seeds


def random_net(X, y, Z, n=150, lam=.01, seeds=5):
    ok = ~np.isnan(X).any(1); y = y[ok]; A, B = scaled(X[ok], Z); m = y.mean(); o = 0.; d = A.shape[1]
    for s in range(seeds):
        g = np.random.default_rng(s); M = g.normal(size=(d, n)) / d**.5; c = g.uniform(-1, 1, n); H, K = np.tanh(A @ M + c), np.tanh(B @ M + c); a = H.mean(0); H -= a; K -= a
        o = o + K @ np.linalg.solve(H.T @ H + lam * len(y) * np.eye(n), H.T @ (y - m)) / seeds
    return o + .5 * m


def pooled(fs, s, ref): return sum(f * s / h**.5 for h, f in fs) / len(fs) * ref      # forecasts of several horizons -> average expected log return over `ref` bars


# ---------- nearest past paths
def analog(path, ys, Ks=(50, 100), prior=.3):
    out = {(h, K): np.full(len(path), np.nan) for h in ys for K in Ks}; good = ~np.isnan(path).any(1); ok = {h: good & ~np.isnan(y) for h, y in ys.items()}
    for t in range(400, len(path)):
        if not good[t]: continue
        dist = ((path[:t] - path[t])**2).sum(1)
        for h, y in ys.items():
            tr = np.flatnonzero(ok[h][:t - h + 1]); d = dist[tr]
            if len(tr) < 200: continue
            for K in Ks: k = np.argpartition(d, K)[:K]; w = 1 - d[k] / d[k].max(); out[h, K][t] = w @ y[tr[k]] / (w.sum() + prior * K)      # shrunk to zero
    return [(h, v) for (h, K), v in out.items()]


# ---------- hidden Markov regimes
@nb.njit(cache=True)
def forward_backward(L, A, pi):
    T, K = L.shape; al = np.empty((T, K)); be = np.ones((T, K)); c = np.empty(T); B = np.empty((T, K)); X = np.zeros((K, K))
    for t in range(T):
        B[t] = np.exp(L[t] - L[t].max())
        for j in range(K):
            s = 0.
            if t > 0:
                for i in range(K): s += al[t-1, i] * A[i, j]
            al[t, j] = (s if t > 0 else pi[j]) * B[t, j]
        c[t] = al[t].sum(); al[t] /= c[t]
    for t in range(T - 2, -1, -1):
        for i in range(K):
            s = 0.
            for j in range(K): q = A[i, j] * B[t+1, j] * be[t+1, j] / c[t+1]; s += q; X[i, j] += al[t, i] * q
            be[t, i] = s
    return al, al * be, X


def logpdf(Z, mu, S):
    o = np.empty((len(Z), len(mu)))
    for k in range(len(mu)): L = np.linalg.cholesky(S[k]); q = np.linalg.solve(L, (Z - mu[k]).T); o[:, k] = -.5 * (q**2).sum(0) - np.log(np.diag(L)).sum()
    return o


def hmm_fit(Z, K, stick=30, it=60):
    g = np.argsort(np.argsort(Z.sum(1), kind="stable"), kind="stable") * K // len(Z); mu = np.array([Z[g == k].mean(0) for k in range(K)]); C = np.cov(Z.T); S = np.array([C] * K); A = np.full((K, K), .05 / (K - 1)); np.fill_diagonal(A, .95); pi = np.full(K, 1 / K)
    for _ in range(it):
        _, ga, X = forward_backward(logpdf(Z, mu, S), A, pi); X = X + np.eye(K) * stick + 1; A = X / X.sum(1, keepdims=True); n = ga.sum(0); mu = ga.T @ Z / n[:, None]; pi = ga[0] / ga[0].sum()
        S = np.array([((ga[:, k, None] * (Z - mu[k])).T @ (Z - mu[k]) + 10 * C) / (n[k] + 10) for k in range(K)])
    return mu, S, A, pi


def regimes(Zd, y, h, Ks=(3, 4), prior=40):
    Z = Zd.ffill().to_numpy(float); i0 = int(np.flatnonzero(~np.isnan(Z).any(1))[0]) if (~np.isnan(Z).any(1)).any() else len(Z); out = np.zeros(len(Z)) * np.nan
    for p, q in blocks(Zd.index, "QS"):
        if p - i0 < 250: continue
        m, s = Z[i0:p].mean(0), Z[i0:p].std(0); W = np.clip((Z[i0:q] - m) / s, -4, 4); n = p - i0 - h; Y = y[i0:i0 + n]; g = np.isfinite(Y); ym = Y[g].mean(); f = 0.
        for K in Ks: mu, S, A, pi = hmm_fit(W[:p - i0], K); al = forward_backward(logpdf(W, mu, S), A, pi)[0]; a = al[:n][g]; f = f + al[p - i0:] @ (a.T @ (Y[g] - ym) / (a.sum(0) + prior)) / len(Ks)      # al = only what was known on the day
        out[p:q] = f + .5 * ym
    return out


# ---------- learning the position directly
@nb.njit(cache=True)
def growth(th, X, r, u, cost, lam):                                   # minus (log growth after cost - penalty) and its gradient; weight = logistic(X th)
    T, d = X.shape; g = np.zeros(d); J = 0.; prev = 0.; dp = np.zeros(d); eps = .02
    for t in range(T):
        a = 0.
        for k in range(d): a += X[t, k] * th[k]
        w = 1 / (1 + np.exp(-a)); sl = w * (1 - w); dw = w - prev; root = np.sqrt(dw * dw + eps * eps); R = 1 + w * r[t] - cost * (root - eps); J += u[t] * np.log(R); prev = w
        for k in range(d): cur = sl * X[t, k]; g[k] += u[t] * (r[t] * cur - cost * dw / root * (cur - dp[k])) / R; dp[k] = cur
    for k in range(1, d): J -= lam * th[k]**2; g[k] -= 2 * lam * th[k]
    return -J, -g


def policy(X, r1, sg, lam=.05, halflives=(None, 500), cost=lib.DAILY):
    V = X.ffill().to_numpy(float); fin = ~np.isnan(V).any(1); i0 = int(np.flatnonzero(fin)[0]) if fin.any() else len(V); out = np.full(len(V), np.nan)
    for p, q in blocks(X.index, "QS"):
        n = p - i0 - 1
        if n < 250: continue
        A, B = scaled(V[i0:p], V[i0:q]); W = np.column_stack([np.ones(q - i0), B]); f = 0.
        for hl in halflives:
            u = np.ones(n) if hl is None else .5**(np.arange(n)[::-1] / hl); u = u / u.sum() * 365; rr = np.clip(r1[i0:p - 1] * .04 / sg[i0:p - 1], -.5, .5); rr = rr - .5 * (u @ rr) / u.sum()      # every day rescaled to 4% volatility, half of the drift removed
            f = f + 1 / (1 + np.exp(-W[p - i0:] @ minimize(growth, np.zeros(W.shape[1]), args=(W[:n].copy(), rr, u, cost, lam), jac=True, method="L-BFGS-B", options=dict(maxiter=100)).x)) / len(halflives)
        out[p:q] = f
    return out


# ---------- inputs
def shape(l, s, ks): return {f"m{k}": (l - l.shift(k)) / (s * k**.5) for k in ks}
def clean(F): return pd.DataFrame(F).replace([np.inf, -np.inf], np.nan)


def daily_inputs(D):
    b = D.bars("1D"); l = np.log(b["c"]); r = l.diff(); s = r.ewm(halflife=30, min_periods=60).std(); m5 = np.log(D.bars("5min")["c"]).diff(); day = lambda x: (x**2).resample("1D").sum().reindex(b.index).rolling(5).sum()
    P = shape(l, s, (1, 2, 3, 5, 10, 20, 40, 80, 160)); P["hi60"] = (l - l.rolling(60).max()) / (s * 60**.5); P["lo60"] = (l - l.rolling(60).min()) / (s * 60**.5); P["v5_60"] = np.log(r.rolling(5).std() / s); P["v20_250"] = np.log(r.rolling(20).std() / r.rolling(250, min_periods=120).std())
    P["clv"] = ((b["c"] - b["l"]) / (b["h"] - b["l"]).replace(0, np.nan)).fillna(.5) - .5; P["dnshare"] = day(m5.clip(upper=0)) / day(m5) - .5; v = np.log(b["v"].rolling(3).sum() + 1); P["vol3"] = v - v.rolling(60).median(); P["sv10"] = (np.sign(r) * b["v"]).rolling(10).sum() / b["v"].rolling(10).sum(); P["skew20"] = r.rolling(20).skew()
    c = D.feed("chain", "1D"); O = {"mvrv": np.log(c["CapMVRVCur"])}; O["mvrv30"] = O["mvrv"].diff(30)
    for n in ("AdrActCnt", "TxCnt", "FeeTotNtv", "HashRate"): O[n] = np.log(c[n].rolling(7).mean()) - np.log(c[n].rolling(60).mean())
    O["adr180"] = np.log(c["AdrActCnt"].rolling(28).mean()).diff(180); vix, spx, eu = (np.log(D.feed(n, "1D")[n]) for n in ("vix", "spx", "eurusd")); ry = D.feed("realyield", "1D")["ry5"]
    O |= dict(vix=vix, vix10=vix.diff(10), spx20=spx.diff(20), spx5=spx.diff(5), eu20=eu.diff(20), eu60=eu.diff(60), ry20=ry.diff(20), ry60=ry.diff(60))
    return l, r, s, clean(P), clean(O)


def bar_inputs(D):
    b = D.bars("4h"); l = np.log(b["c"]); r = l.diff(); s = r.ewm(halflife=120, min_periods=240).std(); F = shape(l, s, (1, 2, 3, 6, 12, 24, 48, 96, 240))
    F["hi"] = (l - l.rolling(120).max()) / (s * 120**.5); F["lo"] = (l - l.rolling(120).min()) / (s * 120**.5); F["v"] = np.log(r.rolling(12).std() / s); v = np.log(b["v"].rolling(6).sum() + 1); F["vol"] = (v - v.rolling(360).median()).clip(-3, 3); F["sv"] = (np.sign(r) * b["v"]).rolling(12).sum() / (b["v"].rolling(12).sum() + 1e-9)
    return l, s, clean(F)


def target(l, s, h): return ((l.shift(-h) - l) / (s * h**.5)).clip(-3, 3)      # used for training only, always through the purge


# ---------- the experts
def experts(D):
    with threadpool_limits(1):
        l, r, s, P, O = daily_inputs(D); y = {h: target(l, s, h) for h in (3, 5, 10)}; to4 = lambda w: lib.daily_to_4h(pd.Series(np.asarray(w, float), l.index), D); rule = lambda e, a=IN, b=OUT: hyst(np.asarray(e, float), a, b); W = {}
        W["outside"] = to4(rule(pooled([(h, walk(O, y[h], h, ridge)) for h in (5, 10)], s, 5)))
        W["trees"] = to4(rule(pooled([(h, walk(P, y[h], h, boost, "QS")) for h in (3, 5, 10)], s, 5)))
        path = np.column_stack([(l - l.shift(k)) / (s * k**.5) for k in (1, 3, 7, 20, 50, 120)] + [P["v5_60"] / .5]); W["analog"] = to4(rule(pooled(analog(path, {h: y[h].to_numpy() for h in (5, 10)}), s, 5)))
        ls = r.rolling(250, min_periods=100).std(); W["regime"] = to4(rule(regimes(clean({"r10": (r / ls).rolling(10).mean(), "hi60": P["hi60"], "v": np.log(r.rolling(10).std() / ls)}), y[5].to_numpy(), 5) * s * 5**.5))
        W["policy"] = to4(band(policy(P[["m3", "m10", "m40", "m160", "hi60", "v20_250"]], np.expm1(r.shift(-1)).to_numpy(), s.to_numpy()), .2))
        l4, s4, X = bar_inputs(D); W["net4h"] = pd.Series(rule(pooled([(h, walk(X, target(l4, s4, h), h, random_net, minrows=1000)) for h in (6, 12, 18)], s4, 12), IN, -IN), l4.index)      # 4h clock: also leave only when the expected loss beats the round trip
        big = (X["m1"] > 2) | (X["m3"] > 2); Z = X.drop(columns="m2"); f = walk(Z, target(l4, s4, 18).where(big), 18, ridge, minrows=100).where(big); buy = (f * s4 * 18**.5 > .006).astype(float).rolling(18, min_periods=1).max(); W["jump"] = buy.where(f.ffill().notna())
        return pd.DataFrame(W)[["outside", "trees", "analog", "regime", "net4h", "policy", "jump"]]
