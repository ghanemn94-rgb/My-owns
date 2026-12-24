"""Halal S&P 500 stocks, weekly, equal weight, always invested. Five equally weighted percentile blocks, the fifth and the clean-up of the second come from earnings releases:
1 momentum (6 and 12 months, last month skipped)  2 pullback (5- and 21-session loss, release sessions taken out: a fall on news is not a bargain, a fall without news tends to be undone)
3 revenue acceleration  4 market beta  5 earnings confirmation = reaction to the newest release (market-adjusted, in units of the stock's own daily volatility) + reported year-over-year surprise (net income, operating income, revenue; in units of its own history).
Release time = SEC acceptance of the 8-K item 2.02, UTC -> New York. Accepted before 16:00 on session t: reaction = session t; later: the next session. Reported numbers count from the session after `filed`. Decide on the close, trade the next open.
build(start, end, coins=ignored, fee_mult, delay, draw) -> NAV (1.0 on the session before `start`). draw=0 frozen, draw>=1 jittered neighbour."""
import os, functools, pathlib, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
DATA = pathlib.Path(os.environ["HALAL_DATA"])
P0 = dict(K=5, out=10, mom_a=126, mom_b=252, skip=21, dip_a=5, dip_b=21, beta_n=252, vol_n=60, stale=80, w_mom=1., w_dip=1., w_acc=1., w_beta=1., w_earn=1., band=.25, weekday=4, fee=.0003, minfee=0.)
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]

def quarters(d):
    """newest quarter (v) and the same quarter a year earlier (v1), both from the same filing (immune to restatements, tag changes and splits); fiscal Q4 = year (10-K) minus nine months (preceding 10-Q)"""
    d = d[d.form.isin(["10-Q", "10-K", "10-QT", "10-KT"])].copy(); d["fd"] = pd.to_datetime(d.filed); d["e"] = pd.to_datetime(d.end); d["n"] = (d.e - pd.to_datetime(d.start)).dt.days
    d["cls"] = np.select([d.n.between(80, 100), d.n.between(255, 290), d.n.between(350, 380)], [1, 3, 4], 0); d = d[d.cls > 0].drop_duplicates(["cik", "fd", "tag", "cls", "e"], keep="last"); K = ["cik", "fd", "tag", "cls"]
    d["em"] = d.groupby(["cik", "fd"]).e.transform("max"); a = d[(d.e == d.em) & ((d.fd - d.e).dt.days <= 200)]; m = a.merge(d[K + ["e", "val"]], on=K, suffixes=("", "1")); m = m[(m.e - m.e1).dt.days.between(350, 380)][K + ["e", "val", "val1"]].drop_duplicates(K)
    q, n9, fy = (m[m.cls == c].drop(columns="cls") for c in (1, 3, 4)); z = fy.merge(n9, on=["cik", "tag"], suffixes=("", "9")); z = z[(z.fd9 < z.fd) & (z.e - z.e9).dt.days.between(80, 100)].sort_values(["cik", "fd", "tag", "fd9", "val9", "val19"]).drop_duplicates(["cik", "fd", "tag"], keep="last")
    z = z.assign(val=z.val - z.val9, val1=z.val1 - z.val19)[["cik", "fd", "tag", "e", "val", "val1"]]; return pd.concat([q, z]).sort_values(["cik", "tag", "fd"]).drop_duplicates(["cik", "fd", "tag"]).rename(columns={"val": "v", "val1": "v1"})

