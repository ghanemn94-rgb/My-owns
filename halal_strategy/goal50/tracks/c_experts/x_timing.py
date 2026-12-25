"""Track 'timing' - frozen rules. Spot, long-only, gross <= 100%, cash earns 0%. Decide on the UTC close of day t, trade at the open of t+1 (+delay).
1 HOW MUCH  Three BTC channels (20/40/80 days). A channel switches on at a close at its n-day closing high and off at a close at its n/2-day closing low.
            exposure X = min(1, share of channels on / (2/3)) x min(1, 80% / BTC 20-day vol), vol factor never below 0.35.  -> 0 channels: all cash, 1: half, 2 or 3: full.
2 WHAT      BTC. If BTC > SMA200 and at least half of the coins beat BTC over 60 days: up to 4 alts (V1's selection), everything the alts do not use stays in BTC.
            alt eligible: 200 days old, close > SMA50, EMA20 > SMA50; ranked by .5*ret30 + .5*ret90; slot = X/4 * clip(50%/vol20, .4, 1.3).
3 EXITS     X = 0 -> cash. Alt: close < SMA50 (SMA75 once it has been up 40%), or rank > 8 while not yet up 40%, or rule 2 switches back to BTC. No peak stop, no cool-down, no weekday.
4 Checked daily; BTC resized only when it is off by more than 5% of equity (or to pay for an alt), alts trimmed only when the total exceeds X by more than 10%."""
import functools, numpy as np, pandas as pd
import universe as U
BASE = dict(n=(20, 40, 80), out=.5, full=2 / 3, vt=.80, vlo=.35, vn=20, slow=200, breadth=.50, bn=60, K=4, rank_out=8, w30=.5, r1=30, r2=90, sma=50, wide=75, widen=.40, ema=20, age=200, sv=.50, slo=.40, shi=1.30, smax=.40, resize=.05, band=.10)

@functools.lru_cache(maxsize=4)
def data(coins): return U.crypto(coins)

def params(draw):
    p = dict(BASE)
    if draw:
        r = np.random.default_rng(draw); f = lambda v: v * r.uniform(.8, 1.2); i = lambda v: max(int(round(f(v))), 2)
        p = {k: tuple(i(x) for x in v) if k == "n" else i(v) if isinstance(v, int) else f(v) for k, v in p.items()}; p["full"] = min(p["full"], 1.); p["vlo"] = min(p["vlo"], 1.)
    return p

def channel(c, n, m):
    s = pd.Series(c); hi = s.rolling(n, min_periods=n).max().values; lo = s.rolling(m, min_periods=m).min().values; up = np.zeros(len(c)); st = 0.
    for i in range(len(c)):
        if np.isfinite(hi[i]):
            if c[i] >= hi[i]: st = 1.
            elif c[i] <= lo[i]: st = 0.
        up[i] = st
    return up

def exposure(D, p):
    c = D.C[:, D.btc]; share = np.mean([channel(c, n, max(int(round(n * p["out"])), 2)) for n in p["n"]], 0); v = D.vol(p["vn"])[:, D.btc]
    cap = np.where(np.isfinite(v), np.clip(p["vt"] / v, p["vlo"], 1.), p["vlo"]); return np.where(np.isfinite(D.sma(p["slow"])[:, D.btc]), np.minimum(share / p["full"], 1.) * cap, 0.)

