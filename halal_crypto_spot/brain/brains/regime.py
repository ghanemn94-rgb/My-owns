"""Brain 'regime': one account, decided once a day at 00:00 UTC. It learns from closed days only and never stops learning.
1 state    Hidden Markov models with 2, 3 and 4 states on 30-day trend, distance to the 120-day high and volatility against its one-year normal. Refitted each quarter on all earlier days; every day gives the probability of each state.
2 trust    Next-day return (in units of current volatility) = drift + slope * agreement of the experts + a small correction per expert. Ridge regression updated daily, old days fade (half-life 1000 days).
           Each state may bend this by its own strongly shrunk correction, mixed with today's state probabilities.
3 size     weight = half of forecast / volatility, between 0 and 1 (half Kelly, so wild markets get less money); trade only when the target moves by more than 0.30 or reaches 0 or 1.
Settings were chosen on 2014-2019. The learned size does the work: against equal trust with the same sizing, trust adds nothing measurable over 2014-2020, and the states add nothing beyond noise."""
import sys, pathlib, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import lib
from experts.learners import hmm_fit, forward_backward, logpdf
DECIDE = "1D"; START = "2013-04-01"
SET = dict(states=(2, 3, 4), memory=1000., drift=2000., consensus=20., slope0=.15, trust=600., local=3., kelly=.5, band=.3)


def market(D):
    d = D.bars("1D"); l = np.log(d["c"]); r = d["c"].pct_change(); s = (r**2).ewm(halflife=20, min_periods=40).mean()**.5; v = r.rolling(250, min_periods=100).std()
    F = pd.DataFrame({"trend": l.diff(30) / (v * 30**.5), "high": (l - l.rolling(120, min_periods=60).max()) / (v * 120**.5), "vol": np.log(r.rolling(15).std() / v)}).ffill(); return r, s, F


def states(F, Ks, t0):
    """Quarterly refits on all earlier days -> (first day, last day, [probability of each state, using only days up to that day, for K in Ks])."""
    Z = F.to_numpy(float); i0 = int(np.flatnonzero(np.isfinite(Z).all(1))[0]); T = len(Z); e = F.index.searchsorted(pd.date_range("2013-01-01", F.index[-1] + pd.Timedelta("1D"), freq="QS")); e = sorted({max(t0, int(x)) for x in e if x < T} | {t0})
    for p, q in zip(e, e[1:] + [T]):
        m, s = Z[i0:p].mean(0), Z[i0:p].std(0); W = np.clip((Z[i0:q] - m) / s, -4, 4); out = []
        for K in Ks: mu, S, A, pi = hmm_fit(W[:p - i0], K); out.append(np.vstack([np.full((i0, K), 1 / K), forward_backward(logpdf(W, mu, S), A, pi)[0]]))
        yield p, q, np.hstack(out)


def learn(P, r, s, F, o, collect=None):
    """Forecast of the next day's return in units of current volatility, for every day, from closed days only."""
    X = P.to_numpy(float); T, N = X.shape; seen = ~np.isnan(X); c = np.where(seen, X, 0.).sum(1) / np.maximum(seen.sum(1), 1); usual = pd.Series(np.where(seen.any(1), c, np.nan)).expanding().mean().to_numpy(); x = np.column_stack([np.ones(T), np.nan_to_num(c - usual), np.where(seen, X - c[:, None], 0.)])
    y = np.full(T, np.nan); y[:-1] = np.clip(r.to_numpy()[1:] / s.to_numpy()[:-1], -4, 4); y[~np.isfinite(y)] = 0.; ok = s.notna().to_numpy() & seen.any(1); x[~ok] = 0.
    g = .5**(1 / o["memory"]); lam = np.r_[o["drift"], o["consensus"], np.full(N, o["trust"])]; b0 = np.r_[0., o["slope0"], np.zeros(N)]; lk = np.diag(o["local"] * np.r_[lam[0], 100., lam[2:]]); f = np.full(T, np.nan); t0 = P.index.searchsorted(pd.Timestamp(START))
    for p, q, pr in states(F, o["states"], t0):
        pr = np.column_stack([np.ones(T if q == T else q), pr]); u = g**np.arange(p)[::-1]; S = np.einsum("t,tk,ti,tj->kij", u, pr[:p], x[:p], x[:p], optimize=True); Y = np.einsum("t,tk,ti,t->ki", u, pr[:p], x[:p], y[:p], optimize=True)
        for t in range(p, q):
            if t > p: S = g * S + pr[t-1, :, None, None] * np.outer(x[t-1], x[t-1]); Y = g * Y + pr[t-1, :, None] * x[t-1] * y[t-1]          # yesterday's result has just become known
            b = b0 + np.linalg.solve(S[0] + np.diag(lam), Y[0] - S[0] @ b0)                                                            # what works on average
            if np.isfinite(o["local"]): b = b + pr[t, 1:] @ np.linalg.solve(S[1:] + lk, (Y[1:] - S[1:] @ b)[..., None])[..., 0] / len(o["states"])      # what works differently in today's state
            f[t] = x[t] @ b
            if collect is not None: collect[t] = b
    return f


def hold(w, d):
    o = np.zeros(len(w)); s = 0.
    for i, v in enumerate(w):
        if not np.isnan(v) and (abs(v - s) > d or (v <= 0 < s) or (v >= 1 > s)): s = v
        o[i] = s
    return o


def daily(D, E, collect=None, **kw):
    o = {**SET, **kw}; r, s, F = market(D); P = E[E.index.hour == 20]; P = P.set_axis(P.index.normalize()).reindex(r.index); f = learn(P, r, s, F, o, collect); w = np.clip(o["kelly"] * f / s.to_numpy(), 0, 1)
    return pd.Series(hold(w, o["band"]), r.index), pd.Series(f, r.index)


def weights(D, E): return lib.daily_to_4h(daily(D, E)[0], D).fillna(0.)