def fundamentals(ciks, last=None):
    """-> cik, fd, sue_ni, sue_oi, sue_rev (yoy change / std of the 8 previous yoy changes), acc (yoy revenue growth minus that of the previous quarter); first report of each quarter"""
    e = pd.read_parquet(DATA / "earn/eps.parquet"); e = e[e.tag.isin(["NetIncomeLoss", "OperatingIncomeLoss"]) & e.cik.isin(ciks)]; L = []
    for k in ciks:
        f = DATA / f"sec/{k}.parquet"
        if f.exists(): d = pd.read_parquet(f); d = d[d.tag.isin(REV) & (d.val > 0)]; L.append(d.assign(cik=k))
    r = pd.concat(L)
    if last is not None: r, e = r[r.filed <= str(last)[:10]], e[e.filed <= str(last)[:10]]
    r = quarters(r).sort_values(["cik", "fd", "v", "v1", "tag"], ascending=[True, True, False, False, True]).drop_duplicates(["cik", "fd"]); q = quarters(e); x = r[["cik", "fd", "e", "v", "v1"]].rename(columns={"v": "rev", "v1": "rev1"})
    for n, t in (("ni", "NetIncomeLoss"), ("oi", "OperatingIncomeLoss")): x = x.merge(q[q.tag == t][["cik", "fd", "e", "v", "v1"]].rename(columns={"v": n, "v1": n + "1"}), on=["cik", "fd", "e"], how="outer")
    x = x.sort_values(["cik", "fd"]).drop_duplicates(["cik", "e"])
    for n in ("ni", "oi", "rev"): d = x[n] - x[n + "1"]; x["sue_" + n] = d / d.groupby(x.cik).transform(lambda v: v.shift().rolling(8, min_periods=4).std())
    g = x.rev / x.rev1 - 1; x["acc"] = g - g.groupby(x.cik).shift(); return x.replace([np.inf, -np.inf], np.nan)

def repair(C, O, X):
    """vendor spin-off double adjustment: the total-return close jumps >25% away from the price while the price moved <15% -> use the price return that day. Only rescales earlier history."""
    c, x = np.log(C / C.shift()), np.log(X / X.shift()); bad = ((c - x).abs() > .25) & (x.abs() < .15)
    if not bad.values.any(): return C, O
    k = np.exp((c - x).where(bad, 0.).fillna(0.)[::-1].cumsum()[::-1].shift(-1).fillna(0.)); return C * k, O * k

