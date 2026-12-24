"""ml: walk-forward, drift-neutral ridge on multi-scale momentum (4-hour bars, long / flat).

Decision every closed 4-hour bar (UTC), executed at the next 4-hour open. Uses only o and c. k = 6 bars per day.
1. r = ln(c/c[-1]); vol = pandas ewm(halflife=60 bars, min_periods=60, adjust=True).std() of r, floored at 1e-5.
2. Scales m in {1, 2, 3, 6} bars (4h, 8h, 12h, 1 day). At each scale six features, lags l in {1, 2, 3, 7, 14, 30}:
   x(m,l) = clip( ln(c / c[-l*m]) / (vol * sqrt(l*m)), -3, 3 ).
3. Labels, for h in {1, 3}: y(m,h) = clip( ln(o[t+1+h*m] / o[t+1]) / (vol[t] * sqrt(h*m)), -4, 4 )  (4 hours to 3 days ahead).
4. Refit at every calendar month start S (bar a = first bar with open time >= S) once at least 180*k bars exist before a. Training rows: all rows t of the
   whole history, all 4 scales and both h stacked into ONE regression with 6 coefficients, only rows with t + 1 + h*m <= a - 1 (label finished before a).
   Ridge without intercept and without centring: w = (X'X/n + alpha I)^-1 X'y/n. No intercept means the bull-market drift of the past is not extrapolated.
   (The same as training on the data plus its mirror image, up moves turned into down moves.)
5. Prediction for the bars of that month: p[t] = mean over the 4 scales of x(m,.)[t] . w ; missing if any feature is missing (180 bars of warm-up).
6. For each alpha in {0.3, 1, 3}: state goes 0 -> 1 when p > 0.05, 1 -> 0 when p < -0.025, unchanged in between, 0 when p is missing.
   Why 0.05: p is in units of volatility; at 4% daily volatility it is about +0.35% in 3 days, the size of a round trip (0.40%).
7. Target weight = mean of the three states: 0, 1/3, 2/3 or 1. Cash otherwise. Cost 0.20% per side. Deterministic, no random numbers."""
import numpy as np, pandas as pd
KIND, FREQ, COST = "weights", "4h", .0020
K, SCALES, LAGS, HS, ALPHAS, MIND, ENTER, EXIT = 6, (1, 2, 3, 6), (1, 2, 3, 7, 14, 30), (1, 3), (.3, 1., 3.), 180, .05, -.025


def predictions(get, alphas=ALPHAS, scales=SCALES, lags=LAGS, hs=HS, mind=MIND, sample=None):
    """Walk-forward predictions, one column per alpha. sample(a, S) -> optional row multiplicities for bars < a (only for the bootstrap stability test)."""
    b = get(FREQ); idx = b.index; lc = np.log(b["c"]); lo = np.log(b["o"]); vol = lc.diff().ewm(halflife=10 * K, min_periods=10 * K).std().clip(lower=1e-5); T = len(b)
    Z = [np.column_stack([((lc - lc.shift(l * m)) / (vol * np.sqrt(l * m))).clip(-3, 3).to_numpy() for l in lags]) for m in scales]
    Y = [[(((lo.shift(-1 - h * m) - lo.shift(-1)) / (vol * np.sqrt(h * m))).clip(-4, 4).to_numpy(), h * m) for h in hs] for m in scales]
    P = np.full((T, len(alphas)), np.nan); months = pd.date_range(idx[0].normalize(), idx[-1], freq="MS"); I = np.eye(len(lags))
    for i, S in enumerate(months):
        a = idx.searchsorted(S); e = idx.searchsorted(months[i + 1]) if i + 1 < len(months) else T
        if a < mind * K: continue
        u = None if sample is None else sample(a, S); A = 0.; B = 0.; n = 0.
        for z, ys in zip(Z, Y):
            for y, hh in ys:
                q = max(a - hh - 1, 0); g = np.isfinite(z[:q]).all(1) & np.isfinite(y[:q]); x = z[:q][g]; v = y[:q][g]; s = np.ones(len(x)) if u is None else u[:q][g]
                A = A + (x * s[:, None]).T @ x; B = B + x.T @ (v * s); n += s.sum()
        for j, al in enumerate(alphas): w = np.linalg.solve(A / n + al * I, B / n); P[a:e, j] = np.mean([z[a:e] @ w for z in Z], axis=0)
    return pd.DataFrame(P, idx, columns=list(alphas))


def hysteresis(p, enter=ENTER, exit=EXIT):
    s = p.to_numpy(float); w = np.zeros(len(s)); cur = 0.
    for t, x in enumerate(s):
        if np.isnan(x): cur = 0.
        elif cur == 0 and x > enter: cur = 1.
        elif cur == 1 and x < exit: cur = 0.
        w[t] = cur
    return pd.Series(w, p.index)


def position(get):
    P = predictions(get); return sum(hysteresis(P[c]) for c in P) / P.shape[1]
