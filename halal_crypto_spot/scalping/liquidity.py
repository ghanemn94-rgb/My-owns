"""SC6 idea: be paid for liquidity instead of predicting. Resting (post-only) bids under the market on small and large halal coins; every day at
00:00 UTC cash is split into K equal slots and given to the K coins where the same rule earned most over the previous L days (none if none earned).
A bid is always backed by its slot's cash, so nothing is borrowed. Usage: download [design|test] i n | design"""
import sys, json, itertools, pathlib, numpy as np, pandas as pd, numba as nb; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from data1m import ROOT, RAW, IS_END, _unlocked, fetch; from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
N, MINVOL, ACCT, THRU, BRK = 60, 5e5, 50000., .0005, .4
TIERS = {"brief .20/.20": (.002, .002), "standard .10/.15": (.001, .0015), "zero-fee 0/.05": (0., .0005)}


def ticksize(c):
    c = c[np.isfinite(c)]; m = np.median(c)                          # smallest decimal step that reproduces the quoted prices
    for k in range(0, 9):
        if np.mean(np.abs(c * 10**k - np.round(c * 10**k)) < 2e-7 * m * 10**k + 1e-9) > .97: return 10.0**-k
    return 1e-8


def universe():
    X = pd.read_parquet(ROOT / "data" / "panel_1d.parquet"); pick = lambda f: X[[c for c in X if c.endswith("|" + f)]].rename(columns=lambda c: c.split("|")[0])
    V, C = pick("qvol"), pick("close"); adv = V.rolling(90, min_periods=60).median(); h = C.notna().cumsum(); out = {}
    for q in pd.date_range("2018-04-01", "2026-10-01", freq="QS"):
        p = q - pd.Timedelta(days=1); out[str(q.date())] = list(adv.loc[p].where((h.loc[p] >= 200) & C.loc[p].notna() & (adv.loc[p] > MINVOL)).dropna().nlargest(N).index)
    return out


def load(c, q):
    q = pd.Timestamp(q)
    if q + pd.offsets.QuarterBegin(1, startingMonth=1) - pd.Timedelta(days=1) > IS_END and not _unlocked(): raise PermissionError("LOCKED")
    P = []
    for m in pd.date_range(q, periods=3, freq="MS"): f = RAW / f"{c}_{str(m)[:7]}.npy"; P.append(np.load(f) if f.exists() else np.full((m.days_in_month * 1440, 7), np.nan, np.float32))
    a = np.concatenate(P)
    if c == "LUNA_OLD": a[pd.date_range(q, periods=len(a), freq="min") > pd.Timestamp("2022-05-13 00:45")] = np.nan
    return a.astype(np.float64)


@nb.njit(cache=True)
def stream(O, H, L, C, V, R, W, HI, tick, dfix, dvol, tpf, hold, thru, brk):
    """One coin, one position at a time. Returns trades: entry minute, exit minute, entry px, exit px, exit was maker, quote volume of the fill minute."""
    T = len(O); out = []; pos = False; ep = tg = last = 0.; et = lb = 0
    for t in range(1, T):
        if pos:
            px = 0.; mk = 0.
            if O[t] > 0 and t - et >= hold: px = O[t]
            elif H[t] >= max(tg + .99 * tick, tg * (1 + thru)): px = tg; mk = 1.
            elif t - lb > 720 or t == T - 1: px = last * (.9 if t - lb > 720 else 1.)
            if px > 0: out.append((float(et), float(t), ep, px, mk, V[et])); pos = False
            if C[t] > 0: last = C[t]; lb = t
            continue
        if not (C[t - 1] > 0 and O[t] > 0 and R[t - 1] > 0): continue
        d = dfix if dfix > 0 else dvol * W[t - 1]
        if not (d > .002) or C[t - 1] < HI[t - 1] * (1 - brk): continue
        b = np.floor(R[t - 1] * (1 - d) / tick + 1e-4) * tick
        if b < C[t - 1] and b > 0 and L[t] <= min(b - .99 * tick, b * (1 - thru)):
            pos = True; ep = b; et = t; tg = np.ceil(b * (1 + d * tpf) / tick - 1e-4) * tick; last = C[t] if C[t] > 0 else b; lb = t
    return out


REF = ("close", "mean15"); DD = [(x, 0.) for x in (.01, .015, .02, .03, .05)] + [(0., x) for x in (5., 8., 12., 18.)]; TPF = (.33, .67, 1.5); HOLD = (15, 60, 240)
CF = [(r, d, tp, h) for r in REF for d in DD for tp in TPF for h in HOLD]


def job(a):
    c, q, cfs, thru, delay = a; x = load(c, q); o, h, l, cl, v = (x[:, j] for j in range(5)); v = np.nan_to_num(v); s = pd.Series(cl)
    if np.isfinite(cl).sum() < 3000: return None
    tick = ticksize(cl[:43200][np.isfinite(cl[:43200])] if np.isfinite(cl[:43200]).sum() > 1000 else cl); W = np.log(s.ffill(limit=5)).diff().rolling(1440, min_periods=600).std().to_numpy(); HI = pd.Series(h).rolling(1440, min_periods=60).max().to_numpy()
    R = {"close": cl, "mean15": s.rolling(15, min_periods=8).mean().to_numpy()}
    if delay: R = {k: np.r_[np.full(delay, np.nan), z[:-delay]] for k, z in R.items()}
    return c, q, [np.array(stream(o, h, l, cl, v, R[r], W, HI, tick, d[0], d[1], tp, hd, thru, BRK)).reshape(-1, 6) for r, d, tp, hd in cfs]


