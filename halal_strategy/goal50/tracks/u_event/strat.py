"""u_event: one event rule per market state, idle slots in the equal-weight halal book.
States (close t):  CRASH = SPY fell 10% below its 252-day high and has not been back within 5%; REBOUND = 63 sessions from the first strong close (85% of names up, SPY +1.5 sigma) after a crash low, cancelled by a new low;
 otherwise CALM (21-day SPY volatility < 15%) or NERVOUS.
N  CALM            buy companies with revenue growth > 25% on a 252-day high, at most one signal per name every 20 sessions (a name that keeps making highs signals again on the 21st); hold 40 sessions; out early on a bad-news gap (open and close 5% lower on 3x volume)
C  REBOUND start   buy the names with the highest rank(beta) + rank(5-day loss); hold 63 sessions; out on a new low
E  every idle slot, in every state = equal-weight book of all eligible halal names, reset every 21 sessions
10 slots of 10% of equity, never above 100%, decided at close t, filled at open t+1."""
import sys, os, functools; sys.path.insert(0, "/tmp/claude-0/s/003151423616/scratchpad/goal/lib")
import numpy as np, pandas as pd, broad, warnings; warnings.filterwarnings("ignore")
# not companies, or clearly not permitted: fund tickers that slipped through the screen, gambling, cannabis
BAN = set("EDC EEM CWI SGMS CHDN CRON CGC TLRY ACB LNW PENN CZR WYNN LVS MGM DKNG BYD RRR IGT BALY MCRI GDEN".split()) | set("SPY QQQ DIA IWM IWB IWR IVV VOO VTI EFA VEA VWO IEMG ITOT TNA TZA TQQQ SQQQ SPXL SPXS UPRO SPXU SSO SDS QLD QID UDOW SDOW DDM DXD FAS FAZ SOXL SOXS LABU LABD ERX ERY NUGT DUST JNUG JDST GUSH DRIP YINN YANG EDZ BRZU RUSL UVXY TVIX VXX SVXY UNG USO UCO SCO BOIL KOLD GLD IAU SLV AGQ ZSL GDX GDXJ XLE XLF XLK XLV XLI XLY XLP XLU XLB XLC XLRE SMH SOXX IBB XBI ARKK ARKG ARKW ARKF ARKQ KWEB FXI MCHI ASHR INDA EWZ EWJ EWT EWY EWG ACWI AAXJ".split())
# audit: the panel gives these tickers the accounts of ANOTHER company (C = Citigroup with REX American's, A with Century Aluminum's, T with RPC's, I with Rollins', ET, E, TV, GOLD, AG, SSL, BHP by industry code), so neither the halal screen nor GROW means anything for them; plus gold miners/royalties under other industry codes and a cannabis landlord
BAN |= set("C A T I ET E TV GOLD AG SSL BHP HL SSRM RGLD IIPR".split())
P0 = dict(volcalm=.15, crash=.10, heal=.05, breadth=.85, sig=1.5, reb=63, grow=.25, hiwin=252, fresh=20, holdN=40, badgap=.05, badvol=3., look=5, holdC=63, betawin=120, K=10, step=21)
INT = {"reb", "hiwin", "fresh", "holdN", "look", "holdC", "betawin", "K"}
F = pd.DataFrame
def params(draw):
    p = dict(P0)
    if draw:
        g = np.random.default_rng(draw)
        for k in p:
            if k == "step": continue          # the 21-session reset is the sharia exit rule, not a parameter
            u = g.uniform(.8, 1.2); p[k] = int(round(p[k] * u)) if k in INT else (1 - (1 - p[k]) * u if k == "breadth" else p[k] * u)
    return p