def simulate(D, start, end, p, fee=.0015, delay=0, detail=False):
    idx, C, O, B = D.idx, D.C, D.O, D.btc; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; X = exposure(D, p)
    f, wd, v20 = D.sma(p["sma"]), D.sma(p["wide"]), D.vol(20); score = p["w30"] * D.ret(p["r1"]) + (1 - p["w30"]) * D.ret(p["r2"]); rB = D.ret(p["bn"]); ok = (D.age >= p["age"]) & np.isfinite(C); alt = np.arange(C.shape[1]) != B
    n = (ok & alt).sum(1); br = ((rB > rB[:, [B]]) & ok & alt).sum(1) / np.maximum(n, 1); ALT = (n > 0) & (br >= p["breadth"]) & (C[:, B] > D.sma(p["slow"])[:, B]); trend = ok & alt & (C > f) & (D.ema(p["ema"]) > f) & np.isfinite(score)
    cash, pos, q, nav, expo, log, turn = 1., {}, [], [], [], [], 0.; W = np.zeros(C.shape)
    for t in range(i0 - 1, i1 + 1):
        if q and q[0][0] <= t:                                        # 1) execute yesterday's orders at today's open: sales first, buys limited to the cash there is
            orders = q.pop(0)[1]
            for j, d in orders:
                if d >= 0 or j not in pos: continue
                x = pos[j]; px = O[t, j] if O[t, j] > 0 else x["last"]; u = x["u"] if d == -np.inf else min(-d / x["ref"], x["u"]); x["u"] -= u; cash += u * px * (1 - fee); turn += u * px / eq
                if x["u"] <= 0: pos.pop(j)
            buy = [(j, d) for j, d in orders if d > 0 and O[t, j] > 0]; need = sum(d for _, d in buy); k = min(1., cash / (need * (1 + fee))) if need > 0 else 0.
            for j, d in buy:
                a = d * k; cash -= a * (1 + fee); turn += a / eq; px = O[t, j]; x = pos.setdefault(j, dict(u=0., e=px, pk=px, last=px, ref=px)); x["e"] = (x["e"] * x["u"] + a) / (x["u"] + a / px); x["u"] += a / px
        for j, x in pos.items():                                      # 2) mark at the close
            if C[t, j] > 0: x["last"] = C[t, j]
            x["pk"] = max(x["pk"], x["last"]); x["ref"] = x["last"]
        val = {j: x["u"] * x["last"] for j, x in pos.items()}; held = sum(val.values()); eq = cash + held; nav.append(eq); expo.append(held / eq)
        #                              # detail=True also logs the decision taken on the last close
        if q:                                                         # 3) (delay only) an order is still on its way: nothing new except going to cash
            if X[t] <= 0: q[0] = (q[0][0], [o for o in q[0][1] if o[1] < 0]); q.append((t + 1 + delay, [(j, -np.inf) for j in pos]))
            continue
        E = eq * X[t]; want = {}                                      # 4) decide on close t
        if E > 0:
            if ALT[t]:
                e = np.flatnonzero(trend[t]); L = e[np.argsort(-score[t, e], kind="stable")]; rk = {j: k + 1 for k, j in enumerate(L)}
                for j, x in pos.items():
                    won = x["pk"] / x["e"] - 1 >= p["widen"]
                    if j != B and np.isfinite(C[t, j]) and not x["last"] < (wd if won else f)[t, j] and (won or rk.get(j, 999) <= p["rank_out"]): want[j] = val[j]
                gone = set(pos) - set(want); free = p["K"] - len(want); used = sum(want.values())
                for j in L:
                    if free <= 0: break
                    if j in want or j in gone: continue
                    a = min(E / p["K"] * np.clip(p["sv"] / v20[t, j], p["slo"], p["shi"]), p["smax"] * E, max(E - used, 0.)); free -= 1
                    if a > .01 * eq: want[j] = a; used += a
                if used > E + p["band"] * eq: want = {j: w * E / used for j, w in want.items()}; used = E
                if E - used > .02 * eq: want[B] = E - used
            else: want[B] = E
        new = any(j not in pos for j in want if j != B); orders = []
        for j in set(pos) - set(want): orders.append((j, -np.inf))
        for j, w in want.items():
            d = w - val.get(j, 0.)
            if j not in pos or (abs(d) > p["resize"] * eq or (new and d < 0) if j == B else abs(d) > 1e-6 * eq): orders.append((j, d))
        orders.sort(); chg = dict(orders)
        for j in want: W[t, j] = (val.get(j, 0.) + chg.get(j, 0.)) / eq
        if orders: q.append((t + 1 + delay, orders))
        if detail: log.append((idx[t], tuple((D.names[j], round(d / eq, 6) if np.isfinite(d) else "all") for j, d in orders)))
    s = pd.Series(nav, index=idx[i0 - 1:i1 + 1]); return s.values / s.values[0], W

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    n = simulate(data(coins), start, end, params(draw), .0015 * fee_mult, delay); return n / n.iloc[0]