def portfolio(S, qs, i, cm, ct, K, Ls, acct=ACCT, need=0.):
    """S: {(coin, quarter): trades per config}. Daily slot returns, coin choice from trades CLOSED before that day. Ls=0: equal split over the whole universe."""
    out = []; days = pd.date_range(qs[0], pd.Timestamp(qs[-1]) + pd.offsets.QuarterEnd(startingMonth=3)); pos = {str(d.date()): k for k, d in enumerate(days)}; coins = sorted({c for c, _ in S}); ci = {c: j for j, c in enumerate(coins)}
    M = np.zeros((len(days), len(coins))); act = np.zeros_like(M, bool); cnt = np.zeros_like(M)
    for (c, q), tr in S.items():
        b = pos[q]; j = ci[c]; n = (pd.Timestamp(q) + pd.offsets.QuarterEnd(startingMonth=3) - pd.Timestamp(q)).days + 1; act[b:b + n, j] = True; T = tr[i]
        if not len(T): continue
        net = T[:, 3] / T[:, 2] * (1 - cm) * (1 - np.where(T[:, 4] > 0, cm, ct)) - 1; slot = acct / (K if K else 10); fr = np.minimum(1., .1 * T[:, 5] / slot); lg = np.log1p(net * fr); dy = b + (T[:, 0] // 1440).astype(int); np.add.at(M[:, j], dy, lg); np.add.at(cnt[:, j], dy, 1)
    if not Ls: r = np.where(act, np.expm1(M), 0).sum(1) / np.maximum(act.sum(1), 1); return pd.Series(r, days), cnt.sum(1) / 1
    cs = np.vstack([np.zeros(len(coins)), np.cumsum(M, 0)]); r = np.zeros(len(days)); nt = np.zeros(len(days))
    for t in range(3, len(days)):
        sc = cs[t] - cs[max(0, t - Ls)] if t else cs[0]; sc = np.where(act[t], sc, -9.); top = np.argsort(-sc)[:K]; top = top[sc[top] > need]; r[t] = np.expm1(M[t, top]).sum() / K; nt[t] = cnt[t, top].sum()
    return pd.Series(r, days), nt


def geo(r): return 100 * np.expm1(np.log1p(r).mean())
def dd(r): e = (1 + r).cumprod(); return 100 * (e / e.cummax().clip(lower=1) - 1).min()


if __name__ == "__main__":
    U = universe(); json.dump(U, open(HERE / "universe_liq.json", "w"), indent=0)
    if sys.argv[1] == "download":
        lo, hi = ("2018", "2021") if sys.argv[2] == "design" else ("2021", "2027"); J = sorted({(c, str(m)[:7]) for q, cs in U.items() if lo <= q < hi for m in pd.date_range(q, periods=3, freq="MS") for c in cs if m < pd.Timestamp("2026-12-01")}); J = [j for j in J if not (RAW / f"{j[0]}_{j[1]}.npy").exists()][int(sys.argv[3])::int(sys.argv[4])]
        with ThreadPoolExecutor(8) as ex: r = list(ex.map(fetch, J)); print("ok", r.count(1), "missing", [j for j, x in zip(J, r) if x == 0], "failed", r.count(-1))
    if sys.argv[1] == "design":
        # fill checks: own price in, own price out; a touch is not a fill
        z = lambda *x: np.array(x, float); inf = np.full(4, 99.); f = lambda O, H, L, C: stream(O, H, L, C, inf, C, inf, C, .001, .01, 0., 1., 99, 0., .9); t = f(z(10, 10, 9.9, 9.95), z(10, 10, 9.95, 10.1), z(10, 9.8, 9.9, 9.95), z(10, 9.9, 9.95, 10.1)); assert len(t) == 1 and t[0][2] == 9.9 and abs(t[0][3] - 9.999) < 1e-9; assert not f(z(10, 10), z(10, 10), z(10, 9.9), z(10, 10))
        QS = [q for q in U if q < "2021"]
        with ProcessPoolExecutor(4) as ex: S = {(x[0], x[1]): x[2] for x in ex.map(job, [(c, q, CF, THRU, 0) for q in QS for c in U[q]], chunksize=2) if x}
        rows = []
        for (tn, (cm, ct)), (i, cf) in itertools.product(TIERS.items(), enumerate(CF)):
            for K, Ls in ((0, 0), (3, 7), (5, 7), (5, 30), (10, 30)):
                r, n = portfolio(S, QS, i, cm, ct, K, Ls); rows.append((tn, *cf, K, Ls, geo(r), geo(r["2018"]), geo(r["2019"]), geo(r["2020"]), dd(r), n.mean()))
        Z = pd.DataFrame(rows, columns="tier ref d tpf hold K L geo y18 y19 y20 dd per_day".split()); Z.to_csv(HERE / "liquidity_design.csv", index=False, float_format="%.4f"); pd.set_option("display.width", 200)
        for tn in TIERS:
            for sel in (False, True): z = Z[(Z.tier == tn) & ((Z.K > 0) == sel)]; print(f"\n{tn} | {'daily coin selection' if sel else 'equal split, all coins'} | {len(z)} configs, {(z.geo > 0).mean():.0%} positive, >=0.30: {(z.geo >= .3).sum()}"); print(z.nlargest(5, "geo").drop(columns="tier").round(3).to_string(index=False))
