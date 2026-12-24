"""SC6 v2 "cash follows the panic": K cash slots; every minute each FREE slot's bid is moved to the coins that are most volatile right now
(known at the previous close). At most K bids exist and each is fully backed by cash. Everything else as in liquidity.py. DESIGN YEARS ONLY."""
import sys, json, itertools, pathlib, numpy as np, pandas as pd, numba as nb; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from liquidity import load, ticksize, TIERS, ACCT, geo, dd; from concurrent.futures import ProcessPoolExecutor


@nb.njit(cache=True)
def sim(O, H, L, C, V, R, SG, SC, HI, tick, dfix, dvol, tpf, tpmin, hold, K, cm, ct, thru, brk, acct, minsc, trades):
    T, N = O.shape; q = np.zeros(N); ep = np.zeros(N); tg = np.zeros(N); et = np.zeros(N, np.int64); last = np.zeros(N); lb = np.zeros(N, np.int64); cash = 1.; n = 0; eq = np.empty(T); eq[0] = 1.; m = 0; pick = np.zeros(K, np.int64)
    for t in range(1, T):
        n0 = n                                                              # slots busy when this minute's bids are placed; cash freed this minute is not reused in it
        F = K - n0; got = 0
        if F > 0:
            for i in range(N):                                               # top-F free coins by score at the previous close
                s = SC[t - 1, i]
                if q[i] > 0 or not (s > minsc) or not (C[t - 1, i] > 0) or not (O[t, i] > 0) or not (R[t - 1, i] > 0) or C[t - 1, i] < HI[t - 1, i] * (1 - brk): continue
                j = got if got < F else F - 1
                if got == F and s <= SC[t - 1, pick[F - 1]]: continue
                while j > 0 and SC[t - 1, pick[j - 1]] < s: pick[j] = pick[j - 1]; j -= 1
                pick[j] = i
                if got < F: got += 1
        c0 = cash
        for i in range(N):
            if q[i] > 0:
                px = 0.; c = ct
                if O[t, i] > 0 and t - et[i] >= hold: px = O[t, i]
                elif H[t, i] >= max(tg[i] + .99 * tick[i], tg[i] * (1 + thru)): px = tg[i]; c = cm
                elif t - lb[i] > 720 or t == T - 1: px = last[i] * (.9 if t - lb[i] > 720 else 1.)
                if px > 0:
                    cash += q[i] * px * (1 - c)
                    if m < len(trades): trades[m, 0] = et[i]; trades[m, 1] = t; trades[m, 2] = i; trades[m, 3] = px / ep[i] - 1; trades[m, 4] = c == cm and px == tg[i]; trades[m, 5] = q[i] * ep[i]; trades[m, 6] = V[et[i], i]
                    m += 1; q[i] = 0.; n -= 1
        for a in range(got):
            i = pick[a]; d = dfix if dfix > 0 else dvol * SG[t - 1, i]
            if not d > .002: continue
            b = np.floor(R[t - 1, i] * (1 - d) / tick[i] + 1e-4) * tick[i]
            if b > 0 and b < C[t - 1, i] and L[t, i] <= min(b - .99 * tick[i], b * (1 - thru)):
                s = min(eq[t - 1] / K, c0, .1 * V[t, i] / acct)
                if s > 1e-6: q[i] = s * (1 - cm) / b; cash -= s; c0 -= s; ep[i] = b; et[i] = t; tg[i] = np.ceil(b * (1 + max(d * tpf, tpmin)) / tick[i] - 1e-4) * tick[i]; last[i] = b; lb[i] = t; n += 1
        E = cash
        for i in range(N):
            if q[i] > 0:
                if C[t, i] > 0: last[i] = C[t, i]; lb[i] = t
                E += q[i] * last[i]
        eq[t] = E
    return eq, m


