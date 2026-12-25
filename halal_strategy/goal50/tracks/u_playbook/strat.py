"""US playbook by market state, halal S&P 500 names. The state is read from SPY and from the breadth of all index members at each close; the book for that state trades at the next open.
 state (first match)  test                                                                                     book
 5 rebound            within 63 sessions after breadth (share of members above their 50-day average) came back   4 winners: 6/12-month momentum + beta, weekly, 25% trailing exit
                      above 50% following stress; stress = bear state or breadth < 15%
 4 bear               SPY 10% or more below its 252-day high and below its 200-day average                       5 pullback names: 3/5/10-session losers + beta, daily (pay for liquidity, highest when fear is highest)
 3 correction         SPY 5% or more below its high                                                              halal index (the planned low-beta book and the pullback book did not beat it)
 2 nervous            20-day realised volatility >= 15%                                                          the pullback book
 1 calm               everything else                                                                            4 leaders: 3/6-month return per unit of risk + beta + revenue acceleration, weekly, 25% trailing exit
 A state is left after 3 closes in a row outside it; the rebound starts at once. A name that loses its halal flag or its index seat is sold at the next open in every state (audit fix: the weekly books used to wait for the weekly decision). Long only, no leverage, idle money is cash at 0%.
build(start, end, coins=ignored, fee_mult, delay, draw) -> NAV (1.0 on the session before `start`). draw=0 frozen, draw>=1 jittered neighbour. Optional: minfee ($ per order) with cap ($ account), last (truncate the data), drop (names), book."""
import os, functools, pathlib, warnings
import numpy as np, pandas as pd, numba as nb
warnings.filterwarnings("ignore")
DATA = pathlib.Path(os.environ["HALAL_DATA"])
P0 = dict(qa=63, qb=126, ra=3, rb=5, rc=10, ma=126, mb=252, skip=21, beta_n=252, w_beta=1., w_acc=1., vol_n=20, trend_n=200, br_n=50, bear=.10, wash=.15, hold=63, thrust=.5, corr=.05, vol=.15, conf=3, weekday=4, fee=.0003)
LEAD, PULL, WIN = ("lead", 4, 22, 9., .25, 1), ("pull", 5, 15, .35, .99, 0), ("win", 4, 20, 9., .25, 1)      # score, names, keep while ranked in the top .., resize if off by .. (9 = never), trailing exit, weekly entries
BOOK = {1: LEAD, 2: PULL, 3: None, 4: PULL, 5: WIN}                                                           # None = halal index
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]

def repair(C, O, X):
    """vendor spin-off double adjustment: total-return close jumps >25% away from a price that moved <15% -> use the price return that day. Rescales earlier history only."""
    c, x = np.log(C / C.shift()), np.log(X / X.shift()); bad = ((c - x).abs() > .25) & (x.abs() < .15)
    if not bad.values.any(): return C, O
    k = np.exp((c - x).where(bad, 0.).fillna(0.)[::-1].cumsum()[::-1].shift(-1).fillna(0.)); return C * k, O * k