class Data:
    def __init__(s, last=None):
        P = pd.read_pickle(DATA / "panel.pkl"); H = pd.read_pickle(DATA / "sharia.pkl"); spy = pd.read_pickle(DATA / "bench_close.pkl")["SPY"]; cut = lambda v: v if last is None else v.loc[:last]
        C, O, X = (cut(P[k]) for k in ("close", "open", "px")); M = cut(P["member"]).fillna(False).astype(bool); ok = cut(H["ok"]).reindex(C.index).fillna(False).astype(bool)
        cols = [c for c in C if M[c].any() and C[c].notna().any()]; C, O = repair(C[cols], O[cols], X[cols]); M = M[cols]
        s.idx, s.cols, s.O, s.M = C.index, cols, O.values, M; s.dH = M & ok[cols]; s.H = s.dH.values; s.F = C.ffill(limit=5); s.spy = cut(spy).reindex(s.idx)
        ck = H["cik"]; s.cik = np.array([int(ck[c]) if c in ck.index and pd.notna(ck[c]) else -1 - i for i, c in enumerate(cols)])
        r = s.F.pct_change(fill_method=None); s.mk = r.where(s.dH.shift(1).fillna(False).astype(bool)).mean(axis=1).fillna(0.); s.AR = r.sub(s.mk, axis=0)          # market = equal-weight halal members
        a = pd.read_parquet(DATA / "earn/ann.parquet"); ny = a.accepted_utc.dt.tz_convert("America/New_York").dt.tz_localize(None); a = a.assign(day=ny.dt.normalize(), late=ny.dt.hour >= 16)
        a = a[(a.day >= s.idx[0]) & (a.day <= s.idx[-1])]; i = s.idx.searchsorted(a.day.values, "left"); on = s.idx[np.minimum(i, len(s.idx) - 1)] == a.day.values
        a["r"] = i + (on & a.late.values); a = a[a.r < len(s.idx)].sort_values(["cik", "r"]); s.ev = {}
        for k, g in a.groupby("cik"):
            v, q = np.unique(g.r.values), []
            for x in v:
                if not q or x - q[-1] >= 6: q.append(x)                                   # the same release re-filed within a week counts once
            s.ev[k] = np.array(q)
        s.E = np.zeros(s.F.shape, bool)
        for j, k in enumerate(s.cik):
            if k in s.ev: s.E[s.ev[k], j] = True
        s.fu = fundamentals(sorted(set(s.cik[s.cik > 0])), last); s._c = {}
    def rk(s, key, f):
        if key not in s._c: s._c[key] = f().where(s.M).rank(axis=1, pct=True).values      # percentile among that day's index members
        return s._c[key]
    def state(s, rows, stale):
        """rows: (session, column, value) in time order -> matrix holding the newest value for `stale` sessions"""
        Z = np.full(s.F.shape, np.nan)
        for r, j, v in rows: Z[r:, j] = np.nan; Z[r:r + stale, j] = v
        return pd.DataFrame(Z, s.idx, s.cols)
    def reaction(s, vol_n, stale):
        A = s.AR.values; V = s.AR.rolling(vol_n, min_periods=int(vol_n * .66)).std().shift(3).values; z = A / V
        return s.state([(r, j, z[r, j]) for j, k in enumerate(s.cik) for r in s.ev.get(k, []) if np.isfinite(z[r, j])], stale)
    def fund(s, col):
        x = s.fu[s.fu[col].notna()]; p = s.idx.searchsorted(x.fd.values, "right"); by = {}
        for k, q, v in zip(x.cik.values, p, x[col].values): by.setdefault(k, []).append((q, v))                          # usable the session after `filed`, stale after 150 sessions
        return s.state([(q, j, v) for j, k in enumerate(s.cik) for q, v in by.get(k, []) if 0 < q < len(s.idx)], 150)
    def earn(s, p):
        """mean of the reaction rank and the surprise rank, ranked again; a missing part is left out, 0.5 if both are missing"""
        k = ("earn", p["vol_n"], p["stale"])
        if k not in s._c:
            z = s.rk(("z", p["vol_n"], p["stale"]), lambda: s.reaction(p["vol_n"], p["stale"])); u = np.nanmean([s.rk(c, lambda: s.fund(c)) for c in ("sue_ni", "sue_oi", "sue_rev")], axis=0)
            s._c[k] = pd.DataFrame(np.nanmean([z, u], axis=0), s.idx, s.cols).where(s.M).rank(axis=1, pct=True).fillna(.5).values
        return s._c[k]
    def dip(s, n):
        x = pd.DataFrame(np.where(s.E, np.log1p(s.mk.values)[:, None], np.log(s.F).diff().values), s.idx, s.cols); return -x.rolling(n, min_periods=n).sum().round(9)          # release sessions replaced by the market
    def beta(s, n):
        R, m = s.F.pct_change(fill_method=None), s.spy.pct_change(); return R.rolling(n, min_periods=int(n * .96)).cov(m).div(m.rolling(n, min_periods=int(n * .96)).var(), axis=0)
    def score(s, p):
        F = s.F; mom = lambda n: s.rk(("m", n, p["skip"]), lambda: F.shift(p["skip"]) / F.shift(n)); dip = lambda n: s.rk(("d", n), lambda: s.dip(n)); a = s.rk("acc", lambda: s.fund("acc"))
        return p["w_mom"] * (mom(p["mom_a"]) + mom(p["mom_b"])) / 2 + p["w_dip"] * (dip(p["dip_a"]) + dip(p["dip_b"])) / 2 + p["w_acc"] * np.where(np.isfinite(a), a, .5) + p["w_beta"] * s.rk(("b", p["beta_n"]), lambda: s.beta(p["beta_n"])) + p["w_earn"] * s.earn(p)
    def decision_days(s, weekday):
        """last session of each ISO week on or before `weekday` (first session of the week if there is none)"""
        iso = s.idx.isocalendar(); g = pd.DataFrame({"yw": (iso.year * 100 + iso.week).values, "ok": s.idx.dayofweek.values <= weekday, "i": np.arange(len(s.idx))}); a = g.groupby("yw").i.min(); k = g[g.ok].groupby("yw").i.max()
        z = np.zeros(len(s.idx), bool); z[k.reindex(a.index).fillna(a).astype(int).values] = True; return z

