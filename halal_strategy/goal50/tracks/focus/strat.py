"""Concentrated halal S&P 500 leaders: 3 names, equal blocks of (a) 3-6 month risk-adjusted momentum, (b) market beta, (c) revenue acceleration; weekly entries, winners never trimmed,
exit = 25% below the highest close since entry, or no longer among the 20 best scores, or no longer halal / index member. No market gate, no leverage, cash only between an exit and the next weekly entry.
build(start, end, coins=ignored, fee_mult, delay, draw) -> NAV (1.0 on the session before `start`). draw=0 frozen rule, draw>=1 jittered neighbour. Optional: K, rnd (random picks under the same exits), drop (names), min_fee (share of the starting account per order)."""
import os, functools, pathlib, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
DATA = pathlib.Path(os.environ["HALAL_DATA"])
P0 = dict(K=3, out=20, trail=.25, mom_a=63, mom_b=126, beta_n=252, w_mom=1., w_beta=1., w_acc=1., weekday=4, fee=.0003)
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]

def repair(C, O, X):
    """vendor spin-off double adjustment: the total-return close jumps >25% away from the price while the price itself moved <15% -> use the price return of that day. Only rescales earlier history, ratios before the event are untouched."""
    c, x = np.log(C / C.shift()), np.log(X / X.shift()); bad = ((c - x).abs() > .25) & (x.abs() < .15)
    if not bad.values.any(): return C, O
    k = np.exp((c - x).where(bad, 0.).fillna(0.)[::-1].cumsum()[::-1].shift(-1).fillna(0.)); return C * k, O * k

def revenue_growth(ciks, last=None):
    """-> frame (cik, fd = filing date, g): yoy growth of the newest quarter, both years from the SAME filing. Fiscal Q4 = 10-K year minus nine months of the preceding 10-Q; else the full-year growth."""
    L = []
    for k in ciks:
        f = DATA / f"sec/{k}.parquet"
        if not f.exists(): continue
        d = pd.read_parquet(f); d = d[d.tag.isin(REV) & d.form.isin(["10-Q", "10-K", "10-QT", "10-KT"]) & (d.val > 0)]
        if len(d): L.append(d.assign(cik=k))
    d = pd.concat(L, ignore_index=True); d["fd"] = pd.to_datetime(d.filed); d["e"] = pd.to_datetime(d.end); d["n"] = (d.e - pd.to_datetime(d.start)).dt.days
    if last is not None: d = d[d.fd <= pd.Timestamp(last)]
    d["cls"] = np.select([d.n.between(80, 100), d.n.between(255, 290), d.n.between(350, 380)], [1, 3, 4], 0); d = d[d.cls > 0]
    d = d.drop_duplicates(["cik", "fd", "tag", "cls", "e"], keep="last"); d["em"] = d.groupby(["cik", "fd"]).e.transform("max")
    a = d[(d.e == d.em) & ((d.fd - d.e).dt.days <= 200)]; m = a.merge(d[["cik", "fd", "tag", "cls", "e", "val"]], on=["cik", "fd", "tag", "cls"], suffixes=("", "1")); m = m[(m.e - m.e1).dt.days.between(350, 380)]
    m = m.sort_values("val", ascending=False).drop_duplicates(["cik", "fd", "cls"])[["cik", "fd", "cls", "e", "val", "val1"]]
    q, n9, fy = (m[m.cls == c].copy() for c in (1, 3, 4)); q["g"] = q.val / q.val1 - 1
    z = fy.merge(n9, on="cik", suffixes=("", "9")); z = z[(z.fd9 < z.fd) & (z.e - z.e9).dt.days.between(80, 100)].sort_values("fd9").drop_duplicates(["cik", "fd"], keep="last")
    z["g"] = (z.val - z.val9) / (z.val1 - z.val19) - 1; z = z[(z.val > z.val9) & (z.val1 > z.val19)]; fy["g"] = fy.val / fy.val1 - 1
    r = pd.concat([x[["cik", "fd", "g"]].assign(p=i) for i, x in enumerate((q, z, fy))]).sort_values(["cik", "fd", "p"]).drop_duplicates(["cik", "fd"]); return r[["cik", "fd", "g"]]