class _X: pass
@functools.lru_cache(maxsize=1)
def data():
    D = broad.load(); X = _X(); sym = np.array([e.split("#")[0] for e in D.ent]); j = np.flatnonzero(D.EL.any(0) & ~np.isin(sym, list(BAN))); b = list(D.ent).index("SPY#1")
    day = np.ones(len(D.idx), bool); day[1:] = ~((D.C[1:, b] == D.C[:-1, b]) & (D.DV[1:, b] == D.DV[:-1, b])); ix = np.ix_(day, j)              # audit: rows on which SPY repeats the bar of the day before are holidays or copies, not sessions
    C, O, P, DV = (a[ix].copy() for a in (D.C, D.O, D.P, D.DV)); T, N = C.shape; b = np.zeros((T, N), bool); b[1:] = (C[1:] == C[:-1]) & (O[1:] == O[:-1]) & (DV[1:] == DV[:-1]); O[b] = np.nan      # audit: a single name's copied bar cannot be traded
    z = np.full((1, N), np.nan); prev = lambda a: np.vstack([z, F(a).ffill(limit=5).values[:-1]])
    X.vx = DV / F(DV).rolling(60, min_periods=30).median().shift(1).values; f = C / P; g = np.vstack([z, f[1:] / f[:-1]]); rp = np.vstack([z, P[1:] / P[:-1] - 1]); vx = X.vx
    for t, k in np.argwhere((g > 1.4) & (g < 2.1) & (vx >= 4) & (rp < -.2)): C[:t, k] *= g[t, k]; O[:t, k] *= g[t, k]                                   # a crash on huge volume booked as a split
    gp, idr = O / prev(C) - 1, C / O - 1
    for q in (1.5, 2., 3., 4.):
        for t, k in np.argwhere((np.abs(gp - (1 / q - 1)) <= .025) & (vx < 1.4) & (np.abs(idr) < .05) & (np.abs(g - 1) < .02)): C[:t, k] /= q; O[:t, k] /= q      # a split that was missed
    b = (vx < .03) & (np.abs(C / prev(C) - 1) > .15); C[b] = np.nan; O[b] = np.nan                                                                          # a print of another security
    pc = prev(C); b = (np.abs(O / pc - 1) > .08) & (np.abs(C / pc - 1) < .02) & (vx < 1.5); O[b] = C[b]                                                       # a bad opening print
    h = np.isfinite(C); X.last = np.where(h.any(0), T - 1 - h[::-1].argmax(0), -1); X.last[X.last >= T - 6] = T + 9
    X.C, X.O, X.P, X.j, X.idx, X.ent = C, O, P, j, D.idx[day], D.ent[j]; X.CF = F(C).ffill(limit=5).values; X.EL = D.EL[ix] & np.isfinite(C); X.GROW = D.GROW[ix]; pc = prev(C); X.R = C / pc - 1; X.GAP = O / pc - 1
    X.LR = np.where(np.isfinite(X.R), np.log1p(np.where(X.R > -1, X.R, np.nan)), np.nan); X.spy = pd.Series(D.spy[day]).ffill().values; X.sr = pd.Series(X.spy).pct_change().values; ok = D.OK[ix]; X.notok = np.zeros((T, N), int)
    for t in range(1, T): X.notok[t] = np.where(ok[t], 0, X.notok[t - 1] + 1)
    X.adv = np.array([np.mean(X.R[t][X.EL[t - 1]] > 0) if t and X.EL[t - 1].any() else np.nan for t in range(T)]); return X
def states(X, p):
    s = pd.Series(X.spy); dd = (s / s.rolling(252, min_periods=60).max() - 1).values; sd = pd.Series(X.sr).rolling(21).std(); vol = sd.values * 252 ** .5; sg = sd.shift(1).values
    st = np.zeros(len(s), int); ep = False; reb = -9999; low = np.inf                # 0 calm 1 nervous 2 crash 3 rebound
    for t in range(len(s)):
        if not np.isfinite(dd[t]): continue
        if not ep and dd[t] <= -p["crash"]: ep = True; low = X.spy[t]; reb = -9999
        elif ep and dd[t] > -p["heal"] and t - reb >= p["reb"]: ep = False
        if ep:
            if X.spy[t] < low: low = X.spy[t]; reb = -9999
            if reb < 0 and X.adv[t] >= p["breadth"] and X.sr[t] >= p["sig"] * sg[t]: reb = t
        st[t] = (3 if reb >= 0 and t - reb < p["reb"] else 2) if ep else int(vol[t] >= p["volcalm"])
    return st
def rank(X, a): return F(np.where(X.EL, a, np.nan)).rank(axis=1, pct=True).values
def ret(X, k): x = np.full(X.C.shape, np.nan); x[k:] = X.CF[k:] / X.CF[:-k] - 1; return x
def fresh(ev, k):
    out = np.zeros_like(ev); l = np.full(ev.shape[1], -9999)
    for t in range(len(ev)): w = ev[t] & (t - l > k); out[t] = w; l[w] = t
    return out
