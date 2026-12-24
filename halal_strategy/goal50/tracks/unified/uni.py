"""Unified cross-asset account: coins + halal S&P 500 stocks + halal index share one ledger and one ranking.
Calendar = every UTC day. Decision at the close of day t (coins: 24:00 UTC of t; stocks: last session close <= t, i.e. 21:00 UTC at the latest).
Execution: coins at the open of t+1; stocks/index at the first session open >= t+1. Money sold at the coin venue on day d is usable at the stock venue from d+LAG,
money sold at the stock venue on day d (14:30 UTC) is usable for coins from the open of d+LAG+1 (the 00:00 open of d+LAG is less than LAG x 24h later)."""
import numpy as np, pandas as pd
from dataclasses import dataclass
import engine_crypto as EC, engine_stocks as ES, universe as U

DUST = 1e-4                                                          # no order below 0.01% of the account
@dataclass(frozen=True)
class P:
    K: int = 4; hold: int = 8; h1: int = 30; h2: int = 90            # slots; stay-in rank; trend horizons in calendar days (stocks: x 252/365 sessions)
    score: str = "growth"; k: float = .25; s: float = 1.            # s: share of a name's own trend in excess of its class (BTC / halal index) that is believed
    # growth: k*m-(1-k)*s2/2 | z: m/s | raw: V1's mean simple return
    c_fast: int = 50; c_slow: int = 200; c_wide: int = 75; c_ema: int = 20; breadth: float = .5; breadth_n: int = 60; bear_cap: float = .5; vt: float = .8; cap_lo: float = .35; slot_vol: float = .5
    c_widen: float = .4; c_trail_at: float = .8; c_trail: float = .18; arm_ext: float = 1.5; cool: int = 10; mindays: int = 200
    s_fast: int = 50; s_slow: int = 200; s_wide: int = 100; s_widen: float = .3; s_trail_at: float = .8; s_trail: float = .15; gate: int = 200
    fee_c: float = .0015; fee_s: float = .0003; lag: int = 3; delay: int = 0; weekday: int = 6; resize: float = .05; min_move: float = .02
    coins: bool = True; stocks: bool = True; index: bool = True      # ablations: what may be held
    compete: object = True                                           # 'class': all K slots go to coins if BTC's own score beats the halal index's, else to the stock side. False: coins always own all K slots when BTC is in an uptrend (V1 has first call on the money)
    park: str = "always"                                             # idle coin-venue money goes to the stock venue: always | bear (only while BTC < its slow SMA) | reserve (the coin venue keeps what coins could be asked to deploy at the next signal) | never

class Data:
    def __init__(s, coins="user", last=None, SD=None):
        s.c = U.crypto(coins) if last is None else _trunc_crypto(coins, last); s.s = SD if SD is not None else ES.StockData(last=last); s.idx = s.c.idx; S = s.s; s._m = {}
        a = pd.DataFrame(S.member & S.halal, S.idx, S.names).shift(1).fillna(False).astype(bool).values; n = np.maximum(a.sum(1), 1); prev = S.dfC.shift(1).values
        r = np.where(a, S.C / prev - 1, np.nan); g = np.where(a, S.O / prev - 1, np.nan); r = np.nan_to_num(np.nanmean(np.where(np.isfinite(r), r, np.nan), 1)); g = np.nan_to_num(np.nanmean(np.where(np.isfinite(g), g, np.nan), 1))
        s.ic = np.cumprod(1 + r - .005 / 252); s.io = np.r_[1., s.ic[:-1]] * (1 + g)                 # halal index: same definition as universe.halal_index, plus an open
        pos = S.idx.searchsorted(s.idx, "right") - 1; s.map = pos; s.sess = (pos >= 0) & (S.idx.values[np.maximum(pos, 0)] == s.idx.values)     # last session <= calendar day
    def m(s, k, f):
        if k not in s._m: s._m[k] = f()
        return s._m[k]
def _trunc_crypto(coins, last):
    D = U.crypto(coins); L = pd.Timestamp(last); C, O = D.dfC.loc[:L], pd.DataFrame(D.O, D.idx, D.names).loc[:L]; X = EC.CryptoData(frames=dict(close=C, open=O)); X.age = D.age[:len(C)]; return X

