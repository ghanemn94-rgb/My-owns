"""ONE account-level engine: a crypto account (coins + cash), a stock account (fund-like stock sleeve + cash) and money in transit between them.
Calendar = every UTC day. Crypto decides on the UTC close of t and trades at the open of t+1 (00:00 UTC). Stock orders decided on day t fill at the first stock-session open AFTER t.
Money leaving either side at an open on day x is spendable on the other side at the first open on or after day x + xfer. No dollar is ever in two places."""
import functools, numpy as np, pandas as pd
from dataclasses import dataclass
import engine_crypto as EC, engine_stocks as ES, universe as U

@dataclass(frozen=True)
class AP:
    phi: float = 1.0          # share of total equity V1 is allowed to size on
    rho: float = 1.0          # crypto-side reserve while BTC < SMA50, as a share of the V1 ceiling (1 = keep all, 0 = send all away)
    deep: float = 0.0         # rho applies only when BTC is more than this below its SMA50 (hysteresis / early call-back)
    near: float = 0.0         # for the RESERVE only, BTC counts as above its SMA200 already when within this distance below it (early call-back)
    buf: float = 9.0          # reserve above the current V1 exposure while V1 is invested (9 = keep the whole ceiling)
    band: float = .10         # do not move money for less than this share of equity
    xfer: int = 3             # calendar days from sale to spendable on the other side
    out_wk: bool = True       # money leaves crypto only on the weekly decision day (it may be called back on any day)
    weekday: int = 6
    volcap: bool = True       # ceiling uses V1's volatility cap (else 1 / bear_cap)
    fee_s: float = .0003; fee_c: float = .0015; fee_x: float = 0.; delay: int = 0; stock: str = "idx"

class Stock:
    """stock sleeve as a fund: nav at the open (after that open's own trades), nav at the close, invested share; own costs already inside"""
    def __init__(s, idx, o, c, x): s.idx, s.o, s.c, s.x = idx, np.asarray(o, float), np.asarray(c, float), np.asarray(x, float)

@functools.lru_cache(maxsize=2)
def sdata(last=None): return ES.StockData(last=last)

@functools.lru_cache(maxsize=64)
def index_fund(last=None, er=.005, gate=0):
    D = sdata(last); m = pd.DataFrame(D.member & D.halal, D.idx, D.names).shift(1).fillna(False).astype(bool).values; pc = np.vstack([np.full(D.C.shape[1], np.nan), D.C[:-1]])
    with np.errstate(all="ignore"):
        rc = np.nanmean(np.where(m, D.C / pc - 1, np.nan), 1); ro = np.nanmean(np.where(m & (D.O > 0), D.O / pc - 1, np.nan), 1)
    rc, ro = np.nan_to_num(rc), np.nan_to_num(ro); c = np.cumprod(1 + rc - er / 252); p = np.r_[1., c[:-1]]
    if not gate: return Stock(D.idx, p * (1 + ro), c, np.ones(len(c)))
    g = np.r_[False, D.gate(gate, 0.)[:-1]]; n = np.ones(len(c)); o = np.ones(len(c)); v = 1.; h = False        # in the index only while SPY closed above its SMA the day before
    for t in range(len(c)):
        a = v * (1 + ro[t]) if h else v
        if g[t] != h: a *= 1 - .0003; h = g[t]
        o[t] = a; v = a * ((1 + rc[t] - er / 252) / (1 + ro[t]) if h else 1.); n[t] = v
    return Stock(D.idx, o, n, g.astype(float))