@functools.lru_cache(maxsize=4)
def beta(w):
    X = data(); m = F(np.where(np.isfinite(X.LR), np.log1p(np.nan_to_num(X.sr))[:, None], np.nan)); y = F(X.LR); r = lambda a: a.rolling(w, min_periods=w // 2).mean().values
    return (r(m * y) - r(m) * r(y)) / (r(m * m) - r(m) ** 2)
@functools.lru_cache(maxsize=4)
def newhigh(w, k): X = data(); return fresh(X.CF >= F(X.CF).rolling(w, min_periods=int(.8 * w)).max().values * .9999, k)
def modules(X, p, use="CN"):
    st = states(X, p); on = lambda *s: np.isin(st, s)[:, None]; crash = st == 2; loss = ret(X, p["look"]); m = {}
    if "N" in use: m["N"] = dict(ev=newhigh(p["hiwin"], p["fresh"]) & (X.GROW > p["grow"]) & on(0), sc=X.vx, H=p["holdN"], exit=(X.GAP <= -p["badgap"]) & (X.R <= -p["badgap"]) & (X.vx >= p["badvol"]))
    if "C" in use:
        first = np.zeros(len(st), bool); first[1:] = (st[1:] == 3) & (st[:-1] != 3); bt = beta(p["betawin"]); m["C"] = dict(ev=np.isfinite(bt) & first[:, None], sc=rank(X, bt) + rank(X, -loss), H=p["holdC"], flush=crash)
    return [dict(name=k, **m[k]) for k in use], st
def book(X, mods, K=10, start="2012-07-01", end="2020-12-31", fee=.001, delay=0, core=None, step=21, detail=False, names=None):
    """slots first come first served, in the order of mods; the idle share sits in the equal-weight halal book (core = T-array share of it, None = all)"""
    idx, n_ = X.idx, X.C.shape[1]; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1
    cash, nc, pos, nav, orders, log, ex, sl = 1., np.zeros(n_), [], [], None, [], [], []; lastp = F(X.C[:i0]).ffill().fillna(0).values[-1]; allow = np.ones(n_, bool) if names is None else names
    for t in range(i0 - 1, i1 + 1):
        o = X.O[t]; g = np.isfinite(o) & (o > 0); o1 = np.where(g, o, 1.)
        if orders is not None:
            may, buys, ct, cw = orders; keep = []
            for q in pos:
                if q["out"] and g[q["j"]]: cash += q["n"] * o[q["j"]] * (1 - fee); log.append((q["m"], q["j"], q["t"], t, q["p"], o[q["j"]]))
                else: keep.append(q)
            pos = keep; cv = (nc * lastp).sum(); want = np.where(g, cw * ct / o1 if cw is not None else nc * (ct / cv if cv > 0 else 0.), nc); want = np.where((want > nc) & ~may, nc, want); d = (want - nc) * o1          # only names still eligible are ever bought
            cash += -d[d < 0].sum() * (1 - fee); nc = np.where(d < 0, want, nc)
            for j, w, H, m in buys:
                v = min(w, cash / (1 + fee))
                if g[j] and v > 1e-6: cash -= v * (1 + fee); pos.append(dict(j=j, n=v / o[j], t=t, H=H, m=m, p=o[j], out=False))
            need = d[d > 0].sum() * (1 + fee)
            if need > 0: k = min(1., max(cash, 0.) / need); nc = np.where(d > 0, nc + k * (want - nc), nc); cash -= k * need
            nc = np.where(nc * lastp < 1e-9, 0., nc); orders = None
        lastp = np.where(np.isfinite(X.C[t]), X.C[t], lastp); dead = X.last <= t
        if (dead & (nc > 0)).any() or any(dead[q["j"]] for q in pos):
            p60 = X.CF[max(t - 60, 0)]; bad = (X.P[np.minimum(X.last, t), np.arange(n_)] < 3) | (np.isfinite(p60) & (lastp < .5 * p60)); val = lastp * np.where(bad, .7, 1.); cash += (nc * val * dead).sum() * (1 - fee); nc = np.where(dead, 0., nc)
            for q in pos:
                if dead[q["j"]]: cash += q["n"] * val[q["j"]] * (1 - fee); log.append((q["m"], q["j"], q["t"], t, q["p"], val[q["j"]]))
            pos = [q for q in pos if not dead[q["j"]]]
        sv = sum(q["n"] * lastp[q["j"]] for q in pos); cv = (nc * lastp).sum(); eq = cash + sv + cv; assert cash > -1e-9 * eq; nav.append(eq); ex.append((sv + cv) / eq); sl.append(sv / eq)
        if t == i1: break
        s = t - delay
        if s < 1: continue
        hv, held = 0., set()
        for q in pos:
            m = mods[q["m"]]; q["out"] = bool(q["out"] or t + 1 - q["t"] >= q["H"] or X.notok[t][q["j"]] >= 10 or ("flush" in m and m["flush"][s]) or ("exit" in m and s >= q["t"] and m["exit"][s][q["j"]]))
            if not q["out"]: hv += q["n"] * lastp[q["j"]]; held.add(q["j"])
        free = K - len(held); buys = []
        for mi, m in enumerate(mods):
            c = np.flatnonzero(m["ev"][s] & X.EL[s] & allow & np.isfinite(X.C[t]) & (X.last > t)) if free > 0 else []
            if len(c): c = c[np.argsort(-np.nan_to_num(m["sc"][s][c], nan=-1e9), kind="stable")]
            for j in c:
                w = min(eq / K, eq - hv)
                if free <= 0 or w < .25 * eq / K: break
                if j not in held: buys.append((j, w, m["H"], mi)); hv += w; held.add(j); free -= 1
        ct = max(eq - hv, 0.) * (1. if core is None else core[s]); e = X.EL[s] & allow & (X.last > t); cw = e / max(e.sum(), 1) if (t - i0 + 1) % step == 0 or ct > max(1.25 * cv, 1e-3 * eq) else None
        if buys or cw is not None or any(q["out"] for q in pos) or abs(ct - cv) > .01 * eq: orders = (e, buys, ct, cw)
    s = pd.Series(nav, idx[i0 - 1:i1 + 1])
    return dict(nav=s, trades=F(log, columns=["mod", "j", "tin", "tout", "pin", "pout"]), expo=pd.Series(ex, s.index), slot=pd.Series(sl, s.index)) if detail else s
USE = "CN"
def build(start, end, fee_mult=1.0, delay=0, draw=0):
    X = data(); p = params(draw); mods, st = modules(X, p, USE); return book(X, mods, K=p["K"], start=start, end=end, fee=.001 * fee_mult, delay=delay, step=p["step"])