@functools.lru_cache(maxsize=2)
def data(last=None): return Data(last)

def simulate(D, p, start, end, delay=0, log=None, S=None, U=None):
    idx, F, O, cik = D.idx, D.F.values, D.O, D.cik; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; S = D.score(p) if S is None else S; U = D.H if U is None else U; dec = D.decision_days(p["weekday"]); K, fee, mf = p["K"], p["fee"], p["minfee"]
    n = np.zeros(F.shape[1]); last = n.copy(); cash = 1.; nav = np.full(len(idx), np.nan); q = []; ntr = 0; cost = lambda v: np.where(v > 0, np.maximum(v * fee, mf), 0.).sum(); turn = 0.
    for t in range(i0 - 1, i1 + 1):
        if q and q[0][0] <= t:                                                                                   # fills at the open of t; share counts were fixed at the decision close
            g = q.pop(0)[1]; h = np.flatnonzero((n > 0) | (g > 0)); g = g[h].copy(); px = O[t, h].copy(); no = ~(px > 0); gone = no & ~np.isfinite(F[t, h]); px[gone] = last[h][gone]; hold = no & ~gone; px[hold] = 0; g[hold] = n[h][hold]   # delisted: paid out at the last price
            d = g - n[h]; s = np.minimum(d, 0); b = np.maximum(d, 0); sv, bv = -s * px, b * px; cash += sv.sum() - cost(sv); need = bv.sum() + cost(bv); sc = min(1., max(cash, 0) / need) if need > 0 else 0.
            n[h] = np.maximum(n[h] + s + b * sc, 0); cash -= need * sc; ntr += int((sv > 0).sum() + (bv > 0).sum()); turn += (sv.sum() + bv.sum()) / nav[t - 1]
        ok = np.isfinite(F[t]); last[ok] = F[t][ok]; nav[t] = cash + (n * last).sum()
        if t == i1: break
        if dec[t] or t == i0 - 1:
            e = np.flatnonzero(U[t] & np.isfinite(S[t]) & ok); L, seen = [], set()
            for j in e[np.argsort(-S[t, e], kind="stable")]:                                                     # one share class per company
                if cik[j] not in seen: seen.add(cik[j]); L.append(j)
            r = {j: k for k, j in enumerate(L)}; keep = sorted((j for j in np.flatnonzero(n > 0) if r.get(j, 10 ** 6) < p["out"]), key=r.get)[:K]; new = [j for j in L if j not in keep][:K - len(keep)]; g = np.zeros(len(n))
            for j in keep: g[j] = n[j] if abs(n[j] * last[j] / nav[t] * K - 1) <= p["band"] else nav[t] / K / F[t, j]       # resize only when a holding is >25% away from its slot
            for j in new: g[j] = nav[t] / K / F[t, j]
            q.append((t + 1 + delay, g))
            if log is not None: log[idx[t]] = [D.cols[j] for j in keep + new]
    s = pd.Series(nav[i0 - 1:i1 + 1], idx[i0 - 1:i1 + 1]); s.attrs.update(orders=ntr, turnover=turn); return s

def params(draw=0):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k in P0:
            if k in ("weekday", "fee", "minfee"): continue
            v = P0[k] * r.uniform(.8, 1.2); p[k] = v if isinstance(P0[k], float) else int(round(v))
        p["out"] = max(p["out"], p["K"]); p["weekday"] = int(r.integers(0, 5))
    return p

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    p = params(draw); p["fee"] *= fee_mult; p["minfee"] *= fee_mult; return simulate(data(), p, start, end, delay)
