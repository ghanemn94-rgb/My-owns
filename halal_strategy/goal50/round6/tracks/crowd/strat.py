"""crowd: a broad basket of coins, in or out by what the futures crowd does.
IN  (1) bitcoin above its 50-day mean: full size when small accounts do not believe the rise (their long/short ratio, 7-day mean, is not above its 30-day mean), half size when they do;
    (2) bitcoin below it: only when the market is washed out (7-day mean share of coins with negative funding: nothing at 30%, full at 50%) and small accounts are not leaning in;   otherwise cash.
WHAT the up to 40 least crowded eligible coins; a coin in the top third of premium, of futures/spot volume against its own 90 days, or of 7-day open-interest growth, or with a perpetual younger than 90 days, is left out. A missing value is the middle rank; an unknown ratio gives the size halfway between the two cases.
Each day's list is held 7 days (7 overlapping books). Decided at the close of t, filled at the open of t+1."""
import functools, numpy as np, pandas as pd, coins, info
BASE = dict(sma=50, nw=7, lo=.30, hi=.50, bf=7, bs=30, half=.5, cut=2/3, young=90, hf=7, hs=90, K=40, H=7, band=.005)
def params(draw=0):
    p = dict(BASE)
    if draw:
        r = np.random.default_rng(7000 + draw)
        for k, v in BASE.items(): p[k] = type(v)(round(v * r.uniform(.75, 1.25))) if isinstance(v, int) else v * r.uniform(.75, 1.25)
        p["hi"] = max(p["hi"], p["lo"] + .05)
    return p
@functools.lru_cache(maxsize=1)
def _data(): D = coins.load(); return D, info.load(D, "positioning"), info.market(D, "positioning")
def _rm(X, n, m): return pd.DataFrame(X).rolling(int(n), min_periods=max(1, int(m))).mean().values
def _v(x, n, share=.8): return pd.Series(x).rolling(int(n), min_periods=max(1, int(n * share))).mean().values
def _rank(X, EL):
    X = np.where(EL, X, np.nan); n = np.isfinite(X).sum(1)[:, None]; R = (pd.DataFrame(X).rank(axis=1, pct=True).values * n - .5) / np.maximum(n, 1); return np.where(np.isfinite(R), R, .5)
def gate(p, D, M):
    c = D.C[:, D.btc]; up = c > _v(c, p["sma"], 1.); neg = np.nan_to_num(_v(M["fund_share_neg"], p["nw"])); wash = np.clip((neg - p["lo"]) / (p["hi"] - p["lo"]), 0, 1)
    f, l = _v(M["ls_all_median"], p["bf"]), _v(M["ls_all_median"], p["bs"]); bel = np.where(np.isfinite(f + l), f > l, .5)       # 1 believed, 0 not; unknown (before 2021-12) = halfway
    return np.where(up, 1 - bel * (1 - min(p["half"], 1.)), wash * (1 - bel))
def picks(p, D, P):
    EL = D.EL; r = np.log(np.clip(P["fut_qv_to_spot"], 1e-4, None)); heat = _rm(r, p["hf"], p["hf"] * 2 // 3) - _rm(r, p["hs"], p["hs"] * 2 // 3)
    R = [_rank(X, EL) for X in (P["premium_mean_7d"], heat, P["oi_coins_chg_7d"])]; young = P["days_since_perp_listed"] < p["young"]; ok = EL & ~young
    for x in R: ok &= x < p["cut"]
    s = np.where(ok, -sum(R), -np.inf); o = np.argsort(-s, 1, kind="stable")[:, :p["K"]]; W = np.zeros(EL.shape)
    for t in range(len(W)): k = o[t][np.isfinite(s[t, o[t]])]; W[t, k] = 1 / max(len(k), 10)
    c = np.cumsum(W, 0); X = c.copy(); X[p["H"]:] -= c[:-p["H"]]; return np.clip(X / p["H"], 0, None) * EL      # a listed coin that is no longer eligible today is neither bought nor kept
def weights(draw=0):
    p = params(draw); D, P, M = _data(); return picks(p, D, P) * gate(p, D, M)[:, None]
def build(start, end, fee_mult=1.0, delay=0, draw=0):
    D = _data()[0]; W = weights(draw); W /= np.maximum(W.sum(1, keepdims=True), 1.); return coins.sim(D, W, start, end, fee=.0015 * fee_mult, band=params(draw)["band"], delay=delay)
