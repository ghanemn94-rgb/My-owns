"""Limit-order scalping, DESIGN YEARS ONLY (2018Q2-2020Q4). Never loads 2021+.
A bid rests d% below a reference known at the previous close; it fills only if the minute's low trades THROUGH it. Exit: limit at +tp (from the
next minute, traded through) or market at the open after `hold` minutes. funded=1: every resting bid is backed by cash (one equal slot per coin).
funded=0: 3 slots go to whichever bids fill first. That needs more resting orders than cash, so it is an UPPER BOUND, not tradable on spot.
GATE (set before running): open 2021+ only if a FUNDED config nets >= 0.30%/day at maker 0 / taker 0.03%, is positive in each year,
and its grid neighbours average >= 0.20%/day.
FILL MODEL v2: the first run (maker_design_naive_fills.csv) let resting orders fill at the minute's open when that was better than their own limit,
and treated bids above the market as fee-free. Now: post-only (a bid at/above the last close is rejected), fills at the order's own tick-rounded
price, only when price trades at least one tick AND `thru` beyond it, and at most 10% of that minute's volume on a $50k account."""
import sys, json, itertools, pathlib, numpy as np, pandas as pd, numba as nb; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from data1m import load_quarter; from concurrent.futures import ProcessPoolExecutor
QS = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01", freq="QS")]; assert max(QS) < "2021"
D, TP, HOLD, REF = (.003, .005, .01, .02, .03, .05, .08), (.003, .005, .01, .02, .03, .05), (15, 60, 240), ("close", "mean60")
TH = float(sys.argv[1]) if len(sys.argv) > 1 else .0002
TIERS = {"brief .20/.20": (.002, .002), "standard .10/.12": (.001, .0012), "zero-fee 0/.03": (0., .0003)}
CF = [(r, d, tp, h, f) for r in REF for d in D for tp in TP for h in HOLD for f in (1, 0)]


@nb.njit(cache=True)
def run(O, H, L, C, V, R, tick, d, tp, hold, K, cm, ct, thru, usd):
    T, N = O.shape; q = np.zeros(N); tg = np.zeros(N); ep = np.zeros(N); et = np.zeros(N, np.int64); last = np.zeros(N); lb = np.zeros(N, np.int64)
    cash = 1.; n = 0; eq = np.empty(T); eq[0] = 1.; nt = 0; g = 0.
    for t in range(1, T):
        for i in range(N):
            if q[i] > 0 and t > et[i]:
                px = 0.; c = ct
                if O[t, i] > 0 and t - et[i] >= hold: px = O[t, i]
                elif H[t, i] >= max(tg[i] + .99 * tick[i], tg[i] * (1 + thru)): px = tg[i]; c = cm
                elif t - lb[i] > 720: px = .9 * last[i]
                if px > 0: cash += q[i] * px * (1 - c); g += px / ep[i] - 1; nt += 1; q[i] = 0.; n -= 1
        for i in range(N):
            if n < K and q[i] == 0 and R[t - 1, i] > 0 and O[t, i] > 0:
                b = np.floor(R[t - 1, i] * (1 - d) / tick[i] + 1e-4) * tick[i]
                if C[t - 1, i] > 0 and b < C[t - 1, i] and b > 0 and L[t, i] <= min(b - .99 * tick[i], b * (1 - thru)):
                    px = b; s = min(eq[t - 1] / K, cash, .1 * V[t, i] / usd)
                    if s > 0: q[i] = s * (1 - cm) / px; cash -= s; ep[i] = px; tg[i] = np.ceil(px * (1 + tp) / tick[i] - 1e-4) * tick[i]; et[i] = t; last[i] = px; lb[i] = t; n += 1
        E = cash
        for i in range(N):
            if C[t, i] > 0: last[i] = C[t, i]; lb[i] = t
            if q[i] > 0: E += q[i] * last[i]
        eq[t] = E
    for i in range(N):
        if q[i] > 0: cash += q[i] * last[i] * (1 - ct); g += last[i] / ep[i] - 1; nt += 1
    eq[T - 1] = cash; return eq, nt, g