class Data:
    def __init__(s, last=None):
        P = pd.read_pickle(DATA / "panel.pkl"); H = pd.read_pickle(DATA / "sharia.pkl"); spy = pd.read_pickle(DATA / "bench_close.pkl")["SPY"]
        cut = lambda v: v if last is None else v.loc[:last]
        C, O, X = (cut(P[k]) for k in ("close", "open", "px")); M = cut(P["member"]).fillna(False).astype(bool); ok = cut(H["ok"]).reindex(C.index).fillna(False).astype(bool)
        cols = [c for c in C if M[c].any() and C[c].notna().any()]; C, O = repair(C[cols], O[cols], X[cols])
        s.idx, s.cols, s.O, s.M = C.index, cols, O.values, M[cols]; s.H = (M[cols] & ok[cols]).values; s.F = C.ffill(limit=5); s.R = s.F.pct_change(fill_method=None); s.spy = cut(spy).reindex(C.index)
        ck = H["cik"]; s.cik = np.array([int(ck[c]) if c in ck.index and pd.notna(ck[c]) else -1 - i for i, c in enumerate(cols)])
        g = revenue_growth(sorted(set(s.cik[s.cik > 0])), last); g["acc"] = g.g - g.groupby("cik").g.shift(); g = g.dropna(subset=["acc"]); A = np.full(C.shape, np.nan); by = dict(tuple(g.groupby("cik")))
        for j, k in enumerate(s.cik):
            if k not in by: continue
            p = s.idx.searchsorted(by[k].fd.values, "right"); v = by[k].acc.values                          # usable the session after `filed`, stale after 150 sessions
            for i in range(len(p)): A[p[i]:min(p[i + 1] if i + 1 < len(p) else 10 ** 9, p[i] + 150), j] = v[i]
        s.acc = pd.DataFrame(A, s.idx, cols); s._c = {}
    def rk(s, key, f):
        if key not in s._c: s._c[key] = f().where(s.M).rank(axis=1, pct=True).values                         # percentile among that day's index members
        return s._c[key]
    def radj(s, n): return (s.F / s.F.shift(n) - 1) / s.R.rolling(n, min_periods=int(n * .95)).std()
    def beta(s, n): m = s.spy.pct_change(); return s.R.rolling(n, min_periods=int(n * .96)).cov(m).div(m.rolling(n, min_periods=int(n * .96)).var(), axis=0)
    def score(s, p):
        a = s.rk("acc", lambda: s.acc); m = lambda n: s.rk(("m", n), lambda: s.radj(n))
        return p["w_mom"] * (m(p["mom_a"]) + m(p["mom_b"])) / 2 + p["w_beta"] * s.rk(("b", p["beta_n"]), lambda: s.beta(p["beta_n"])) + p["w_acc"] * np.where(np.isfinite(a), a, .5)
    def decision_days(s, weekday):
        """last session of each ISO week on or before `weekday` (first session of the week if there is none)"""
        iso = s.idx.isocalendar(); g = pd.DataFrame({"yw": (iso.year * 100 + iso.week).values, "ok": s.idx.dayofweek.values <= weekday, "i": np.arange(len(s.idx))}); a = g.groupby("yw").i.min(); k = g[g.ok].groupby("yw").i.max()
        z = np.zeros(len(s.idx), bool); z[k.reindex(a.index).fillna(a).astype(int).values] = True; return z

@functools.lru_cache(maxsize=3)
def data(last=None): return Data(last)

def simulate(D, p, start, end, delay=0, rnd=0, drop=(), min_fee=0., log=None):
    """decide on close t, fill at open t+1+delay. A new name gets an equal share of the free cash; holdings are never resized."""
    idx, F, O, cik = D.idx, D.F.values, D.O, D.cik; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; S = D.score(p); dec = D.decision_days(p["weekday"]); K, fee = p["K"], p["fee"]
    H = D.H & ~np.isin(D.cols, list(drop)); rng = np.random.default_rng(rnd); cash = 1.; pos = {}; buys = {}; nav = np.full(len(idx), np.nan)      # pos: j -> [shares, peak close, last price, session of the pending sale or -1]; buys: j -> fill session
    cost = lambda v: max(v * fee, min_fee)
    for t in range(i0 - 1, i1 + 1):
        for j in [j for j, x in pos.items() if 0 <= x[3] <= t]:                                              # sales at the open
            px = O[t, j]
            if not px > 0:
                if np.isfinite(F[t, j]): continue                                                            # no trade today, try tomorrow
                px = pos[j][2]                                                                               # delisted: paid out at the last price
            v = pos.pop(j)[0] * px; cash += v - cost(v)
            if log is not None: log.append((idx[t], D.cols[j], "sell", v))
        now = [j for j, d in buys.items() if d <= t]
        if now:
            per = cash / max(K - len(pos) - (len(buys) - len(now)), len(now))
            for j in now:
                del buys[j]; px = O[t, j]
                if not px > 0 or per < .25 * nav[t - 1] / K: continue                                        # no price, or the cash is still locked in an unfilled sale: next weekly decision tries again
                a = min(per / (1 + fee), per - min_fee); cash -= a + cost(a); pos[j] = [a / px, px, px, -1]
                if log is not None: log.append((idx[t], D.cols[j], "buy", a))
        for j, x in pos.items():
            if np.isfinite(F[t, j]): x[2] = F[t, j]; x[1] = max(x[1], x[2])
        nav[t] = cash + sum(x[0] * x[2] for x in pos.values())
        if t == i1: break
        week = dec[t] or t == i0 - 1; e = np.flatnonzero(H[t] & np.isfinite(S[t]) & np.isfinite(F[t])) if week else None
        for j, x in pos.items():
            if x[3] >= 0: continue
            if not np.isfinite(F[t, j]) or x[2] <= x[1] * (1 - p["trail"]) or week and (not H[t, j] or not np.isfinite(S[t, j]) or not rnd and (S[t, e] > S[t, j]).sum() >= p["out"]): x[3] = t + 1 + delay
        if week:
            free = K - sum(x[3] < 0 for x in pos.values()) - len(buys); used = {cik[j] for j in pos} | {cik[j] for j in buys}   # one share class per company; a name sold today is not bought back today
            for j in (e[np.argsort(-S[t, e], kind="stable")] if not rnd else rng.permutation(e)):
                if free <= 0: break
                if cik[j] not in used: used.add(cik[j]); buys[j] = t + 1 + delay; free -= 1
    return pd.Series(nav[i0 - 1:i1 + 1], idx[i0 - 1:i1 + 1])

def params(draw=0):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k, v in P0.items():
            if k not in ("weekday", "fee"): x = v * r.uniform(.8, 1.2); p[k] = int(round(x)) if isinstance(v, int) else x
        p["weekday"] = int(r.integers(0, 5))
    return p

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, K=None, rnd=0, drop=(), min_fee=0., last=None, log=None, **over):
    p = params(draw); p.update(over); p["fee"] *= fee_mult
    if K: p["K"] = K
    return simulate(data(last), p, start, end, delay, rnd, drop, min_fee, log)