@functools.lru_cache(maxsize=64)
def mom_fund(last, start, end, p):
    """momentum sleeve (engine_stocks) run as a model portfolio; open nav rebuilt from its fills"""
    D = sdata(last); r = ES.run(D, start, end, p, detail=True); nav = r["nav"]; i0 = D.idx.get_loc(nav.index[0]); T = len(nav); F = {k: g for k, g in r["fills"].groupby("date")}; col = {n: j for j, n in enumerate(D.names)}
    o, x = np.ones(T), np.zeros(T); units = {}; lastp = {}; cash = nav.iloc[0]; sk = 0.; ob = nav.values.copy()
    for k in range(1, T):
        t = i0 + k; d = D.idx[t]
        if d in F:
            for s, side, u in F[d][["sym", "side", "usd"]].itertuples(index=False):
                px = D.skO[t] if s == "SPSK" else D.O[t, col[s]]; px = px if px > 0 else lastp.get(s, np.nan); c = u * p.fee
                if side == "buy": units[s] = units.get(s, 0) + u / px; cash -= u + c
                else: cash += u - c; units[s] = units.get(s, 0) - u / px
                if units[s] * px < 1e-6 * nav.iloc[k - 1]: units.pop(s)
        v = 0.; vc = 0.
        for s, n in units.items():
            po, pc = (D.skO[t], D.sk[t]) if s == "SPSK" else (D.O[t, col[s]], D.C[t, col[s]]); po = po if po > 0 else lastp.get(s, pc); pc = pc if pc > 0 else lastp.get(s, po); lastp[s] = pc; v += n * po; vc += n * pc
        o[k] = cash + v; x[k] = v / (cash + v); assert abs((cash + vc) / nav.iloc[k] - 1) < 1e-6, (d, cash + vc, nav.iloc[k])
    return Stock(nav.index, o / nav.iloc[0], nav.values / nav.iloc[0], x)

def model(D, start, end, cp):
    """V1 as a model portfolio -> per-day order list (sell all / trim fraction / buy share of equity) and its state"""
    r = EC.run(D, start, end, cp, detail=True); nav = r["nav"]; col = {n: j for j, n in enumerate(D.names)}; units = {}; Q = {}
    for d, s, side, u in r["fills"].itertuples(index=False):
        t = D.idx.get_loc(d); j = col[s]; px = D.O[t, j]; base = nav.loc[D.idx[t - 1 - cp.delay]] if D.idx[t - 1 - cp.delay] >= nav.index[0] else nav.iloc[0]
        if side == "buy": units[j] = units.get(j, 0) + u / px; Q.setdefault(t, []).append((j, "buy", u / base))
        elif side == "trim": f = u / (units[j] * px) if units[j] > 0 else 0.; units[j] -= u / px; Q.setdefault(t, []).append((j, "trim", f))
        else: units.pop(j, None); Q.setdefault(t, []).append((j, "sell", 1.))
    return nav, Q, r["expo"]