def ticksize(c):
    c = c[np.isfinite(c)]; m = np.median(c)                          # smallest decimal step that reproduces the quoted prices
    for k in range(0, 9):
        if np.mean(np.abs(c * 10**k - np.round(c * 10**k)) < 2e-7 * m * 10**k + 1e-9) > .97: return 10.0**-k
    return 1e-8


def job(q):
    X, ix = load_quarter(q); st = lambda j: np.stack([X[n][:, j].astype(np.float64) for n in X], 1); O, H, L, C, V = map(st, range(5)); V = np.nan_to_num(V); N = O.shape[1]; tick = np.array([ticksize(C[:, i]) for i in range(N)])
    Rf = {"close": C, "mean60": pd.DataFrame(C).rolling(60, min_periods=30).mean().to_numpy()}; day = np.r_[np.arange(1439, len(O), 1440)]; out = []
    for r, d, tp, h, f in CF:
        for cm, ct in TIERS.values():
            eq, nt, g = run(O, H, L, C, V, Rf[r], tick, d, tp, h, N if f else 3, cm, ct, TH, 50000.); e = eq[day]; out.append((np.diff(np.log(np.maximum(np.r_[1., e], 1e-12))), nt, g))
    return out


if __name__ == "__main__":
    # accounting check: bid 9.9 fills on a low of 9.8, sells at +1% two minutes later; touching the bid is not a fill
    a = lambda *x: np.array(x, float).reshape(-1, 1); C0 = a(10, 9.9, 9.95, 10.1); V0 = a(*[1e9] * 4); tk = np.array([.001]); go = lambda O, H, L, C, V=V0: run(O, H, L, C, V[:len(O)], C, tk, .01, .01, 99, 1, 0., 0., 0., 5e4)
    eq, nt, g = go(a(10, 10, 9.9, 9.95), a(10, 10, 9.95, 10.1), a(10, 9.8, 9.9, 9.95), C0); assert nt == 1 and abs(eq[-1] - 9.999 / 9.9) < 1e-9     # own price in, own price out
    eq, nt, g = go(a(10, 10), a(10, 10), a(10, 9.9), a(10, 10)); assert nt == 0                                                                       # touch is not a fill
    eq, nt, g = go(a(10, 9.5), a(10, 9.6), a(10, 9.4), a(10, 9.5)); assert nt == 1 and abs(eq[-1] - 9.5 / 9.9) < 1e-9                                 # gap down: filled at own (worse) price
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, QS))
    yr = np.concatenate([[int(q[:4])] * len(R[i][0][0]) for i, q in enumerate(QS)]); rows = []
    for k, (cf, tier) in enumerate(itertools.product(CF, TIERS)):
        r = np.concatenate([x[k][0] for x in R]); nt = sum(x[k][1] for x in R); g = sum(x[k][2] for x in R); e = np.exp(np.cumsum(r)); geo = lambda v: 100 * (np.exp(v.mean()) - 1)
        rows.append((*cf, tier, geo(r), *(geo(r[yr == y]) for y in (2018, 2019, 2020)), 100 * (e / np.maximum.accumulate(np.maximum(e, 1)) - 1).min(), nt / len(r), 1e4 * g / max(nt, 1)))
    Z = pd.DataFrame(rows, columns="ref d tp hold funded tier geo y18 y19 y20 dd per_day gross_bp".split()); Z.round(4).to_csv(pathlib.Path(__file__).parent / f"maker_design_thru{1e4 * TH:g}bp.csv", index=False); pd.set_option("display.width", 220)
    for f in (1, 0):
        for t in TIERS: z = Z[(Z.funded == f) & (Z.tier == t)]; print(f"\nfunded={f} | maker/taker {t} | configs {len(z)} | positive {(z.geo > 0).mean():.0%} | reaching 0.30: {(z.geo >= .3).sum()}"); print(z.nlargest(4, "geo").drop(columns=["funded", "tier"]).round(3).to_string(index=False))
    z = Z[(Z.tp == .003) & (Z.tier == "zero-fee 0/.03") & (Z.funded == 1)]; print("\nliteral +0.3% target, funded, zero fee:"); print(z.nlargest(4, "geo").drop(columns=["funded", "tier"]).round(3).to_string(index=False))
