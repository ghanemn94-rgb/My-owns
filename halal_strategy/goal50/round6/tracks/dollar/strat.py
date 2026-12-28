"""Track dollar.
Gate (daily), three votes: full size when price and buyers both say yes; half size when only one of these two says yes and the USDT vote agrees; otherwise cash.
  1 price   BTC above its 50-day mean
  2 buyers  taker-buy share of the median eligible coin: 30-day mean above its 180-day mean
  3 USDT    USDT price in dollars on Coinbase: 7-day mean above its 90-day mean (before 2021-05, when it has no candle: the median coin's Coinbase premium, which is the same rate seen through the coins)
Pick (two half books, each renewed every 7 days, 3-4 days apart; 10 coins each, equal weights): sum of ranks  + Coinbase share of volume rising (7d - 30d)  + Coinbase premium against BTC (30d)  + taker-buy share (30d)  - trades surge (7d / 90d).
Coins on Coinbase and coins not on Coinbase are ranked as two separate groups and enter by their percentile inside the group, so being listed is worth nothing; a missing value is the middle rank.
Coins in their first 30 days on Coinbase are not bought."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import functools, warnings, numpy as np, pandas as pd, coins, info
warnings.filterwarnings("ignore")
BASE = dict(sma=50, gs=30, gl=180, us=7, ul=90, half=.5, K=10, every=7, phase=0, s1=7, s2=30, pw=30, tw=30, n1=7, n2=90, new=30, w_share=1., w_prem=1., w_taker=1., w_trades=1.)
def params(draw=0):
    """draw = 0: the strategy; draw = 1, 2, ...: every number moved by up to +-30%, random rebalance day"""
    p = dict(BASE)
    if draw:
        g = np.random.default_rng(1000 + draw)
        for k, v in BASE.items():
            if k == "phase": continue
            x = v * g.uniform(.7, 1.3); p[k] = x if isinstance(v, float) else max(int(round(x)), 2)
        p["phase"] = int(g.integers(0, p["every"]))
    return p
@functools.lru_cache(maxsize=1)
def _data():
    D = coins.load(); d = pd.read_parquet(os.environ["COINS_DIR"] + "/coinbase.parquet", columns=["date", "ent", "cb_qv", "cb_premium", "cb_premium_rel", "days_since_cb_list"]); d = d[d.ent.isin(D.ent) & d.date.isin(D.idx)]
    i = D.idx.get_indexer(d.date); j = pd.Index(D.ent).get_indexer(d.ent); X = {}
    for c in ("cb_qv", "cb_premium", "cb_premium_rel", "days_since_cb_list"): M = np.full(D.C.shape, np.nan); M[i, j] = d[c].values.astype(float); X[c] = M
    X["mkt"] = info.market(D, "coinbase"); return D, X
def _sum(M, w): return pd.DataFrame(M).rolling(w, min_periods=int(np.ceil(.7 * w))).sum().values
def _mean(M, w): return pd.DataFrame(M).rolling(w, min_periods=int(np.ceil(.7 * w))).mean().values
def _above(v, a, b): f = lambda w: pd.Series(v).rolling(w, min_periods=int(np.ceil(.7 * w))).mean(); return (f(a) > f(b)).values
def rank(M, E, L):
    """-0.5..0.5 among the coins of E with a value, listed (L) and not listed ones separately; no value = 0 = middle"""
    A = np.zeros(E.shape)
    for G in (E & L, E & ~L):
        R = pd.DataFrame(np.where(G, M, np.nan)).rank(axis=1, pct=True).values; n = np.isfinite(R).sum(1, keepdims=True); A += np.nan_to_num(R - (n + 1) / (2 * np.maximum(n, 1)))
    return A
def gate(p):
    D, X = _data(); b = pd.Series(D.C[:, D.btc]); up = (b > b.rolling(p["sma"]).mean()).values
    buy = _above(np.nanmedian(np.where(D.EL, D.TBQ / np.where(D.QV > 0, D.QV, np.nan), np.nan), 1), p["gs"], p["gl"])
    Q = np.where(D.EL, X["cb_premium"], np.nan); med = np.where(np.isfinite(Q).sum(1) >= 4, np.nanmedian(Q, 1), X["mkt"]["btc_premium"]); u = X["mkt"]["usdt_usd"] - 1; usd = _above(np.where(np.isfinite(u), u, med), p["us"], p["ul"])
    return up, buy, usd
def score(p):
    D, X = _data(); E = D.EL; cb = X["cb_qv"]; L = np.isfinite(cb); q = np.where(L, D.QV, np.nan); sh = lambda w: _sum(cb, w) / (_sum(cb, w) + _sum(q, w))
    s = p["w_share"] * rank(sh(p["s1"]) - sh(p["s2"]), E, L) + p["w_prem"] * rank(_mean(X["cb_premium_rel"], p["pw"]), E, L) + p["w_taker"] * rank(_sum(D.TBQ, p["tw"]) / _sum(D.QV, p["tw"]), E, L) - p["w_trades"] * rank(np.log(_mean(D.N, p["n1"]) / _mean(D.N, p["n2"])), E, L)
    d = X["days_since_cb_list"]; E = E & ~((d >= 0) & (d <= p["new"])); return rank(s, E, L), E
def exposure(p): up, buy, usd = gate(p); return np.where(up & buy, 1., np.where((up | buy) & usd, p["half"], 0.))
def book(s, E, p): return .5 * _book(s, E, p, 0) + .5 * _book(s, E, p, int(round(p["every"] / 2)))
def _book(s, E, p, shift):
    T, N = E.shape; W = np.zeros((T, N)); c = np.zeros(N)
    for t in range(T):
        if (t + p["phase"] + shift) % p["every"] == 0:
            j = np.flatnonzero(E[t]); c = np.zeros(N); c[j[np.argsort(-s[t, j], kind="stable")[:p["K"]]]] = 1 / p["K"]
        else: c = np.where(E[t], c, 0.)          # no longer eligible: out until the next list, so that no coin outside E[t] is ever bought when the gate opens or a weight is topped up
        W[t] = c
    return W
def weights(draw=0, p=None):
    p = p or params(draw); s, E = score(p); return book(s, E, p) * exposure(p)[:, None]
def build(start, end, fee_mult=1.0, delay=0, draw=0): return coins.sim(_data()[0], weights(draw), start, end, fee=.0015 * fee_mult, delay=delay)
