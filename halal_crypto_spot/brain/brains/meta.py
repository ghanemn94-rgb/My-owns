"""Brain 'meta': a supervised learner on top of the expert library. Every month it relearns, from results already known, how much the experts' opinions are worth, and turns that into a weight.
Target: the next 3-day and 5-day move in units of recent volatility, clipped at 3. A bar is used for training only when its outcome was complete before the refit. Old bars fade (half-life 4 years).
Four small linear learners forecast, and their forecasts are averaged. All four start from the PLAIN AVERAGE of the experts; departures from it are penalised, so they stay small unless the evidence is strong:
 avg    only the plain average: learns what level of agreement is worth buying
 fam    + the average of each expert family: learns which family deserves more or less weight
 trust  one trust number per expert, never negative, pulled hard towards equal trust
 state  + the plain average times market state (volatility, trend, distance to the one-year high, disagreement, chain valuation, VIX): learns when the experts are worth less
Drift: only a part of the average past gain is believed (a quarter and a half, the two cases vote), because the 2012-13 boom must not make the brain long for ever.
Weight: buy when the expected 5-day gain is above 0.2 / 0.4 / 0.6% (a round trip costs 0.40%), sell when it is below 0. 2 drift cases x 3 thresholds = 6 votes, weight = share of votes for 'long'.
Settings were chosen on 2014-2019 (2018-19 counted double); 2020 was looked at once afterwards.
Honest result on 2014-2020: the learned gate on the plain average doubles the return of the plain average itself, but the learned trust (fam, trust, state) adds nothing measurable to that gate:
shuffling the trust between experts gives the same return. The trust part is there to react if experts break later; it does so slowly."""
import sys, pathlib, numpy as np, pandas as pd, numba as nb
from scipy.optimize import nnls
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import lib
DECIDE = "4h"
P = dict(start="2013-06-01", refit="MS", horizons=(18, 30), halflife=8760, ridge=.1, dear=.4, trust_prior=1e4, drift=(.25, .5), buy=(.002, .004, .006), sell=0., members=("avg", "fam", "trust", "state"))      # bars of 4 hours


@nb.njit(cache=True)
def switch(f, a, b):                                                  # 1 above a, 0 below b, otherwise keep
    s = 0.; o = np.zeros(len(f))
    for i in range(len(f)):
        if f[i] > a: s = 1.
        elif f[i] < b: s = 0.
        o[i] = s
    return o


def inputs(D, E):
    """Everything on the 4h clock, known at the close of each bar. First column of every table = plain average of the experts that have an opinion."""
    b, d = D.bars("4h"), D.bars("1D"); l = np.log(d["c"]); r = l.diff(); s = r.ewm(halflife=30, min_periods=60).std(); A = E.mean(axis=1); fam = pd.Index([c.split(".")[0] for c in E])
    mvrv = np.log(D.feed("chain", "1D")["CapMVRVCur"].ffill()); vix = np.log(D.feed("vix", "1D")["vix"].ffill())
    S = pd.DataFrame({"vol": np.log(r.rolling(10).std() / r.rolling(250, min_periods=120).std()), "trend": (l - l.shift(50)) / (s * 50**.5), "below_high": l - l.rolling(365, min_periods=120).max(), "mvrv30": mvrv.diff(30), "vix": vix - vix.rolling(250, min_periods=120).mean()}).replace([np.inf, -np.inf], np.nan)
    S = lib.daily_to_4h(S, D); S["disagree"] = E.std(axis=1); z = ((S - S.expanding(1200).mean()) / S.expanding(1200).std()).clip(-3, 3)
    T = {"avg": A.to_frame("avg")}; T["fam"] = pd.concat([T["avg"]] + [E.loc[:, fam == k].mean(axis=1).rename(k) for k in fam.unique()], axis=1); T["state"] = pd.concat([T["avg"], z.mul(A - A.expanding().mean(), axis=0)], axis=1)
    return np.log(b["o"]), lib.daily_to_4h(s, D), A, E.astype(float).T.fillna(A).T, T


def forecast(D, E, p=P, info=None):
    """One forecast series per drift case: expected log return of the next 5 days."""
    o, s, A, X, T = inputs(D, E); idx, a_, X, K = o.index, A.to_numpy(), X.to_numpy(), E.shape[1]; T = {k: v.to_numpy(float) for k, v in T.items()}; base, drift = np.full(len(idx), np.nan), np.full(len(idx), np.nan)
    Y = {h: ((o.shift(-1 - h) - o.shift(-1)) / (s * (h / 6)**.5)).clip(-3, 3).to_numpy() for h in p["horizons"]}; edge = list(idx.searchsorted(pd.date_range(p["start"], idx[-1] + pd.Timedelta("1D"), freq=p["refit"]))) + [len(idx)]
    for t0, t1 in zip(edge[:-1], edge[1:]):
        if t1 <= t0: continue
        g = m_ = 0.
        for h in p["horizons"]:
            y = Y[h][:max(0, t0 - 1 - h)]; tr = np.flatnonzero(~np.isnan(y) & ~np.isnan(a_[:len(y)]))      # row t needs the open of bar t+1+h <= t0-1
            if len(tr) < 1200: g = np.nan; break
            u = .5**((t0 - tr) / p["halflife"]); n = u.sum(); y = y[tr]; m = u @ y / n; y = y - m; m_ = m_ + m / len(p["horizons"])
            for k in p["members"]:
                V = T["avg" if k == "trust" else k]; V0 = V[tr]; seen = (~np.isnan(V0)).any(0); mu, sd = np.zeros(V.shape[1]), np.ones(V.shape[1]); mu[seen], sd[seen] = np.nanmean(V0[:, seen], 0), np.nanstd(V0[:, seen], 0); c = np.r_[1., np.full(V.shape[1] - 1, p["dear"])] * (seen & (sd > 1e-9)); sd = np.where(sd > 1e-9, sd, 1.)
                B, N = (np.nan_to_num(np.clip((v - mu) / sd, -4, 4)) * c for v in (V0, V[t0:t1])); q = u @ B / n; B = B - q; w = np.linalg.solve(B.T @ (B * u[:, None]) + p["ridge"] * n * np.eye(B.shape[1]), B.T @ (u * y)); f = (N - q) @ w
                if k == "trust":
                    x = X[tr]; q = u @ x / n; x = x - q; w0 = np.full(K, max(0., w[0]) / sd[0] / K); L = np.linalg.cholesky(x.T @ (x * u[:, None]) + p["trust_prior"] * np.eye(K)); w = nnls(L.T, np.linalg.solve(L, x.T @ (u * y) + p["trust_prior"] * w0))[0]; f = (X[t0:t1] - q) @ w
                if info is not None: info.append((idx[t0], h, k, w * (c if k != "trust" else 1.), m))
                g = g + f / len(p["members"]) / len(p["horizons"])
        base[t0:t1] = g; drift[t0:t1] = m_
    return [pd.Series((base + q * drift) * s.to_numpy() * 5**.5, idx) for q in p["drift"]]


def weights(D, E, p=P):
    F = forecast(D, E, p); return pd.Series(np.mean([switch(f.to_numpy(), a, p["sell"]) for f in F for a in p["buy"]], axis=0), F[0].index)