def quarter_arrays(q, coins, delay=0):
    X = {c: load(c, q) for c in coins}; X = {c: x for c, x in X.items() if np.isfinite(x[:, 3]).sum() > 3000}; nm = list(X); st = lambda j: np.stack([X[c][:, j] for c in nm], 1); O, H, L, C = map(st, range(4)); V = np.nan_to_num(st(4)); pc = pd.DataFrame(C); lr = np.log(pc.ffill(limit=5)).diff()
    first = lambda c: c[:43200][np.isfinite(c[:43200])] if np.isfinite(c[:43200]).sum() > 1000 else c
    tick = np.array([ticksize(first(C[:, i])) for i in range(len(nm))]); HI = pd.DataFrame(H).rolling(1440, min_periods=60).max().to_numpy(); s30, s1d = lr.rolling(30, min_periods=20).std().to_numpy(), lr.rolling(1440, min_periods=600).std().to_numpy()
    rg = (np.log(pd.DataFrame(H).rolling(5, min_periods=1).max() / pd.DataFrame(L).rolling(5, min_periods=1).min())).to_numpy(); SC = {"vol30": s30, "range5": rg}; R = {"close": C, "mean15": pc.rolling(15, min_periods=8).mean().to_numpy()}; SG = s30
    if delay: sh = lambda a: np.vstack([np.full((delay, a.shape[1]), np.nan), a[:-delay]]); R = {k: sh(a) for k, a in R.items()}; SC = {k: sh(a) for k, a in SC.items()}; SG = sh(SG)
    return nm, O, H, L, C, V, R, SG, SC, HI, tick


CF = [(r, sc, d, tp, h, K) for r in ("close", "mean15") for sc in ("vol30", "range5") for d in ((.01, 0.), (.015, 0.), (.02, 0.), (.03, 0.), (.05, 0.), (0., 4.), (0., 6.), (0., 9.)) for tp in (.33, .67, 1.5) for h in (15, 60, 240) for K in (3, 6)]


def job(a):
    q, coins, cfs, tiers, thru, brk, delay, acct = a; nm, O, H, L, C, V, R, SG, SC, HI, tick = quarter_arrays(q, coins, delay); out = []
    for r, sc, d, tp, h, K in cfs:
        for cm, ct in tiers:
            tr = np.zeros((60000, 7)); eq, m = sim(O, H, L, C, V, R[r], SG, SC[sc], HI, tick, d[0], d[1], tp, 0., h, K, cm, ct, thru, brk, acct, 0., tr); e = np.r_[1., eq[1439::1440]]; e[-1] = eq[-1]; T = tr[:min(m, 60000)]; out.append((e[1:] / e[:-1] - 1, m, T[:, 3].sum(), T if len(cfs) < 30 else None))
    return q, nm, out


if __name__ == "__main__":
    U = json.load(open(HERE / "universe_liq.json")); QS = [q for q in U if q < "2021"]; tv = list(TIERS.values())
    z = lambda *x: np.array(x, float).reshape(-1, 1); one = np.ones((4, 1)); tr = np.zeros((9, 7)); C0 = z(10, 9.9, 9.95, 10.1); eq, m = sim(z(10, 10, 9.9, 9.95), z(10, 10, 9.95, 10.1), z(10, 9.8, 9.9, 9.95), C0, one * 1e12, C0, one, one, one, np.array([.001]), .01, 0., 1., 0., 99, 1, 0., 0., 0., .9, 5e4, 0., tr); assert m == 1 and abs(eq[-1] - 9.999 / 9.9) < 1e-9
    two = np.hstack([C0, C0]); f = lambda a: np.hstack([a, a]); eq, m = sim(f(z(10, 10, 9.9, 9.95)), f(z(10, 10, 9.95, 10.1)), f(z(10, 9.8, 9.9, 9.95)), two, f(one) * 1e12, two, f(one), np.hstack([one, 2 * one]), f(one), np.array([.001, .001]), .01, 0., 1., 0., 99, 1, 0., 0., 0., .9, 5e4, 0., tr); assert m == 1 and tr[0, 2] == 1   # one slot: only the higher-score coin gets a bid
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, [(q, U[q], CF, tv, .0005, .4, 0, ACCT) for q in QS]))
    days = pd.date_range("2018-04-01", "2020-12-31"); rows = []
    for k, (cf, tn) in enumerate(itertools.product(CF, TIERS)):
        r = pd.Series(np.concatenate([x[2][k][0] for x in R]), days); m = sum(x[2][k][1] for x in R); rows.append((tn, *cf, geo(r), geo(r["2018"]), geo(r["2019"]), geo(r["2020"]), dd(r), m / len(r), 1e4 * sum(x[2][k][2] for x in R) / max(m, 1)))
    Z = pd.DataFrame(rows, columns="tier ref score d tpf hold K geo y18 y19 y20 dd per_day gross_bp".split()); Z.to_csv(HERE / "panic_design.csv", index=False, float_format="%.4f"); pd.set_option("display.width", 220)
    for tn in TIERS: z = Z[Z.tier == tn]; print(f"\n{tn} | {len(z)} configs, {(z.geo > 0).mean():.0%} positive, >=0.30: {(z.geo >= .3).sum()}"); print(z.nlargest(8, "geo").drop(columns="tier").round(3).to_string(index=False))