def revenue_growth(ciks, last=None):
    """(cik, fd = filing date, g): yoy growth of the newest quarter, both years from the SAME filing. Fiscal Q4 = 10-K year minus nine months of the preceding 10-Q; else full-year growth."""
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
        P, H, bc = (pd.read_pickle(DATA / f) for f in ("panel.pkl", "sharia.pkl", "bench_close.pkl"))
        cut = lambda v: v if last is None else v.loc[:last]
        C, O, X, V = (cut(P[k]) for k in ("close", "open", "px", "dvol")); M = cut(P["member"]).fillna(False).astype(bool); ok = cut(H["ok"]).reindex(C.index).reindex(columns=C.columns).fillna(False).astype(bool)
        cols = [c for c in C if M[c].any() and C[c].notna().any()]; C, O = repair(C[cols], O[cols], X[cols]); M = M[cols]
        s.idx, s.cols, s.M, s.F = C.index, np.array(cols), M, C.ffill(limit=5); s.R = s.F.pct_change(fill_method=None); s.spy = cut(bc["SPY"]).reindex(C.index)
        ck = H["cik"]; s.cik = np.array([int(ck[c]) if c in ck.index and pd.notna(ck[c]) else -1 - i for i, c in enumerate(cols)])
        HM = M & ok[cols]; E = (HM & C.notna() & O.notna()).values.copy()
        for k in np.unique(s.cik[pd.Series(s.cik).duplicated().values]):                       # one share class per company: the more liquid one so far
            j = np.flatnonzero(s.cik == k); L = V[cols].iloc[:, j].rolling(60, min_periods=1).mean().values; b = np.where(np.isfinite(L), L, -1).argmax(1)
            for q, jj in enumerate(j): E[:, jj] &= b == q
        s.E, s.HM = E, HM.values.copy()
        w = HM.shift(1).fillna(False).astype(bool); ov = (O / s.F.shift() - 1).where(w).mean(axis=1).fillna(0.); cc = s.R.where(w).mean(axis=1).fillna(0.) - .005 / 252                                   # halal index stand-in: equal-weight halal members, 0.5% a year fund fee
        ic = (1 + cc).cumprod(); io = ic.shift().fillna(1.) * (1 + ov)
        s.C2 = np.column_stack([s.F.values, ic.values]); s.O2 = np.column_stack([O.values, io.values]); s.N = len(cols)
        g = revenue_growth(sorted(set(s.cik[s.cik > 0])), last); g["acc"] = g.g - g.groupby("cik").g.shift(); g = g.dropna(subset=["acc"]); A = np.full(C.shape, np.nan); by = dict(tuple(g.groupby("cik")))
        for j, k in enumerate(s.cik):
            if k not in by: continue
            p = s.idx.searchsorted(by[k].fd.values, "right"); v = by[k].acc.values              # usable the session after `filed`, stale after 150 sessions
            for i in range(len(p)): A[p[i]:min(p[i + 1] if i + 1 < len(p) else 10 ** 9, p[i] + 150), j] = v[i]
        s.acc = pd.DataFrame(A, s.idx, cols); s._c = {}
    def memo(s, key, f):
        if key not in s._c: s._c[key] = f()
        return s._c[key]
    def rk(s, key, f):                                                                          # percentile among that day's index members, 0.5 if unknown
        return s.memo(key, lambda: f().where(s.M).rank(axis=1, pct=True).values.astype(np.float32))
    def b_(s, n): m = s.spy.pct_change(); return s.R.rolling(n, min_periods=int(n * .96)).cov(m).div(m.rolling(n, min_periods=int(n * .96)).var(), axis=0)
    def beta(s, n): return s.rk(("b", n), lambda: s.b_(n))
    def radj(s, n): return s.rk(("q", n), lambda: (s.F / s.F.shift(n) - 1) / s.R.rolling(n, min_periods=int(n * .95)).std())
    def mom(s, n, k): return s.rk(("m", n, k), lambda: s.F.shift(k) / s.F.shift(n))
    def loss(s, n): return s.rk(("r", n), lambda: -s.F / s.F.shift(n))
    def accr(s): a = s.rk("acc", lambda: s.acc); return np.where(np.isfinite(a), a, .5)
    def score(s, kind, p):
        """sums of member percentiles"""
        if kind == "lead": return (s.radj(p["qa"]) + s.radj(p["qb"])) / 2 + p["w_beta"] * s.beta(p["beta_n"]) + p["w_acc"] * s.accr()
        if kind == "pull": return (s.loss(p["ra"]) + s.loss(p["rb"]) + s.loss(p["rc"])) / 3 + p["w_beta"] * s.beta(p["beta_n"])
        if kind == "win": return (s.mom(p["ma"], p["skip"]) + s.mom(p["mb"], p["skip"])) / 2 + p["w_beta"] * s.beta(p["beta_n"])
    def states(s, p):
        def f():
            x = s.spy; dd = (x / x.rolling(252, min_periods=60).max() - 1).values; v = (x.pct_change().rolling(p["vol_n"]).std() * 252 ** .5).values; dn = (x < x.rolling(p["trend_n"]).mean()).values
            a = s.F.rolling(p["br_n"], min_periods=p["br_n"]).mean(); br = ((s.F > a) & s.M).sum(axis=1).values / np.maximum((a.notna() & s.M).sum(axis=1).values, 1); br[:p["br_n"]] = .5
            bear = (dd <= -p["bear"]) & dn; stress = bear | (br < p["wash"]); st = np.zeros(len(x), int); ls = -10 ** 9; rb = -10 ** 9
            for t in range(len(x)):
                if stress[t] and not (rb > -1 and t - rb < p["hold"] and br[t] > p["wash"]): ls, rb = t, -10 ** 9
                if ls >= 0 and rb < 0 and br[t] > p["thrust"] and t - ls <= p["hold"]: rb, ls = t, -10 ** 9
                st[t] = 5 if rb >= 0 and t - rb < p["hold"] else 4 if bear[t] else 3 if dd[t] <= -p["corr"] else 2 if v[t] >= p["vol"] else 1
            raw = st.copy(); c = 0
            for t in range(1, len(x)):                                                          # anti-flicker: leave a state after `conf` closes in a row outside it; the rebound starts at once (it has its own confirmation)
                c = c + 1 if raw[t] != st[t - 1] else 0
                st[t] = raw[t] if c >= p["conf"] or raw[t] == 5 else st[t - 1]
                if st[t] == raw[t]: c = 0
            return st, dd, v, br
        return s.memo(("st",) + tuple(p[k] for k in ("vol_n", "trend_n", "br_n", "bear", "wash", "hold", "thrust", "corr", "vol", "conf")), f)
    def week(s, weekday):
        """last session of each ISO week on or before `weekday` (first session of the week if there is none)"""
        iso = s.idx.isocalendar(); g = pd.DataFrame({"yw": (iso.year * 100 + iso.week).values, "ok": s.idx.dayofweek.values <= weekday, "i": np.arange(len(s.idx))}); a = g.groupby("yw").i.min(); k = g[g.ok].groupby("yw").i.max()
        z = np.zeros(len(s.idx), bool); z[k.reindex(a.index).fillna(a).astype(int).values] = True; return z

