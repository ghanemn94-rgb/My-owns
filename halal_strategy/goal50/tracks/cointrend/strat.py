"""PER-COIN TREND PORTFOLIO (frozen rule = BASE below; the other switches are the variants that were tested). Every eligible coin has its own trend score s in [0,1] = share of look-backs that are 'long'.
Each coin owns an inverse-volatility share of the book and is invested s of that share; what does not trend is idle (see P.idle).
Decide on the UTC close of day t, trade at the open of t+1(+delay). Spot, long-only, gross <= 100%, cash earns 0%."""
import functools, numpy as np, pandas as pd
from dataclasses import dataclass, replace
import universe as U

@dataclass(frozen=True)
class P:
    sig: str = "donch"                                   # donch: published Donchian ensemble (entry at n-day high, exit at the ratcheting mid-channel); sma: close above its n-day average
    looks: tuple = (5, 10, 20, 30, 60, 90, 150, 250, 360)
    vol_n: int = 90                                      # window of the volatility used for sizing
    mindays: int = 200                                   # history a coin needs before it may be held
    size: str = "share"                                  # share: inverse-vol share of ALL eligible coins; norm: of the trending ones only, each alt capped at `cap`
    cap: float = .25
    idle: str = "cash"                                   # cash | btc (idle x BTC's own score goes to BTC) | stk (halal stock index) | btcstk (BTC first, then stocks)
    dual: bool = False                                   # an alt also needs its price in BTC to trend (score = min of the two), otherwise its share falls to BTC through `idle`
    band: float = .20                                    # re-trade a line only when it is this far off target (relative) ...
    minw: float = .01                                    # ... and by at least this much of equity
    lag: int = 3; stk_band: float = .10; weekday: int = 6; fee: float = .0015; fee_stk: float = .0003; delay: int = 0
    only_btc: bool = False; shuffle: int = 0             # research controls, never used by build()

@functools.lru_cache(maxsize=4)
def data(coins):
    D = U.crypto(coins); D.F = D.dfC.ffill(limit=10); D.sg = {}; return D
@functools.lru_cache(maxsize=1)
def stock_nav():
    import engine_stocks as ES
    S = ES.StockData(); return U.halal_index(S, S.idx[30], S.idx[-1])

def donch(F, n):
    X = F.values; hi, lo = F.rolling(n, min_periods=n).max().values, F.rolling(n, min_periods=n).min().values; mid = (hi + lo) / 2
    s = np.full(X.shape, np.nan); on = np.zeros(X.shape[1], bool); stop = np.full(X.shape[1], -np.inf)
    for t in range(len(X)):
        k = np.isfinite(hi[t]); hit = on & (X[t] <= stop); on = on & ~hit & k; new = ~on & ~hit & k & (X[t] >= hi[t]); on = on | new
        stop = np.where(on, np.where(new, mid[t], np.maximum(stop, np.nan_to_num(mid[t], nan=-np.inf))), -np.inf); s[t, k] = on[k]
    return s
def score(D, p, rel=False):
    k = (p.sig, p.looks, rel); X = D.F.div(D.F.iloc[:, D.btc], axis=0) if rel else D.F
    if k not in D.sg:
        f = donch if p.sig == "donch" else (lambda F, n: (F > F.rolling(n, min_periods=n).mean()).where(F.rolling(n, min_periods=n).mean().notna()).astype(float).values)
        L = [f(X, n) for n in p.looks]; c = sum(np.isfinite(x) for x in L); D.sg[k] = np.where(c > 0, sum(np.nan_to_num(x) for x in L) / np.maximum(c, 1), 0.)
    return D.sg[k]

def targets(D, p):
    """crypto target weights decided at each close"""
    s = score(D, p); k = ("v", p.vol_n)
    if k not in D.sg: D.sg[k] = (D.F.pct_change(fill_method=None).rolling(p.vol_n, min_periods=min(p.vol_n, 60)).std() * 365 ** .5).values
    v = D.sg[k]; ok = (D.age >= p.mindays) & np.isfinite(D.C) & (v > 0); B = D.btc
    if p.dual: r = np.minimum(s, score(D, p, True)); r[:, B] = s[:, B]; s = r
    if p.only_btc: ok = ok & (np.arange(ok.shape[1]) == B)
    if p.shuffle:                                        # control: every coin gets another coin's score, shares unchanged
        r = np.random.default_rng(p.shuffle); q = r.permutation(s.shape[1]); s = np.where(ok, s, np.nan); s2 = s.copy()
        for t in range(len(s)):
            e = np.flatnonzero(ok[t]); e = e[np.argsort(q[e])]; s2[t, e] = s[t, np.roll(e, 1)]
        s = np.nan_to_num(s2)
    iv = np.where(ok, 1 / np.where(v > 0, v, 1), 0.); s = np.where(ok, s, 0.)
    if p.size == "share": W = s * iv / np.maximum(iv.sum(1, keepdims=True), 1e-12)
    else:
        W = s * iv; W = W / np.maximum(W.sum(1, keepdims=True), 1e-12); c = np.full(W.shape[1], p.cap); c[B] = 1.; W = np.minimum(W, c)
    if p.idle in ("btc", "btcstk"): W[:, B] += (1 - W.sum(1)) * s[:, B]
    return W

