"""Sleeve 1 - halal S&P 500 momentum (v12c U3+U1 + SPSK). Decide on close t, trade at open t+1."""
import numpy as np, pandas as pd
from dataclasses import dataclass, replace, field
from common import DATA, RESULTS

@dataclass(frozen=True)
class SP:
    K: int = 6; rank_out: int = 12; w21: float = .5; w63: float = .5; w126: float = 0.; w252: float = 0.; L1: int = 21; L2: int = 63
    fast: int = 50; slow: int = 200; wide: int = 100; gate_sma: int = 200; gate_band: float = 0.
    widen_at: float = .30; trail_at: float = .80; trail: float = .15; trim_at: float = .35; trim_to: float = .22
    fee: float = .0003; weekday: int = 4; gate_mode: str = "liquidate"   # or "entries_only"
    entry_mode: str = "weekly"                                          # or "daily"
    latch: bool = True; idle_sukuk: bool = False; sizing: str = "equal"; sector_cap: int = 0; delay: int = 0; seed: int = -1; use_gate: bool = True; min_fee: float = 0.   # flat dollars added to every order (broker minimum)

class StockData:
    def __init__(s, sharia="sharia.pkl", last=None, drop=()):
        P = pd.read_pickle(DATA / "panel.pkl"); H = pd.read_pickle(DATA / sharia); bc, bo = pd.read_pickle(DATA / "bench_close.pkl"), pd.read_pickle(DATA / "bench_open.pkl")
        if last is not None: P = {k: (v.loc[:last] if k != "T" else v) for k, v in P.items()}; H = {k: (v.loc[:last] if isinstance(v, pd.DataFrame) else v) for k, v in H.items()}; bc, bo = bc.loc[:last], bo.loc[:last]
        cols = [c for c in P["close"].columns if H["ok"][c].any() and c not in drop]
        C = P["close"][cols]; s.last = np.array([C.index.get_loc(C[c].last_valid_index()) for c in cols]); s.last[s.last == len(C) - 1] = len(C)      # still trading on the last row: not delisted
        C = C.ffill(limit=5); O = P["open"][cols]; O = O.where(O.notna(), C.shift().where(C.notna()))   # isolated vendor holes: trade at last close
        for j, l in enumerate(s.last): C.iloc[l + 1:, j] = np.nan; O.iloc[l + 1:, j] = np.nan
        s.idx, s.names, s.C, s.O = C.index, cols, C.values, O.values; s.dfC = C
        s.member, s.halal = P["member"][cols].values, H["ok"][cols].values; s.cik = np.array([H["cik"].get(c, -1) for c in cols]); s.dvol = P["dvol"][cols].values
        import json; s.sic = np.array([int(json.load(open(DATA / f"sec/{int(k)}.sub.json"))["sic"] or 0) // 100 if k > 0 else 0 for k in s.cik])
        s.spy, s.spyO = bc.SPY.values, bo.SPY.values; s.sk, s.skO = bc.SPSK.values, bo.SPSK.values; s._c = {}; s.bench = bc
    def sma(s, n):
        if n not in s._c: s._c[n] = s.dfC.rolling(n, min_periods=n).mean().values
        return s._c[n]
    def ret(s, n):
        if ("r", n) not in s._c: s._c["r", n] = (s.dfC / s.dfC.shift(n) - 1).values
        return s._c["r", n]
    def vol(s, n=63):
        if ("v", n) not in s._c: s._c["v", n] = (s.dfC.pct_change(fill_method=None).rolling(n, min_periods=n).std() * 252 ** .5).values
        return s._c["v", n]
    def week_ends(s, weekday):
        """decision day = last session of each week on/before `weekday`"""
        if ("wk", weekday) not in s._c:
            iso = s.idx.isocalendar(); g = pd.DataFrame({"yw": (iso.year * 100 + iso.week).values, "ok": s.idx.dayofweek.values <= weekday, "i": np.arange(len(s.idx))}); k = g[g.ok].groupby("yw").i.max(); a = g.groupby("yw").i.min()
            wk = np.zeros(len(s.idx), bool); wk[k.reindex(a.index).fillna(a).astype(int).values] = True; s._c["wk", weekday] = wk
        return s._c["wk", weekday]
    def gate(s, n, band):
        k = ("g", n, band)
        if k not in s._c:
            m = pd.Series(s.spy).rolling(n).mean().values; g = np.zeros(len(m), bool); st = False
            for i in range(len(m)):
                if np.isnan(m[i]): continue
                if s.spy[i] > m[i] * (1 + band): st = True
                elif s.spy[i] < m[i] * (1 - band): st = False
                g[i] = st
            s._c[k] = g
        return s._c[k]

def run(D, start, end, p=SP(), cap=25000., detail=False):
    idx = D.idx; i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1
    C, O = D.C, D.O; f, sl, wd = D.sma(p.fast), D.sma(p.slow), D.sma(p.wide)
    score = p.w21 * D.ret(p.L1) + p.w63 * D.ret(p.L2)
    if p.w126: score = score + p.w126 * D.ret(126)
    if p.w252: score = score + p.w252 * (D.sma(1) * 0 + (D.dfC.shift(21) / D.dfC.shift(252) - 1).values)
    G = D.gate(p.gate_sma, p.gate_band) if p.use_gate else np.ones(len(idx), bool); elig = D.member & D.halal & (C > f) & (f > sl) & np.isfinite(score); rng = np.random.default_rng(p.seed) if p.seed >= 0 else None
    wk = D.week_ends(p.weekday)
    cash, pos, sk = cap, {}, 0.; nav = np.full(len(idx), np.nan); trades, fills = [], []; costs = 0.; pending = None; pnl = {}; V = D.vol() if p.sizing == "invvol" else None
    q = []            # queued order sets (delay>0 = extra latency)
    for t in range(i0 - 1, i1 + 1):
        # ---------- execution at the open of t of orders decided at close t-1-delay
        if q and q[0][0] <= t:
            sells, trims, buys, sk_t = q.pop(0)[1]
            for j, why in sells:
                if j not in pos: continue
                px = O[t, j]; x = pos.pop(j)
                if not px > 0: px = x["last"]
                v = x["n"] * px; c = v * p.fee + p.min_fee; cash += v - c; costs += c; fills.append((idx[t], D.names[j], "sell", v)); g = v - c + x["real"] - x["cost"]; pnl[j] = pnl.get(j, 0) + g
                trades.append((D.names[j], x["t"], idx[t], x["e"], px, px / x["e"] - 1, g, why))
            need = sum(a for _, a in buys)
            if sk_t == 0 and sk > 0 and p.idle_sukuk:            # idle cash lives in sukuk: sell only what the buys need
                a = min(sk * D.skO[t], max(need * (1 + p.fee) - cash - sum(w * O[t, j] for j, w in trims if j in pos and O[t, j] > 0), 0) / (1 - p.fee))
                if a > 1: sk -= a / D.skO[t]; cash += a * (1 - p.fee); costs += a * p.fee; fills.append((idx[t], "SPSK", "sell", a))
            elif sk_t == 0 and sk > 0:
                v = sk * D.skO[t]; c = v * p.fee + p.min_fee; cash += v - c; costs += c; fills.append((idx[t], "SPSK", "sell", v)); sk = 0.
            for j, w in trims:
                if j not in pos or not O[t, j] > 0: continue
                x = pos[j]; v = w * O[t, j]; c = v * p.fee + p.min_fee; x["n"] -= w; x["real"] += v - c; cash += v - c; costs += c; fills.append((idx[t], D.names[j], "trim", v))
            sc = min(1., max(cash - p.min_fee * len(buys), 0) / (need * (1 + p.fee))) if need > 0 else 0
            for j, a in buys:
                px = O[t, j]
                if not px > 0: continue
                a *= sc; c = a * p.fee + p.min_fee; cash -= a + c; costs += c; pos[j] = dict(n=a / px, e=px, t=idx[t], pk=px, cost=a + c, real=0., prot=False, tr=False, last=px); fills.append((idx[t], D.names[j], "buy", a))
            if (sk_t == 1 and sk == 0 or p.idle_sukuk and np.isfinite(D.sk[t - 1]) and cash > .02 * nav[t - 1]) and D.skO[t] > 0 and cash > 1:
                a = max(cash - p.min_fee, 0) / (1 + p.fee); sk += a / D.skO[t]; cash -= a * (1 + p.fee) + p.min_fee; costs += a * p.fee + p.min_fee; fills.append((idx[t], "SPSK", "buy", a))
        # ---------- mark to market at close t
        for j, x in pos.items():
            if C[t, j] > 0:
                x["last"] = C[t, j]; x["pk"] = max(x["pk"], x["last"]); g = (x["pk"] if p.latch else x["last"]) / x["e"] - 1; x["prot"] = g >= p.widen_at; x["tr"] = x["tr"] or x["pk"] / x["e"] - 1 >= p.trail_at
        eq = cash + sum(x["n"] * x["last"] for x in pos.values()) + (sk * D.sk[t] if sk else 0); nav[t] = eq
        if t == i1: break
        # ---------- decision on close t (nothing after t is read)
        sells, trims, buys = [], [], []; gate = G[t]; skt = -1
        for j in pos:
            if t >= D.last[j]: sells.append((j, "delisted"))
        out = {j for j, _ in sells}
        if not gate and p.gate_mode == "liquidate":
            sells += [(j, "gate") for j in pos if j not in out]; skt = 1 if np.isfinite(D.sk[t]) else -1
        else:
            r = None
            if wk[t] or p.entry_mode == "daily":
                e = np.flatnonzero(elig[t]); s_ = score[t, e] if rng is None else rng.random(len(e)); o = e[np.argsort(-s_, kind="stable")]; seen = set(); L = []
                for j in o:                                         # one line per company (GOOG/GOOGL)
                    if D.cik[j] not in seen: seen.add(D.cik[j]); L.append(j)
                r = {j: k + 1 for k, j in enumerate(L)}
                for j in o: r.setdefault(j, min(r[k] for k in L if D.cik[k] == D.cik[j]))
            for j, x in pos.items():
                if j in out: continue
                c = C[t, j]
                if not c > 0: continue
                if x["tr"] and c <= x["pk"] * (1 - p.trail): sells.append((j, "U3 trail"))
                elif c < (wd if x["prot"] else f)[t, j]: sells.append((j, "SMA"))
                elif wk[t] and not D.halal[t, j]: sells.append((j, "sharia"))
                elif wk[t] and not x["prot"] and r.get(j, 999) > p.rank_out: sells.append((j, "rank"))
                elif x["n"] * c > p.trim_at * eq: trims.append((j, x["n"] - p.trim_to * eq / c))
            out = {j for j, _ in sells}
            if gate and (wk[t] or p.entry_mode == "daily"):
                keep = [j for j in pos if j not in out]; ck = {D.cik[j] for j in keep}; free = p.K - len(keep); sec = [D.sic[j] for j in keep]
                for j in L:
                    if free <= 0: break
                    if j in pos or D.cik[j] in ck or t >= D.last[j]: continue
                    if p.sector_cap and sec.count(D.sic[j]) >= p.sector_cap: continue
                    w = 1 / p.K
                    if V is not None: w *= np.clip(.30 / V[t, j], .5, 1.3) if V[t, j] > 0 else 1
                    buys.append((j, w * eq)); free -= 1; sec.append(D.sic[j])
            if gate: skt = 0
            elif np.isfinite(D.sk[t]): skt = 1
        if sells or trims or buys or (skt == 1 and sk == 0) or (skt == 0 and sk > 0): q.append((t + 1 + p.delay, (sells, trims, buys, skt)))
    nav = pd.Series(nav[i0:i1 + 1], index=idx[i0:i1 + 1]); nav = pd.concat([pd.Series([cap], index=[idx[i0 - 1]]), nav])
    if not detail: return nav
    for j, x in pos.items(): pnl[j] = pnl.get(j, 0) + x["n"] * x["last"] + x["real"] - x["cost"]
    return dict(nav=nav, trades=pd.DataFrame(trades, columns="sym buy sell pin pout ret pnl why".split()), fills=pd.DataFrame(fills, columns="date sym side usd".split()), costs=costs,
                pnl=pd.Series({D.names[j]: v for j, v in pnl.items()}).sort_values(ascending=False), open={D.names[j]: x for j, x in pos.items()})
