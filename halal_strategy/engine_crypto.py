"""Sleeve 2 - halal spot crypto, V1 and D1. Decide on the UTC close of day t, trade at the open of t+1. Spot, long-only, cash earns 0%."""
import numpy as np, pandas as pd
from dataclasses import dataclass, replace
from common import DATA

@dataclass(frozen=True)
class CP:
    K: int = 4; rank_out: int = 8; w30: float = .5; w90: float = .5; fast: int = 50; slow: int = 200; wide: int = 75; ema: int = 20; band: float = 0.
    bear_cap: float = .50; vol_target: float = .80; cap_lo: float = .35; breadth: float = .50; breadth_n: int = 60; mindays: int = 200
    slot_vol: float = .50; slot_lo: float = .40; slot_hi: float = 1.30; slot_max: float = .40
    widen_at: float = .40; arm_ext: float = 1.50; arm_gain: float = .80; trail: float = .18; cool: int = 10; fee: float = .0015; weekday: int = 6
    use_bear: bool = True        # V1: BTC<SMA200 -> max 50% BTC only. D1 (False): no SMA200 distinction at all
    d1_btc_only: bool = False    # alternative reading of D1: below SMA200 still BTC-only, but uncapped
    use_volcap: bool = True; daily_mode: bool = False; keep_winners: bool = False; daily_entry: bool = False; allow_alt: bool = True; delay: int = 0; resize: float = .05; seed: int = -1
D1 = CP(use_bear=False, use_volcap=False)

class CryptoData:
    def __init__(s, file="crypto.pkl", last=None, drop=(), frames=None):
        d = frames or pd.read_pickle(DATA / file); C, O = d["close"], d["open"]
        if last is not None: C, O = C.loc[:last], O.loc[:last]
        keep = [c for c in C.columns if c not in drop]; C, O = C[keep], O[keep]; s.names = keep; s.btc = keep.index("BTC"); s.idx = C.index; s.dfC = C; s.C, s.O = C.values, O.values
        s.age = C.notna().cumsum().values; s._c = {}
        l = C.apply(lambda x: x.last_valid_index()); s.last = np.array([C.index.get_loc(v) if pd.notna(v) else -1 for v in l]); s.last[s.last == len(C) - 1] = len(C)      # still trading on the last row: not delisted
    def m(s, k, f):
        if k not in s._c: s._c[k] = f()
        return s._c[k]
    def sma(s, n): return s.m(("s", n), lambda: s.dfC.rolling(n, min_periods=n).mean().values)
    def ema(s, n): return s.m(("e", n), lambda: s.dfC.ewm(span=n, adjust=False, min_periods=n).mean().values)
    def ret(s, n): return s.m(("r", n), lambda: (s.dfC / s.dfC.shift(n) - 1).values)
    def vol(s, n=20): return s.m(("v", n), lambda: (s.dfC.pct_change(fill_method=None).rolling(n, min_periods=n).std() * 365 ** .5).values)

def regimes(D, p):
    c, f, sl = D.C[:, D.btc], D.sma(p.fast)[:, D.btc], D.sma(p.slow)[:, D.btc]; up = np.zeros(len(c), bool); st = False
    for i in range(len(c)):
        if np.isfinite(f[i]):
            if c[i] > f[i] * (1 + p.band): st = True
            elif c[i] < f[i] * (1 - p.band): st = False
        up[i] = st
    bull = c > sl; R = np.where(~up, 0, np.where(bull | (not (p.use_bear or p.d1_btc_only)), 2, 1)); R[~np.isfinite(sl)] = 0; return R      # 0 cash, 1 bear-bounce, 2 bull