def run(D, start, end, p, detail=False):
    idx, C, O, W = D.idx, D.C, D.O, targets(D, p); i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; m = C.shape[1]
    stk = p.idle in ("stk", "btcstk")
    if stk: z = stock_nav(); sess = np.isin(idx.values, z.index.values); z = z.reindex(idx, method="ffill").values
    wk = idx.dayofweek.values == p.weekday; n = np.zeros(m); last = np.zeros(m); cash, sh, way, q, sq = 1., 0., [], [], []; nav = np.full(len(idx), np.nan); ex = np.zeros((len(idx), 3)); turn = 0.; cost = 0.
    for t in range(i0 - 1, i1 + 1):
        for w in [w for w in way if w[0] <= t and w[2] == "cash"]: cash += w[1]; way.remove(w)          # money back from the broker
        if q and q[0][0] <= t:                                                                          # crypto orders at the open
            _, tgt = q.pop(0); px = np.where(O[t] > 0, O[t], 0.)
            for j, x in tgt.items():
                if x < n[j]:
                    pj = px[j] if px[j] > 0 else last[j]; a = (n[j] - x) * pj; cash += a * (1 - p.fee); cost += a * p.fee; turn += a / nav[t - 1]; n[j] = x
            buy = {j: (x - n[j]) * px[j] for j, x in tgt.items() if x > n[j] and px[j] > 0}; need = sum(buy.values()) * (1 + p.fee); sc = min(1., max(cash, 0) / need) if need > 0 else 0
            for j, a in buy.items(): a *= sc; n[j] += a / px[j]; cash -= a * (1 + p.fee); cost += a * p.fee; turn += a / nav[t - 1]
        for j in np.flatnonzero((n > 0) & ~np.isfinite(C[t])):                                          # price series ended: out at the last price
            if t - D.last[j] > 0: cash += n[j] * last[j] * (1 - p.fee); n[j] = 0.
        last = np.where(np.isfinite(C[t]), C[t], last)
        if stk and sess[t]:                                                                             # stock side trades at the session close
            for w in [w for w in way if w[0] <= t and w[2] == "stk"]: sh += w[1] * (1 - p.fee_stk) / z[t]; way.remove(w)
            for w in [w for w in sq if w[0] <= t]:
                a = min(w[1], sh * z[t]); sh -= a / z[t]; way.append((t + p.lag, a * (1 - p.fee_stk), "cash")); sq.remove(w)
        cr = n * last; S = sh * z[t] if stk else 0.; tr = sum(w[1] for w in way); eq = cash + cr.sum() + S + tr; nav[t] = eq; ex[t] = cr.sum() / eq, S / eq, cr[D.btc] / eq
        if t == i1: break
        w = W[t]; cur = cr / eq; g = {}
        for j in np.flatnonzero((w > 0) | (n > 0)):
            d = abs(w[j] - cur[j])
            if (w[j] == 0 and n[j] > 0) or (d >= p.minw and d > p.band * max(w[j], cur[j])): g[j] = w[j] * eq / last[j]
        if g: q.append((t + 1 + p.delay, g))
        if stk:                                                                                         # one dollar, one place: only spare crypto cash may leave, and it is away for `lag` days
            G = w.sum() * eq; spare = eq - G; back = sum(x[1] for x in way if x[2] == "cash") + sum(x[1] for x in sq); there = S + sum(x[1] for x in way if x[2] == "stk") - sum(x[1] for x in sq)
            if there - spare > p.stk_band * eq or (w.sum() >= .99 and there > 0): sq.append((t + 1 + p.delay, there - max(spare, 0)))
            elif wk[t] and spare - there > p.stk_band * eq:
                a = min(spare - there, cash - max(G - cr.sum(), 0))
                if a > p.stk_band * eq: cash -= a; way.append((t + 1 + p.delay + p.lag, a, "stk"))
    r = pd.Series(nav[i0 - 1:i1 + 1], idx[i0 - 1:i1 + 1]); r = r / r.iloc[0]
    if not detail: return r
    yrs = (i1 - i0 + 1) / 365.25; return dict(nav=r, expo=pd.DataFrame(ex[i0:i1 + 1], idx[i0:i1 + 1], ["crypto", "stk", "btc"]), turn=turn / yrs, cost=cost)

BASE = P(idle="btc", dual=True)                        # FROZEN: Donchian ensemble, alt must trend in USD and in BTC, idle x BTC score -> BTC, rest cash
def jitter(p, draw):
    r = np.random.default_rng(draw); f = lambda v: v * r.uniform(.8, 1.2); i = lambda v: max(2, int(round(f(v)))); k = r.uniform(.8, 1.2)
    return replace(p, looks=tuple(max(3, int(round(n * k))) for n in p.looks), vol_n=i(p.vol_n), mindays=i(p.mindays), cap=f(p.cap), band=f(p.band), minw=f(p.minw), stk_band=f(p.stk_band), weekday=int(r.integers(0, 7)))
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, p=None):
    p = p or BASE; p = jitter(p, draw) if draw else p
    return run(data(coins), start, end, replace(p, fee=p.fee * fee_mult, fee_stk=p.fee_stk * fee_mult, delay=delay))
