"""Short-horizon swing on halal S&P 500 members. Decision at every close, fill at the next open, always invested, 8 names of 1/8.
Two books, both tilted to high market beta:
  normal day: names that LOST most over 3/5/10 sessions  (short-term reversal = paid for providing liquidity)
  dip day   : names with the best 6/12-month momentum (skip 1 month), bought the session after SPY closes stretched down (2-day RSI < 25)
Score = mean cross-sectional rank of the signal + mean rank of beta (120 and 250 sessions). A held name is sold when it leaves the top 24 of today's score.
build(start, end, coins=ignored, fee_mult, delay, draw, minfee=$ per order, cap=$ account) -> NAV (1.0 on the session before `start`). delay=1: ranks and dip flag are one session older. draw>=1: jittered neighbour."""
import os, functools, pathlib, warnings
import numpy as np, pandas as pd, numba as nb
warnings.filterwarnings("ignore")
DATA = pathlib.Path(os.environ["HALAL_DATA"])
P0 = dict(K=8, out=24, r_a=3, r_b=5, r_c=10, b_a=120, b_b=250, m_a=126, m_b=252, skip=21, rsi_n=2, dip=25., w_beta=1., band=.35, fee=.0003)

def repair(C, O, X):
    """vendor spin-off double adjustment: total-return close jumps >25% away from a price that moved <15% -> use the price return that day. Rescales earlier history only, so past ratios stay as they were known."""
    c, x = np.log(C / C.shift()), np.log(X / X.shift()); bad = ((c - x).abs() > .25) & (x.abs() < .15)
    if not bad.values.any(): return C, O
    k = np.exp((c - x).where(bad, 0.).fillna(0.)[::-1].cumsum()[::-1].shift(-1).fillna(0.)); return C * k, O * k

class Data:
    def __init__(s, last=None):
        P, H, spy = pd.read_pickle(DATA / "panel.pkl"), pd.read_pickle(DATA / "sharia.pkl"), pd.read_pickle(DATA / "bench_close.pkl")["SPY"]
        cut = lambda v: v if last is None else v.loc[:last]
        C, O, X, V = (cut(P[k]) for k in ("close", "open", "px", "dvol")); M = cut(P["member"]).fillna(False).astype(bool); ok = cut(H["ok"]).reindex(C.index).reindex(columns=C.columns).fillna(False).astype(bool)
        cols = [c for c in C if M[c].any() and C[c].notna().any()]; C, O = repair(C[cols], O[cols], X[cols]); s.idx, s.cols, s.O = C.index, np.array(cols), O.values; s.F = C.ffill(limit=5); s.spy = cut(spy).reindex(C.index)
        E = (M[cols] & ok[cols] & C.notna() & O.notna()).values.copy(); ck = H["cik"]; cik = np.array([int(ck[c]) if c in ck.index and pd.notna(ck[c]) else -1 - i for i, c in enumerate(cols)])
        for k in np.unique(cik[pd.Series(cik).duplicated().values]):                                        # one share class per company: the more liquid one so far
            j = np.flatnonzero(cik == k); L = V[cols].iloc[:, j].rolling(60, min_periods=1).mean().values; b = np.where(np.isfinite(L), L, -1).argmax(1)
            for q, jj in enumerate(j): E[:, jj] &= b == q
        s.E = pd.DataFrame(E, s.idx, cols); s.R = s.F.pct_change(fill_method=None); s.mkt = s.R.where(s.E.shift(fill_value=False)).mean(axis=1); s._c = {}
    def rk(s, key, f):
        if key not in s._c: s._c[key] = f().where(s.E).rank(axis=1, pct=True).values
        return s._c[key]
    def beta(s, n): q = int(n * .65); return s.R.rolling(n, min_periods=q).cov(s.mkt).div(s.mkt.rolling(n, min_periods=q).var(), axis=0)
    def score(s, p, delay=0):
        F = s.F; two = lambda a, b: (np.where(np.isfinite(a), a, b) + np.where(np.isfinite(b), b, a)) / 2
        rev = sum(s.rk(("r", p[k]), lambda: -F / F.shift(p[k])) for k in ("r_a", "r_b", "r_c")) / 3
        mom = two(*(s.rk(("m", p[k], p["skip"]), lambda: F.shift(p["skip"]) / F.shift(p[k])) for k in ("m_a", "m_b"))); be = two(*(s.rk(("b", p[k]), lambda: s.beta(p[k])) for k in ("b_a", "b_b")))
        d = s.spy.diff(); up, dn = (x.ewm(alpha=1 / p["rsi_n"], adjust=False).mean() for x in (d.clip(lower=0), -d.clip(upper=0))); dip = (100 * up / (up + dn) < p["dip"]).values[:, None]
        S = np.where(dip, mom, rev) + p["w_beta"] * be
        if delay: S = np.vstack([np.full((delay, S.shape[1]), np.nan), S[:-delay]])
        return np.where(s.E.values, S, np.nan)