@functools.lru_cache(maxsize=3)
def data(last=None): return Data(last)

@nb.njit(cache=False)
def simulate(S, legal, F, O, st, dec, K, out, band, stop, park, i0, i1, fee, minfee, cap):
    """S: score of the rule that is active on day t (nan = not eligible). park >= 0: everything in that column (halal index) instead of stocks. Decide on close t, fill at open t+1."""
    T, N = F.shape; NS = S.shape[1]; n = np.zeros(N); last = np.zeros(N); pk = np.zeros(N); g = np.zeros(N); cash = cap; nav = np.full(T, np.nan); H = np.zeros((T, N), nb.float32); pend = False; turn = 0.; orders = 0
    for t in range(i0 - 1, i1 + 1):
        if pend:
            pend = False; need = 0.
            for j in range(N):
                if n[j] > 0 and g[j] < n[j]:
                    px = O[t, j]
                    if not px > 0:
                        if np.isfinite(F[t, j]): continue
                        px = last[j]                                                            # delisted: paid at the last price
                    v = (n[j] - g[j]) * px; cash += v - max(v * fee, minfee); n[j] = g[j]; turn += v / nav[t - 1]; orders += 1
            for j in range(N):
                if g[j] > n[j] and O[t, j] > 0: need += (g[j] - n[j]) * O[t, j] * (1 + fee) + minfee
            sc = min(1., max(cash, 0.) / need) if need > 0 else 0.
            for j in range(N):
                if g[j] > n[j] and O[t, j] > 0:
                    v = (g[j] - n[j]) * sc * O[t, j]; cash -= v + max(v * fee, minfee)
                    if n[j] == 0: pk[j] = O[t, j]
                    n[j] += (g[j] - n[j]) * sc; orders += 1
        v = cash
        for j in range(N):
            if np.isfinite(F[t, j]): last[j] = F[t, j]
            if n[j] > 0: pk[j] = max(pk[j], last[j]); v += n[j] * last[j]; H[t, j] = n[j] * last[j]
        nav[t] = v
        for j in range(N): H[t, j] /= v
        if t == i1: break
        chg = t == i0 - 1 or st[t] != st[t - 1]; g[:] = n
        if park[t] != -1:
            a = park[t]
            for j in range(N):
                if j != a: g[j] = 0.
            if n[a] == 0 or cash > .02 * v: g[a] = v / F[t, a]
        else:
            for j in range(NS, N): g[j] = 0.
            for j in range(NS):
                if n[j] > 0 and (not np.isfinite(F[t, j]) or last[j] <= pk[j] * (1 - stop[t]) or not legal[t, j]): g[j] = 0.
            if dec[t] or chg:
                x = np.where(np.isfinite(S[t]), S[t], -1e18); order = np.argsort(-x, kind="mergesort"); m = 0
                while m < NS and x[order[m]] > -1e17: m += 1
                k = 0; keep = np.zeros(NS, nb.boolean); kk = K[t]; used = 0.
                for r in range(min(m, out[t])):
                    j = order[r]
                    if k < kk and g[j] > 0:
                        keep[j] = True; k += 1; b = min(band[t], .35) if chg else band[t]
                        if abs(n[j] * last[j] / v * kk - 1) > b: g[j] = v / kk / last[j]
                        used += g[j] * last[j]
                for j in range(NS):
                    if not keep[j]: g[j] = 0.
                per = min(max(v - used, 0.) / max(kk - k, 1), 1. * v / kk if band[t] < 1 else 1.5 * v / kk)
                for r in range(m):
                    if k >= kk: break
                    j = order[r]
                    if n[j] == 0 and np.isfinite(F[t, j]): g[j] = per / F[t, j]; k += 1
        for j in range(N):
            if g[j] != n[j]: pend = True
    return nav, H, turn, orders