def scores(p, df, per_year, cls=None):
    q = per_year / 365; a, b = max(int(round(p.h1 * q)), 2), max(int(round(p.h2 * q)), 3)
    if p.score == "raw": return (.5 * (df / df.shift(a) - 1) + .5 * (df / df.shift(b) - 1)).values
    l = np.log(df); m = .5 * (l - l.shift(a)) * per_year / a + .5 * (l - l.shift(b)) * per_year / b; s2 = l.diff().rolling(b, min_periods=b).var() * per_year
    if p.s < 1 and cls is not None: b0 = pd.DataFrame({'x': cls}); lb = np.log(b0.x); mb = .5 * (lb - lb.shift(a)) * per_year / a + .5 * (lb - lb.shift(b)) * per_year / b; m = m.mul(p.s).add((1 - p.s) * mb, axis=0)
    return (m / s2 ** .5 if p.score == "z" else p.k * m - (1 - p.k) * s2 / 2).values

def run(D, start, end, p=P(), cap=1., detail=False):
    c, S, idx = D.c, D.s, D.idx; i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; B = c.btc
    # ---- coin signals (calendar days)
    cp = EC.CP(fast=p.c_fast, slow=p.c_slow); R = EC.regimes(c, cp); f, wd, em, v20, rB = c.sma(p.c_fast), c.sma(p.c_wide), c.ema(p.c_ema), c.vol(), c.ret(p.breadth_n); slow = c.sma(p.c_slow)[:, B]
    ok = (c.age >= p.mindays) & np.isfinite(c.C); alt = np.ones(len(c.names), bool); alt[B] = False; na = (ok & alt).sum(1); br = np.where(na > 0, ((rB > rB[:, [B]]) & ok & alt).sum(1) / np.maximum(na, 1), 0); ALT = (br >= p.breadth) & (na > 0)
    sc = D.m(("sc", p.score, p.k, p.s, p.h1, p.h2), lambda: scores(p, c.dfC, 365, c.dfC.iloc[:, B])); ctr = ok & (c.C > f) & (em > f) & np.isfinite(sc); capx = np.clip(p.vt / v20[:, B], p.cap_lo, 1.)
    # ---- stock signals (sessions)
    sf, ssl, swd = S.sma(p.s_fast), S.sma(p.s_slow), S.sma(p.s_wide); ic = pd.Series(D.ic, S.idx); ss = D.m(("ss", p.score, p.k, p.s, p.h1, p.h2), lambda: scores(p, S.dfC, 252, ic)); si = D.m(("si", p.score, p.k, p.s, p.h1, p.h2), lambda: scores(p, ic.to_frame(), 252)[:, 0]); sel = S.member & S.halal & (S.C > sf) & (sf > ssl) & np.isfinite(ss)
    gma = pd.Series(D.ic).rolling(p.gate, min_periods=p.gate).mean().values; gate = D.ic > gma
    # ---- one ledger: cc / cs = cash at coin / stock venue, tr = money on the way [(first usable day, venue, amount)]
    cc, cs, tr = cap, 0., []; pc, ps, ix = {}, {}, 0.; wc, ws = {}, {}; ex_c, ex_s = set(), set(); idx_on = False; coolT = {}; q = []; mode = None
    res = 0.; mv = p.resize if p.park == "reserve" else p.min_move; nav = np.full(len(idx), np.nan); W = np.zeros((len(idx), 5)); led = []; ntr = 0; turn = 0.; pnl = dict(coin=0., stock=0., index=0.); eq = cap; costs = 0.; log = []; assert D.map[i0 - 1] >= 0
    def flow(v): return sum(a for _, w, a in tr if w == v)
    for t in range(i0 - 1, i1 + 1):
        s = D.map[t]; g0 = (cc + cs + sum(a for *_, a in tr))
        for x in [x for x in tr if x[0] <= t]:                       # arrivals
            tr.remove(x)
            if x[1] == "c": cc += x[2]
            else: cs += x[2]
        while q and q[0][0] <= t:                                    # decisions that become active this morning
            _, xc, xs, nc, ns, on, act, rs = q.pop(0); res = rs if act else res; ex_c |= xc & set(pc); ex_s |= xs & set(ps); idx_on = on
            for j in xc: wc.pop(j, None)
            for j in xs: ws.pop(j, None)
            if act:
                wc = {}; ws = {}
                for j, w in nc.items():                              # w = target weight; only BTC is ever resized, other names are bought once
                    v = pc[j]["n"] * pc[j]["last"] if j in pc and j not in ex_c else 0.; d = w * eq - v
                    if j == B and v > 0 and abs(d) <= p.resize * eq: continue
                    if d < 0:
                        if not c.O[t, j] > 0: continue                    # audit fix: no open today, no trim (a NaN price used to turn cash into NaN)
                        x = pc[j]; px = c.O[t, j]; n = min(-d / x["last"], x["n"]); u = n * px; x["n"] -= n; cc += u * (1 - p.fee_c); costs += u * p.fee_c; turn += u / eq; log.append((t, 'c', c.names[j], -n, px))
                    else: wc[j] = d
                ws = {j: w * eq - (ps[j]["n"] * ps[j]["last"] if j in ps else 0.) for j, w in ns.items()}; ws = {j: a for j, a in ws.items() if a > 0}
        # ---- 00:00 UTC, coin venue: sells, buys, then surplus leaves
        for j in sorted(ex_c):
            x = pc.pop(j, None)
            if x: px = c.O[t, j] if c.O[t, j] > 0 else x["last"]; log.append((t, 'c', c.names[j], -x['n'], px)); u = x["n"] * px; cc += u * (1 - p.fee_c); costs += u * p.fee_c; turn += u / eq
        ex_c = set(); need = sum(wc.values()) * (1 + p.fee_c)
        if need > 0 and cc > DUST * eq:
            z = min(1., cc / need)
            for j in list(wc):
                px = c.O[t, j]
                if not px > 0: wc.pop(j); continue
                a = wc[j] * z; cc -= a * (1 + p.fee_c); costs += a * p.fee_c; turn += a / eq; wc[j] -= a; log.append((t, 'c', c.names[j], a / px, px))
                if j in pc: x = pc[j]; x["e"] = (x["e"] * x["n"] + a) / (x["n"] + a / px); x["n"] += a / px
                else: pc[j] = dict(n=a / px, e=px, pk=px, last=px, prot=False, tr=False)
                if wc[j] < DUST * eq: wc.pop(j)
        needc = max(sum(wc.values()) * (1 + p.fee_c) - max(cc, 0) - flow("c"), 0); surplus = cc if not wc else 0.
        if p.park == 'reserve': gap = res * eq - sum(x['n'] * x['last'] for x in pc.values()) - cc - flow('c'); needc = max(needc, gap); surplus = min(max(-gap, 0), surplus)
        may = p.park in ("always", "reserve") or (p.park == "bear" and c.C[t - 1, B] < slow[t - 1]); wants = (sum(ws.values()) if not (p.index and idx_on) else np.inf) - cs - flow("s")
        if may and (p.stocks or p.index) and idx_on and min(surplus, wants) > mv * eq: a = min(surplus, wants); cc -= a; tr.append((t + p.lag, "s", a)); ntr += 1; log.append((t, 'c', '->s', a, 1.))
        # ---- 14:30 UTC, stock venue (sessions only)
        if D.sess[t]:
            for j in sorted(ex_s):
                x = ps.pop(j, None)
                if x: o = S.O[s, j] if S.O[s, j] > 0 else x["last"]; log.append((t, 's', S.names[j], -x['n'], o)); u = x["n"] * o; cs += u * (1 - p.fee_s); costs += u * p.fee_s; turn += u / eq
            ex_s = set(); nb = sum(ws.values()) * (1 + p.fee_s); needc = needc if needc > mv * eq else 0.; short = needc + nb - cs; px = D.io[s]
            if ix > 0 and (not idx_on or short > DUST * eq): u = ix * px if not idx_on else min(short / (1 - p.fee_s), ix * px); ix -= u / px; log.append((t, 's', 'INDEX', -u / px, px)); cs += u * (1 - p.fee_s); costs += u * p.fee_s; turn += u / eq
            if ix * px < 1e-9: ix = 0.
            z = min(1., cs / (needc + nb)) if needc + nb > 0 else 0.
            if needc > 0 and needc * z > mv * eq: a = needc * z; cs -= a; tr.append((t + p.lag + 1, "c", a)); ntr += 1; log.append((t, 's', '->c', a, 1.))
            for j in list(ws) if nb * z > DUST * eq else []:
                o = S.O[s, j]
                if not o > 0: ws.pop(j); continue
                a = ws[j] * z; cs -= a * (1 + p.fee_s); costs += a * p.fee_s; turn += a / eq; ws[j] -= a
                log.append((t, 's', S.names[j], a / o, o))
                if j in ps: x = ps[j]; x["e"] = (x["e"] * x["n"] + a) / (x["n"] + a / o); x["n"] += a / o
                else: ps[j] = dict(n=a / o, e=o, pk=o, last=o, prot=False, tr=False)
                if ws[j] < DUST * eq: ws.pop(j)
            if p.index and idx_on and not ws and cs > p.min_move * eq: a = cs / (1 + p.fee_s); ix += a / px; log.append((t, 's', 'INDEX', a / px, px)); cs -= a * (1 + p.fee_s); costs += a * p.fee_s; turn += a / eq
        # ---- close t: mark, check the ledger
        for j, x in pc.items():
            if c.C[t, j] > 0: x["last"] = c.C[t, j]
            x["pk"] = max(x["pk"], x["last"]); g = x["pk"] / x["e"] - 1; x["prot"] |= g >= p.c_widen; x["tr"] |= g >= p.c_trail_at or (f[t, j] > 0 and x["last"] / f[t, j] >= p.arm_ext)
        for j, x in ps.items():
            if D.sess[t] and S.C[s, j] > 0: x["last"] = S.C[s, j]
            x["pk"] = max(x["pk"], x["last"]); g = x["pk"] / x["e"] - 1; x["prot"] |= g >= p.s_widen; x["tr"] |= g >= p.s_trail_at
        vc, vs, vi, vt = sum(x["n"] * x["last"] for x in pc.values()), sum(x["n"] * x["last"] for x in ps.values()), ix * D.ic[s] if ix else 0., sum(a for *_, a in tr); eq = cc + cs + vt + vc + vs + vi
        assert cc > -1e-9 * eq and cs > -1e-9 * eq and ix >= 0 and vt >= 0 and (vc + vs + vi) <= eq * (1 + 1e-9), (idx[t], cc, cs, vt, vc, vs, vi); nav[t] = eq; W[t] = np.array([vc, vs, vi, vt, cc + cs]) / eq
        if t == i1: break
        # ================= decision on the close of t =================
        reg = R[t] if p.coins else 0; on = bool(s >= 0 and gate[s]); act = idx.dayofweek[t] == p.weekday or t == i0 - 1 or (p.coins and R[t] != R[t - 1]); xc, xs = set(), set()
        for j, x in pc.items():
            if not np.isfinite(c.C[t, j]) or reg == 0: xc.add(j)
            elif x["tr"] and x["last"] <= x["pk"] * (1 - p.c_trail): xc.add(j); coolT[j] = t + p.cool
            elif j != B and x["last"] < (wd if x["prot"] else f)[t, j]: xc.add(j)
        for j, x in ps.items():
            l = x["last"]
            if not np.isfinite(S.C[s, j]) or not on: xs.add(j)
            elif x["tr"] and l <= x["pk"] * (1 - p.s_trail): xs.add(j)
            elif l < (swd if x["prot"] else sf)[s, j]: xs.add(j)
            elif not (S.halal[s, j] and S.member[s, j]): xs.add(j)       # audit fix: hard rule, checked daily (was: halal only, weekly)
        for j in wc:
            if reg == 0 or not np.isfinite(c.C[t, j]) or (j != B and c.C[t, j] < f[t, j]): xc.add(j)      # an unfunded buy lapses when its trend breaks
        for j in ws:
            if not on or not np.isfinite(S.C[s, j]) or S.C[s, j] < sf[s, j] or not (S.halal[s, j] and S.member[s, j]): xs.add(j)      # audit fix: a waiting buy lapses when the name stops being halal or a member
        nc, ns = {}, {}; rs = 0.
        if reg == 0: mode = None
        new = None if reg == 0 else "BTC" if reg == 1 or not ALT[t] else "ALT"
        if reg and mode is None: act = True
        if act:
            mode = new; E = 0. if reg == 0 else p.bear_cap if reg == 1 else capx[t]
            # one ranking. In BTC mode BTC stands for the whole coin market and is not limited to one slot.
            cl = [] if reg == 0 else [B] if mode == "BTC" else list(np.flatnonzero(ctr[t]))
            sl = list(np.flatnonzero(sel[s])) if (on and p.stocks) else []; sl.sort(key=lambda j: -ss[s, j]); seen, u = set(), []
            for j in sl:
                if S.cik[j] not in seen: seen.add(S.cik[j]); u.append(j)
            sl = u; cl.sort(key=lambda j: -sc[t, j])
            if p.s < 1: sl = [j for j in sl if ss[s, j] > si[s]]              # a stock must beat the index it is taken from
            elif p.score != "raw" and p.compete: sl = [j for j in sl if ss[s, j] > 0]
            nC = 0
            if not p.compete: nC = p.K if reg else 0
            elif p.compete == 'class': nC = p.K if reg and (not on or sc[t, B] > si[s]) else 0
            elif p.s == 1 and mode == "BTC": nC = p.K - min(p.K, sum(ss[s, j] > sc[t, B] for j in sl)) if sc[t, B] > 0 or p.score == "raw" else 0
            if p.compete is True and p.s < 1 and reg:                                # contest with class-shrunk scores: the index, like BTC, is a whole market and may take every slot
                fl = si[s] if on else -np.inf; cw = [sc[t, B]] * p.K if mode == "BTC" else [sc[t, j] for j in cl]
                r = sorted([(-x, 0) for x in cw if x > fl] + [(-ss[s, j], 1) for j in sl])[:p.K]; nC = sum(1 for _, k in r if k == 0)
            elif p.compete is True and p.s == 1 and mode != "BTC": r = sorted([(-sc[t, j], 0) for j in cl if sc[t, j] > 0 or p.score == "raw"] + [(-ss[s, j], 1) for j in sl])[:p.K]; nC = sum(1 for _, k in r if k == 0)
            nS = p.K - nC; rs = 0. if not p.coins else (E * (nC / p.K if mode == "BTC" else 1. if nC == p.K else nC / p.K) if reg else p.bear_cap if c.C[t, B] < slow[t] else capx[t])
            if reg and mode == "BTC":
                xc |= {j for j in pc if j != B}
                if nC == 0: xc |= {B} & set(pc)
                elif B not in xc and t >= coolT.get(B, -1): nc[B] = E * nC / p.K
            elif reg:
                r = {j: k + 1 for k, j in enumerate(cl)}; slot = lambda j: min(E / p.K * np.clip(p.slot_vol / v20[t, j], .4, 1.3), .4 * E)
                xc |= {j for j, x in pc.items() if not x["prot"] and r.get(j, 999) > p.hold}
                if B in pc and B not in xc and pc[B]["n"] * pc[B]["last"] / eq > 1.25 * slot(B):
                    if r.get(B, 999) <= p.K: nc[B] = slot(B)
                    else: xc.add(B)
                keep = sorted([j for j in pc if j not in xc], key=lambda j: r.get(j, 999)); xc |= set(keep[nC:]); keep = keep[:nC]; free = nC - len(keep); used = sum(nc.get(j, pc[j]["n"] * pc[j]["last"] / eq) for j in keep)
                for j in keep:
                    if j in wc and j not in nc: nc[j] = pc[j]["n"] * pc[j]["last"] / eq + wc[j] / eq; used += wc[j] / eq            # still waiting for money
                for j in cl:
                    if free <= 0: break
                    if j in pc or t < coolT.get(j, -1): continue
                    a = min(slot(j), max(E - used, 0)); free -= 1
                    if a > .01: nc[j] = a; used += a
            r = {S.cik[j]: k + 1 for k, j in enumerate(sl)}; xs |= {j for j, x in ps.items() if not x["prot"] and r.get(S.cik[j], 999) > p.hold}
            keep = sorted([j for j in ps if j not in xs], key=lambda j: r.get(S.cik[j], 999)); xs |= set(keep[nS:]); keep = keep[:nS]; free = nS - len(keep); ck = {S.cik[j] for j in keep}
            for j in keep:
                if j in ws: ns[j] = ps[j]["n"] * ps[j]["last"] / eq + ws[j] / eq
            for j in sl:
                if free <= 0: break
                if S.cik[j] in ck: continue
                ns[j] = 1 / p.K; free -= 1
            led.append((idx[t], reg, mode, nC, nS, len(sl)))
        q.append((t + 1 + p.delay, xc, xs, nc, ns, on, act, rs))
    n = pd.Series(nav[i0 - 1:i1 + 1], index=idx[i0 - 1:i1 + 1])
    return n if not detail else dict(nav=n, w=pd.DataFrame(W[i0 - 1:i1 + 1], n.index, ["coins", "stocks", "index", "transit", "cash"]), led=pd.DataFrame(led, columns="t reg mode nC nS cand".split()).set_index("t"), ntr=ntr, turn=turn, costs=costs, log=pd.DataFrame(log, columns='t venue name units px'.split()))