def run(D, start, end, p=CP(), cap=25000., detail=False):
    idx = D.idx; i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; C, O, B = D.C, D.O, D.btc
    f, wd, em, v20 = D.sma(p.fast), D.sma(p.wide), D.ema(p.ema), D.vol(); score = p.w30 * D.ret(30) + p.w90 * D.ret(90); rB = D.ret(p.breadth_n)
    ok = (D.age >= p.mindays) & np.isfinite(C); R = regimes(D, p); alt = np.ones(len(D.names), bool); alt[B] = False; rng = np.random.default_rng(p.seed) if p.seed >= 0 else None
    capx = np.clip(p.vol_target / v20[:, B], p.cap_lo, 1.0) if p.use_volcap else np.ones(len(idx)); wk = idx.dayofweek.values == p.weekday
    n_alt = (ok & alt).sum(1); br = np.where(n_alt > 0, ((rB > rB[:, [B]]) & ok & alt).sum(1) / np.maximum(n_alt, 1), 0); ALT = (br >= p.breadth) & (n_alt > 0) & p.allow_alt
    trend = ok & (C > f) & (em > f) & np.isfinite(score); cash, pos, cool = cap, {}, {}; nav = np.full(len(idx), np.nan); trades, fills, q, pnl, costs = [], [], [], {}, 0.; mode = None; expo = np.zeros(len(idx)); modes = []
    for t in range(i0 - 1, i1 + 1):
        if q and q[0][0] <= t:
            sells, tgt = q.pop(0)[1]; eqd = None
            def close(j, why):
                nonlocal cash, costs
                x = pos.pop(j); px = O[t, j] if O[t, j] > 0 else x["last"]; v = x["n"] * px; c = v * p.fee; cash += v - c; costs += c; g = v - c + x["real"] - x["cost"]; pnl[j] = pnl.get(j, 0) + g
                fills.append((idx[t], D.names[j], "sell", v)); trades.append((D.names[j], x["t"], idx[t], x["e"], px, px / x["e"] - 1, g, why))
            for j, why in sells:
                if j in pos: close(j, why)
            for j, a in tgt:                                     # dollar deltas: reductions first
                if a < 0 and j in pos:
                    x = pos[j]; px = O[t, j]; n = min(-a / C[t - 1, j] if C[t - 1, j] > 0 else 0, x["n"]); v = n * px; c = v * p.fee; x["n"] -= n; x["real"] += v - c; cash += v - c; costs += c; fills.append((idx[t], D.names[j], "trim", v))
            need = sum(a for _, a in tgt if a > 0); sc = min(1., cash / (need * (1 + p.fee))) if need > 0 else 0
            for j, a in tgt:
                if a <= 0 or not O[t, j] > 0: continue
                a *= sc; c = a * p.fee; cash -= a + c; costs += c; px = O[t, j]; fills.append((idx[t], D.names[j], "buy", a))
                if j in pos: x = pos[j]; x["e"] = (x["e"] * x["n"] + a) / (x["n"] + a / px); x["n"] += a / px; x["cost"] += a + c
                else: pos[j] = dict(n=a / px, e=px, t=idx[t], pk=px, cost=a + c, real=0., prot=False, tr=False, last=px)
        for j, x in pos.items():
            if C[t, j] > 0: x["last"] = C[t, j]
            x["pk"] = max(x["pk"], x["last"]); g = x["pk"] / x["e"] - 1; x["prot"] = x["prot"] or g >= p.widen_at; x["tr"] = x["tr"] or g >= p.arm_gain or (x["last"] / f[t, j] >= p.arm_ext if f[t, j] > 0 else False)
        held = sum(x["n"] * x["last"] for x in pos.values()); eq = cash + held; nav[t] = eq; expo[t] = held / eq
        if t == i1: break
        reg = R[t]; act = wk[t] or t == i0 - 1 or R[t] != R[t - 1] or p.daily_entry; sells, tgt = [], []
        # --- protective exits, every day
        for j, x in pos.items():
            if t >= D.last[j]: sells.append((j, "delisted"))
            elif reg == 0: sells.append((j, "BTC<SMA50"))
            elif x["tr"] and x["last"] <= x["pk"] * (1 - p.trail): sells.append((j, "peak lock")); cool[j] = t + p.cool
            elif j != B and x["last"] < (wd if x["prot"] else f)[t, j]: sells.append((j, "SMA"))
        out = {j for j, _ in sells}
        if reg == 0: mode = None
        else:
            new = "BTC" if reg == 1 or not ALT[t] else "ALT"
            if act or p.daily_mode or mode is None: sw = new != mode; mode = new
            else: sw = False
            E = eq * (p.bear_cap if (reg == 1 and p.use_bear) else capx[t]); go = act or sw
            if mode == "BTC" and go:
                for j, x in pos.items():
                    if j != B and j not in out and not (p.keep_winners and x["prot"] and reg == 2): sells.append((j, "mode->BTC"))
                left = sum(x["n"] * x["last"] for j, x in pos.items() if j != B and j not in {k for k, _ in sells}); cur = pos[B]["n"] * pos[B]["last"] if B in pos and B not in out else 0.
                if t >= cool.get(B, -1) and B not in out:
                    d = max(E - left, 0) - cur
                    if abs(d) > p.resize * eq: tgt.append((B, d))
            elif mode == "ALT" and go:
                e = np.flatnonzero(trend[t]); s_ = score[t, e] if rng is None else rng.random(len(e)); L = e[np.argsort(-s_, kind="stable")]; r = {j: k + 1 for k, j in enumerate(L)}
                slot = lambda j: min(E / p.K * np.clip(p.slot_vol / v20[t, j], p.slot_lo, p.slot_hi), p.slot_max * E)
                for j, x in pos.items():
                    if j not in out and not x["prot"] and r.get(j, 999) > p.rank_out: sells.append((j, "rank"))
                out = {j for j, _ in sells}
                if B in pos and B not in out and pos[B]["n"] * pos[B]["last"] > 1.25 * slot(B):         # leaving BTC mode: BTC must fit a normal slot
                    if r.get(B, 999) <= p.K: tgt.append((B, slot(B) - pos[B]["n"] * pos[B]["last"]))
                    else: sells.append((B, "mode->ALT")); out.add(B)
                free = p.K - (len(pos) - len(out)); used = sum(x["n"] * x["last"] for j, x in pos.items() if j not in out) + sum(a for _, a in tgt)
                for j in L:
                    if free <= 0: break
                    if j in pos or t < cool.get(j, -1) or t >= D.last[j]: continue
                    a = min(slot(j), max(E - used, 0))
                    if a > .01 * eq: tgt.append((j, a)); used += a
                    free -= 1
        if sells or tgt: q.append((t + 1 + p.delay, (sells, tgt)))
        modes.append(0 if reg == 0 else 1 if reg == 1 else (2 if mode == "BTC" else 3))
    n = pd.Series(nav[i0:i1 + 1], index=idx[i0:i1 + 1]); n = pd.concat([pd.Series([cap], index=[idx[i0 - 1]]), n])
    if not detail: return n
    for j, x in pos.items(): pnl[j] = pnl.get(j, 0) + x["n"] * x["last"] + x["real"] - x["cost"]
    return dict(nav=n, trades=pd.DataFrame(trades, columns="sym buy sell pin pout ret pnl why".split()), fills=pd.DataFrame(fills, columns="date sym side usd".split()), costs=costs,
                pnl=pd.Series({D.names[j]: v for j, v in pnl.items()}).sort_values(ascending=False), expo=pd.Series(expo[i0:i1 + 1], index=idx[i0:i1 + 1]), modes=pd.Series(modes).value_counts(normalize=True).sort_index().round(3).to_dict())
