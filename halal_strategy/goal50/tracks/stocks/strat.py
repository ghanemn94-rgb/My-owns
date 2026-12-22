"""Halal S&P 500 stock engine: 15 names, four equally weighted rank blocks (momentum, pullback, revenue acceleration, market beta), weekly, always invested.
build(start, end, coins=ignored, fee_mult, delay, draw) -> NAV (1.0 on the session before `start`). draw=0 frozen rule, draw>=1 jittered neighbour."""
import os, json, functools, pathlib, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
DATA = pathlib.Path(os.environ["HALAL_DATA"])
P0 = dict(K=15, out=30, mom_a=126, mom_b=252, skip=21, dip_a=5, dip_b=21, beta_n=252, w_mom=1., w_dip=1., w_acc=1., w_beta=1., weekday=4, fee=.0003)
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]

def repair(C, O, X):
    """vendor spin-off double adjustment (e.g. DHR 2016-07-05): the total-return close jumps >25% away from the price while the price itself moved <15% -> use the price return of that day. Only rescales earlier history, so ratios before the event are untouched."""
    c, x = np.log(C / C.shift()), np.log(X / X.shift()); bad = ((c - x).abs() > .25) & (x.abs() < .15)
    if not bad.values.any(): return C, O
    k = np.exp((c - x).where(bad, 0.).fillna(0.)[::-1].cumsum()[::-1].shift(-1).fillna(0.)); return C * k, O * k

def revenue_growth(ciks, last=None):
    """-> frame (cik, filed, g): yoy growth of the newest quarter. Both years come from the same filing (immune to tag changes, restatements). Fiscal Q4 = full year (10-K) minus nine months (preceding 10-Q); if that is not available the full-year growth."""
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
        s.idx, s.cols, s.O, s.M = C.index, cols, O.values, M[cols]; s.H = (M[cols] & ok[cols]).values; s.F = C.ffill(limit=5); s.spy = cut(spy).reindex(C.index)
        ck = H["cik"]; s.cik = np.array([int(ck[c]) if c in ck.index and pd.notna(ck[c]) else -1 - i for i, c in enumerate(cols)])
        g = revenue_growth(sorted(set(s.cik[s.cik > 0])), last); g["acc"] = g.g - g.groupby("cik").g.shift(); g = g.dropna(subset=["acc"]); A = np.full(C.shape, np.nan); by = dict(tuple(g.groupby("cik")))
        for j, k in enumerate(s.cik):
            if k not in by: continue
            p = s.idx.searchsorted(by[k].fd.values, "right"); v = by[k].acc.values                          # usable the session after `filed`, stale after 150 sessions
            for i in range(len(p)): A[p[i]:min(p[i + 1] if i + 1 < len(p) else 10 ** 9, p[i] + 150), j] = v[i]
        s.acc = pd.DataFrame(A, s.idx, cols); s._c = {}
    def rk(s, key, f):
        if key not in s._c: s._c[key] = f().where(s.M).rank(axis=1, pct=True).values.astype(np.float32)         # percentile among that day's index members
        return s._c[key]
    def beta(s, n):
        R, m = s.F.pct_change(fill_method=None), s.spy.pct_change(); return R.rolling(n, min_periods=int(n * .96)).cov(m).div(m.rolling(n, min_periods=int(n * .96)).var(), axis=0)
    def score(s, p):
        F = s.F; mom = lambda n: s.rk(("m", n, p["skip"]), lambda: F.shift(p["skip"]) / F.shift(n)); dip = lambda n: s.rk(("d", n), lambda: -F / F.shift(n)); a = s.rk("acc", lambda: s.acc)
        return p["w_mom"] * (mom(p["mom_a"]) + mom(p["mom_b"])) / 2 + p["w_dip"] * (dip(p["dip_a"]) + dip(p["dip_b"])) / 2 + p["w_acc"] * np.where(np.isfinite(a), a, .5) + p["w_beta"] * s.rk(("b", p["beta_n"]), lambda: s.beta(p["beta_n"]))
    def decision_days(s, weekday):
        """last session of each ISO week on or before `weekday` (first session of the week if there is none)"""
        iso = s.idx.isocalendar(); g = pd.DataFrame({"yw": (iso.year * 100 + iso.week).values, "ok": s.idx.dayofweek.values <= weekday, "i": np.arange(len(s.idx))}); a = g.groupby("yw").i.min(); k = g[g.ok].groupby("yw").i.max()
        z = np.zeros(len(s.idx), bool); z[k.reindex(a.index).fillna(a).astype(int).values] = True; return z

@functools.lru_cache(maxsize=2)
def data(last=None): return Data(last)

def simulate(D, p, start, end, delay=0, log=None):
    idx, F, O, cik = D.idx, D.F.values, D.O, D.cik; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; S = D.score(p); dec = D.decision_days(p["weekday"]); K, fee = p["K"], p["fee"]
    n = np.zeros(F.shape[1]); last = n.copy(); cash = 1.; nav = np.full(len(idx), np.nan); q = []
    for t in range(i0 - 1, i1 + 1):
        if q and q[0][0] <= t:                                                                                   # fills at the open of t; share counts were fixed at the decision close
            g = q.pop(0)[1]; h = np.flatnonzero((n > 0) | (g > 0)); g = g[h].copy(); px = O[t, h].copy(); no = ~(px > 0); gone = no & ~np.isfinite(F[t, h]); px[gone] = last[h][gone]; hold = no & ~gone; px[hold] = 0; g[hold] = n[h][hold]   # delisted: paid out at the last price
            d = g - n[h]; s = np.minimum(d, 0); b = np.maximum(d, 0); cash -= (s * px).sum() * (1 - fee); bv = (b * px).sum(); sc = min(1., max(cash, 0) / (bv * (1 + fee))) if bv > 0 else 0.; n[h] = np.maximum(n[h] + s + b * sc, 0); cash -= bv * sc * (1 + fee)
        ok = np.isfinite(F[t]); last[ok] = F[t][ok]; nav[t] = cash + (n * last).sum()
        if t == i1: break
        if dec[t] or t == i0 - 1:
            e = np.flatnonzero(D.H[t] & np.isfinite(S[t]) & ok); L, seen = [], set()
            for j in e[np.argsort(-S[t, e], kind="stable")]:                                                     # one share class per company
                if cik[j] not in seen: seen.add(cik[j]); L.append(j)
            r = {j: k for k, j in enumerate(L)}; keep = sorted((j for j in np.flatnonzero(n > 0) if r.get(j, 10 ** 6) < p["out"]), key=r.get)[:K]; a = np.array(keep + [j for j in L if j not in keep][:K - len(keep)], int)
            g = np.zeros(len(n)); g[a] = nav[t] / K / F[t, a]; q.append((t + 1 + delay, g))
            if log is not None: log[idx[t]] = [D.cols[j] for j in sorted(a)]
    return pd.Series(nav[i0 - 1:i1 + 1], idx[i0 - 1:i1 + 1])

def params(draw=0):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k in P0:
            if k in ("weekday", "fee"): continue
            v = P0[k] * r.uniform(.8, 1.2); p[k] = v if k.startswith("w_") else int(round(v))
        p["weekday"] = int(r.integers(0, 5))
    return p

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    p = params(draw); p["fee"] *= fee_mult; return simulate(data(), p, start, end, delay)