@functools.lru_cache(maxsize=3)
def data(last=None): return Data(last)

@nb.njit
def simulate(S, F, O, i0, i1, K, out, band, fee, minfee, cap):
    T, N = F.shape; n = np.zeros(N); last = np.zeros(N); g = np.zeros(N); cash = cap; nav = np.full(T, np.nan); held = np.zeros((T, N), nb.boolean); pend = False; turn = 0.; orders = 0
    for t in range(i0 - 1, i1 + 1):
        if pend:                                                                                            # orders fixed at the last close, filled at this open: sells, then buys
            pend = False; need = 0.
            for j in range(N):
                if n[j] > 0 and g[j] < n[j]:
                    px = O[t, j]
                    if not px > 0:
                        if np.isfinite(F[t, j]): continue                                                   # no print today: keep
                        px = last[j]                                                                        # delisted: paid at the last price
                    v = (n[j] - g[j]) * px; cash += v - max(v * fee, minfee); n[j] = g[j]; turn += v / nav[t - 1]; orders += 1
            for j in range(N):
                if g[j] > n[j] and O[t, j] > 0: need += (g[j] - n[j]) * O[t, j] * (1 + fee) + minfee
            sc = min(1., max(cash, 0.) / need) if need > 0 else 0.
            for j in range(N):
                if g[j] > n[j] and O[t, j] > 0: v = (g[j] - n[j]) * sc * O[t, j]; cash -= v + max(v * fee, minfee); n[j] += (g[j] - n[j]) * sc; orders += 1
        v = cash
        for j in range(N):
            if np.isfinite(F[t, j]): last[j] = F[t, j]
            v += n[j] * last[j]; held[t, j] = n[j] > 0
        nav[t] = v
        if t == i1: break
        x = np.where(np.isfinite(S[t]), S[t], -1e18); order = np.argsort(-x, kind="mergesort"); m = 0
        while m < N and x[order[m]] > -1e17: m += 1
        g[:] = 0.; k = 0
        for r in range(min(m, out)):                                                                        # keep what is still in the top `out`
            j = order[r]
            if k < K and n[j] > 0: w = n[j] * last[j] / v * K; k += 1; g[j] = v / K / last[j] if abs(w - 1) > band else n[j]
        for r in range(m):                                                                                  # fill free slots from the top
            j = order[r]
            if k >= K: break
            if n[j] == 0 and np.isfinite(F[t, j]): g[j] = v / K / F[t, j]; k += 1
        for j in range(N):
            if g[j] != n[j]: pend = True
    return nav, held, turn, orders

def params(draw=0):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k in P0:
            if k != "fee": v = P0[k] * r.uniform(.8, 1.2); p[k] = v if isinstance(P0[k], float) else int(round(v))
        p["rsi_n"] = int(r.integers(2, 4))
    return p

def run(D, p, start, end, delay=0, minfee=0., cap=25000., S=None):
    i0 = max(D.idx.searchsorted(pd.Timestamp(start)), 1); i1 = D.idx.searchsorted(pd.Timestamp(end), "right") - 1; S = D.score(p, delay) if S is None else S
    nav, held, turn, orders = simulate(S, D.F.values, D.O, i0, i1, p["K"], p["out"], p["band"], p["fee"], minfee, cap); return pd.Series(nav[i0 - 1:i1 + 1] / cap, D.idx[i0 - 1:i1 + 1]), held[i0 - 1:i1 + 1], turn, orders

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, minfee=0., cap=25000.):
    p = params(draw); p["fee"] *= fee_mult; return run(data(), p, start, end, delay, minfee, cap)[0]