def run(D, start, end, cp, p, fund, extra=None, detail=False, M=None):
    """extra(t) -> optional multiplier on phi known at close t"""
    idx = D.idx; i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; C, O, B = D.C, D.O, D.btc; nav_m, Q, expo = M or model(D, start, end, cp); em = expo.values
    R = EC.regimes(D, cp); c, f50, s200 = C[:, B], D.sma(cp.fast)[:, B], D.sma(cp.slow)[:, B]; vc = np.clip(cp.vol_target / D.vol()[:, B], cp.cap_lo, 1.) if (cp.use_volcap and p.volcap) else np.ones(len(idx)); vc = np.where(np.isfinite(vc), vc, cp.cap_lo)
    far = c < f50 * (1 - p.deep); topR = np.where((c > s200 * (1 - p.near)) | (not cp.use_bear), vc, cp.bear_cap)
    pos = fund.idx.get_indexer(idx) if fund is not None else np.full(len(idx), -1); sprev = (fund.idx.searchsorted(idx, "right") - 1) if fund is not None else None
    h = np.zeros(C.shape[1]); lp = np.zeros(C.shape[1]); want = {}; cc, fs, S = 1., 0., 0.; T = []; so = []; co = []; n = len(idx); nav = np.full(n, np.nan); log = np.zeros((n, 5)); moved = 0.; dec = []; E = 1.; costs = 0.
    for t in range(i0 - 1, i1 + 1):
        # arrivals
        for a in [a for a in T if a[0] <= t]:
            T.remove(a)
            if a[2] == "c": cc += a[1]
            else: fs += a[1]
        # ---- crypto open: V1's orders, then pending demand limited by the cash that is really here
        for j, side, v in Q.get(t, ()):
            px = O[t, j] if O[t, j] > 0 else lp[j]
            if side == "sell": u = h[j]; want.pop(j, None)
            elif side == "trim": u = h[j] * v
            else: want[j] = want.get(j, 0) + v * (p.phi if extra is None else p.phi * extra[t - 1 - cp.delay]) * E1[cp.delay]; continue
            h[j] -= u; cc += u * px * (1 - p.fee_c); costs += u * px * p.fee_c
            if side == "sell": h[j] = 0.
        need = sum(want.values()) * (1 + p.fee_c)
        if need > 0 and cc > 1e-9:
            sc = min(1., cc / need)
            for j in list(want):
                px = O[t, j]
                if not px > 0: continue
                a = want[j] * sc; h[j] += a / px; cc -= a * (1 + p.fee_c); costs += a * p.fee_c; want[j] -= a
                if want[j] < 1e-4 * E: del want[j]
            cc = max(cc, 0.)
        # ---- money orders decided at an earlier close
        if co and co[0][0] <= t:
            a = min(co.pop(0)[1], max(cc - sum(want.values()) * (1 + p.fee_c), 0))
            if a > 0: cc -= a; T.append((t + p.xfer, a * (1 - p.fee_x), "s")); moved += a
        k = pos[t]
        if k >= 0:                                              # a stock session opens today
            while so and so[0][0] <= t:
                a = min(so.pop(0)[1], S * fund.o[k] + fs); u = min(a, fs); fs -= u; v = a - u; cst = v * fund.x[k] * p.fee_s; S -= v / fund.o[k]; costs += cst; T.append((t + p.xfer, (a - cst) * (1 - p.fee_x), "c")); moved += a
            if fs > 1e-9: cst = fs * fund.x[k] * p.fee_s / (1 + fund.x[k] * p.fee_s); S += (fs - cst) / fund.o[k]; costs += cst; fs = 0.
        # ---- mark at the close
        g = C[t] > 0; lp[g] = C[t][g]; hv = float(h @ lp); ks = sprev[t] if fund is not None else -1; sv = S * fund.c[ks] if S > 1e-12 else 0.; tr = sum(a[1] for a in T); trc = sum(a[1] for a in T if a[2] == "c"); E = cc + fs + hv + sv + tr; nav[t] = E
        sx = sv * fund.x[ks] if S > 1e-12 else 0.; log[t] = hv / E, sx / E, tr / E, cc / E, (hv + sx) / E; E1 = [E, E1[0]] if t > i0 - 1 else [E, E]
        assert cc > -1e-9 and fs > -1e-9 and S > -1e-9 and (h >= -1e-12).all() and (hv + sx) / E <= 1 + 1e-9
        if t == i1: break
        if fund is None: continue
        # ---- money decision on the close of t
        q = p.phi * (extra[t] if extra is not None else 1.); w = sum(want.values()); e_next = (hv + w) / E
        for j, side, v in Q.get(t + 1, ()):                      # V1's orders for tomorrow are already known at this close
            if cp.delay == 0: e_next += {"buy": v * q, "sell": -h[j] * lp[j] / E, "trim": -v * h[j] * lp[j] / E}[side]
        cap = min(1., q * topR[t])
        if R[t] == 0: K = cap * p.rho if far[t] else cap
        else: K = max(min(cap, e_next + p.buf), e_next)
        side_c = (cc + hv + trc + sum(a for _, a in so)) / E; gap = side_c - K
        if gap > p.band and (not p.out_wk or idx[t].dayofweek == p.weekday) and not co:
            co.append((t + 1 + p.delay, min(gap * E, cc))); dec.append((idx[t], 'crypto->stock', min(gap * E, cc) / E))
        elif gap < -p.band: so.append((t + 1 + p.delay, -gap * E)); dec.append((idx[t], 'stock->crypto', -gap))
    ix = idx[i0 - 1:i1 + 1]; out = pd.Series(nav[i0 - 1:i1 + 1], ix)
    if not detail: return out
    return dict(nav=out, log=pd.DataFrame(log[i0 - 1:i1 + 1], ix, ["crypto", "stock", "transit", "cash_c", "gross"]), moved=moved, costs=costs, dec=pd.DataFrame(dec, columns=['date', 'way', 'share']))
