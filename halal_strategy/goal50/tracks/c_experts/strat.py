"""Track c_experts, FROZEN: a committee of 11 rules that were frozen before (no new signal). Spot, coins only, never above 100% invested, cash earns 0%. Decide on the UTC close of day t, trade at the open of t+1.
EXPERTS  V1, D1, nonprice, cointrend, timing, selection, unified (its coin leg), learned, BTC above SMA50, BTC above SMA200, equal-weight trending coins. Each keeps its own paper book with costs from the first day of data (experts.py).
STATES   from BTC's close: RISE above SMA50 and SMA200 | DIP below SMA50 only | FALL below both | REBOUND above SMA50, below SMA200.
TRUST    log weight of expert i in state s = 1/2 x [ paper log growth on past days in s + 1/2 x paper log growth on all other past days ], weights sum to 1. Uses paper results up to the decision close, updates every day, no end date.
         1 instead of 1/2 would be the Bayes / Cover weight (= wealth earned); it is halved because the experts were written on the first years of their own record.
BOOK     RISE and REBOUND: sum of trust x each expert's wanted weights. DIP and FALL: all cash (no expert earned anything there). The whole account moves to target at the next open when the total gap exceeds 5% of equity (lines under .5% are left)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import functools, numpy as np, pandas as pd, experts as X
P0 = dict(eta=.5, rho=.5, fast=50, slow=200, gate=True, gap=.05, line=.005, split=False, breadth=.5, bn=60, half=0., ftl=0., equal=False)      # from 'split' on: research switches, off
STATES = ["none", "RISE", "DIP", "FALL", "REBOUND", "RISE-BROAD"]

def states(D, p):
    """market state at every close, from BTC's price only (split=True: a rise with alts leading is its own state)"""
    B = D.btc; c, f, s = D.C[:, B], D.sma(p["fast"])[:, B], D.sma(p["slow"])[:, B]; S = np.where(~np.isfinite(s), 0, np.where(c > s, np.where(c > f, 1, 2), np.where(c > f, 4, 3)))
    if p["split"]:
        r = D.ret(p["bn"]); ok = (D.age >= 200) & np.isfinite(r); ok[:, B] = False; br = ((r > r[:, [B]]) & ok).sum(1) / np.maximum(ok.sum(1), 1); S = np.where((S == 1) & (br >= p["breadth"]), 5, S)
    return S

def trust(G, S, p):
    """[days x experts] weights. Row t uses paper results up to and including close t; a day's result belongs to the state seen at the close before it."""
    T, M = G.shape; w = np.full((T, M), 1. / M)
    if p["equal"]: return w
    k = 6; E = np.zeros((k, M)); lam = .5 ** (1 / p["half"]) if p["half"] else 1.; inc = [0] * k
    for t in range(1, T):
        E *= lam; E[S[t - 1]] += G[t]; s = S[t]; L = (1 - p["rho"]) * E[s] + p["rho"] * E[1:].sum(0)
        if p["ftl"]:
            b = int(np.argmax(L))
            if L[b] > L[inc[s]] + p["ftl"]: inc[s] = b
            w[t] = np.eye(M)[inc[s]]
        else: L = p["eta"] * (L - L.max()); w[t] = np.exp(L) / np.exp(L).sum()
    return w

def params(draw, over):
    p = dict(P0, **over)
    if draw:
        r = np.random.default_rng(1000 + draw)
        for k in ("eta", "rho", "breadth", "half", "ftl", "gap", "line"): p[k] = float(p[k] * r.uniform(.8, 1.2))
        for k in ("fast", "slow", "bn"): p[k] = int(round(p[k] * r.uniform(.8, 1.2)))
        if over.get("rho") == 1.: p["rho"] = 1.
    return p

def decide(coins, draw, fee, over, papers=X.papers):
    """-> data, parameters, state per day, trust per day, target weights per day"""
    p = params(draw, over); D, G, W = papers(coins, draw, fee); S = states(D, p); w = trust(G, S, p); B = np.einsum("ti,itj->tj", w, W) * np.isfinite(D.C)
    if p["gate"]: B[(S == 2) | (S == 3)] = 0.
    B = np.nan_to_num(B); B = B / np.maximum(B.sum(1, keepdims=True), 1.); return D, p, S, w, B

@functools.lru_cache(maxsize=64)
def _targets(coins, draw, fee, over): D, p, _, _, B = decide(coins, draw, fee, dict(over)); D._c.clear(); D.sg.clear(); return D, p, B

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, **over):
    fee = .0015 * fee_mult; D, p, W = _targets(coins, draw, fee, tuple(sorted(over.items()))); a = max(D.idx.searchsorted(pd.Timestamp(start)) - 1, 0); b = D.idx.searchsorted(pd.Timestamp(end), "right") - 1
    return pd.Series(X.book(D, W, fee, p["gap"], p["line"], delay, a, b), D.idx[a:b + 1])