def params(draw=0):
    p = dict(P0)
    if not draw: return p, BOOK
    r = np.random.default_rng(draw)
    for k, v in P0.items():
        if k not in ("weekday", "fee"): x = v * r.uniform(.8, 1.2); p[k] = int(round(x)) if isinstance(v, int) else x
    p["weekday"] = int(r.integers(0, 5)); u = r.uniform(.8, 1.2, (4, 4)); B = {}                # names, exit rank, resize band and trailing exit move per rule, not per state
    for i, q in enumerate((LEAD, PULL, WIN)): K = int(round(q[1] * u[i, 0])); B[q[0]] = (q[0], K, max(K, int(round(q[2] * u[i, 1]))), q[3] * u[i, 2] if q[3] < 1 else q[3], min(q[4] * u[i, 3], .99), q[5])
    return p, {s: q and B[q[0]] for s, q in BOOK.items()}

def run(D, p, book, start, end, delay=0, minfee=0., cap=25000., scores=None, elig=None):
    st = D.states(p)[0]; T, N = len(D.idx), D.N; S = np.full((T, N), np.nan); K, out, park = np.ones(T, int), np.ones(T, int), np.full(T, -1); band, stop = np.ones(T), np.ones(T); dec = np.zeros(T, bool); wk = D.week(p["weekday"])
    for s, q in book.items():
        m = st == s
        if q is None: park[m] = N; continue
        S[m] = (scores[q[0]] if scores else D.memo(("S", q[0]), lambda: D.score(q[0], p)))[m]; K[m], out[m], band[m], stop[m] = q[1:5]; dec[m] = wk[m] if q[5] else True
    S = np.where(D.E if elig is None else elig, S, np.nan); legal = D.HM
    if delay: S, legal, st, dec, K, out, band, stop, park = (np.concatenate([x[:1].repeat(delay, 0), x[:-delay]]) for x in (S, legal, st, dec, K, out, band, stop, park))      # every signal one session older
    i0 = max(D.idx.searchsorted(pd.Timestamp(start)), 1); i1 = D.idx.searchsorted(pd.Timestamp(end), "right") - 1
    nav, H, turn, orders = simulate(S, legal, D.C2, D.O2, st, dec, K, out, band, stop, park, i0, i1, p["fee"], minfee, cap); return pd.Series(nav[i0 - 1:i1 + 1] / cap, D.idx[i0 - 1:i1 + 1]), H[i0 - 1:i1 + 1], turn, orders

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, minfee=0., cap=25000., last=None, drop=(), book=None, full=False):
    D = data(last); p, b = params(draw); p["fee"] *= fee_mult
    if D._c.get("draw") != draw: D._c = {"draw": draw}                                           # keep one parameter set in memory
    r = run(D, p, book or b, start, end, delay, minfee, cap, elig=D.E & ~np.isin(D.cols, list(drop)) if len(drop) else None); return r if full else r[0]
