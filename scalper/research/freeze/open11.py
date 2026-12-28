"""Freeze 11, the single look: the far sell order of PAXG on Kraken (rule11.py) on Kraken prints of 2019-11-01..2024-06-30.
python3 open11.py <from> <to> <work folder> "<glob PAXGETH npy>" "<glob PAXGUSD npy>"    'to' is not included; an interrupted download goes on where it stopped"""
import sys, glob, os, numpy as np, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rule11 as rule
D = lambda s: dt.datetime.fromisoformat(s + "T00:00:00+00:00").timestamp()
a, b, W, gx, gu = D(sys.argv[1]), D(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]; os.makedirs(W, exist_ok=True)
load = lambda g: np.concatenate([np.load(f) for f in sorted(glob.glob(g))]); cut = lambda x: x[(x[:, 0] >= a) & (x[:, 0] < b)]
X, U = cut(load(gx)), cut(load(gu)); f = W + "/bars.npy"
if not os.path.exists(f):
    M = []; y, m = map(int, sys.argv[1].split("-")[:2])
    while D(f"{y}-{m:02d}-01") < b: M.append(f"{y}-{m:02d}"); y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    np.save(f, rule.binance_bars("ETHUSDT", M))
B = np.load(f); G = np.flatnonzero(np.diff(B[:, 0]) > 60.)
for n, x in (("PAXGETH", X), ("PAXGUSD", U)): i = np.unique(x[:, 5]); print(n, "prints", len(i), "double rows", len(x) - len(i), "holes in the trade ids", int((np.diff(i) != 1).sum()))
dm = np.floor(B[:, 0] / 86400); d = np.unique(dm); e0, e1 = np.searchsorted(dm, d), np.searchsorted(dm, d, "right"); wild = np.array([B[p:q, 1].max() / B[p:q, 2].min() for p, q in zip(e0, e1)]) > 1.25
w = rule.windows(X, U, B) + [[B[g, 0] - 135., B[g + 1, 0] + 700.] for g in G] + [[x * 86400., (x + 1) * 86400. + 700.] for x in d[wild]]; m = []   # sweeps, holes of the coarse price, days on which ETH moved more than 25 %
for p, q in sorted(w):
    if m and p <= m[-1][1]: m[-1][1] = max(q, m[-1][1])
    else: m.append([p, q])
w = m; print("holes in the bars", len(G), "wild ETH days", int(wild.sum()), "windows", len(w), "hours %.0f" % (sum(q - p for p, q in w) / 3600), flush=True); E = []
for k, (p, q) in enumerate(w):
    f = W + f"/eth_{p:.0f}_{q:.0f}.npy"
    if not os.path.exists(f): z = rule.fetch("ETHUSD", p, q, pause=1.1); np.save(f + ".part.npy", z); os.rename(f + ".part.npy", f)
    E.append(np.load(f))
    if k % 200 == 199: print(k + 1, "windows here", flush=True)
H = np.concatenate(E); P = {"PAXGETH": X, "PAXGUSD": U, "ETHUSD": H}
# ---- could the rule be tested at all? ----
u = np.sort(U[:, 0]); year = lambda t: np.asarray(t, "datetime64[s]").astype("datetime64[Y]").astype(str); g = np.arange(a, b, 600.); fresh = g - u[np.maximum(np.searchsorted(u, g) - 1, 0)] <= rule.AGE_PAXG
s_ = np.sort(H[H[:, 3] < 0, 0]); T_ = np.array([p + 134. for p, q in w]); eth = T_ - s_[np.maximum(np.searchsorted(s_, T_) - 1, 0)] <= rule.AGE_COIN
for y in np.unique(year(g.astype(int))): k = year(g.astype(int)) == y; j = year(T_.astype(int)) == y; print(y, "time with a fresh PAXGUSD price %.2f" % fresh[k].mean(), "windows with a fresh ETHUSD price %.2f" % eth[j].mean(), "PAXGUSD prints a day %.0f" % ((year(u.astype(int)) == y).sum() / (k.sum() / 144)))
# ---- results ----
PARTS = (("2019-11..2020-12", "2019-11-01", "2021-01-01"), ("2021-22", "2021-01-01", "2023-01-01"), ("2023-01..2024-06", "2023-01-01", "2024-07-01"))
def show(tag, A, case, fees, **k):
    r = rule.run(P, a, b, A, case, fees, **k); s = rule.summary(r); v = r["extra_pct"]; dd = r["days"]
    print(f"{tag:22s}{int(A):6d} {case:8s}{fees:7s}{s['pct_day']:+.4f} %/day {s['usd_day']:+.2f} USD/day fills {s['fills']} on {(v != 0).sum()} days t {s['t_day']:.1f}/{s['t_week']:.1f} worst day {v.min():.2f} without best 3 {s['without_best3']:+.4f} missing {s['missing']} late {len(r['late'])} slow coin sales {sum(z['coin_s'] > 599.9 for z in r['fills'])}")
    for n, p, q in PARTS:
        c = (dd >= np.datetime64(p)) & (dd < np.datetime64(q))
        if c.sum() > 20: z = v[c]; x = z[:len(z) // 7 * 7].reshape(-1, 7).sum(1); print(f"      {n:18s}{z.mean():+.4f} %/day fills {sum(p <= str(np.datetime64(int(y['time']), 's')) < q for y in r['fills'])} t by week {x.mean() / x.std(ddof=1) * len(x) ** .5 if x.std() else 0:.1f} worst day {z.min():.2f}")
    return r
R = {}
for A in (1000., 2000., 5000., 10000.):
    for case, fees in (("careful", "volume"), ("careful", "flat"), ("central", "volume"), ("central", "flat")): R[f"{int(A)}_{case}_{fees}"] = show("MAIN" if A == 1000. and case == "careful" else "side: size or case", A, case, fees)
for t, k in (("side: PAXGETH only", dict(markets={"PAXGETH": 1e9})), ("side: PAXGUSD only", dict(markets={"PAXGUSD": 1e9})), ("side: 10 s, 10 %", dict(delay=10., share=.10)), ("side: 30 s, 5 %", dict(delay=30., share=.05))):
    for fees in ("volume", "flat"): show(t, 1000., "careful", fees, **k)
ok = True
for fees in ("volume", "flat"):
    r = R[f"1000_careful_{fees}"]; s = rule.summary(r); c = dict(mean=s["pct_day"] > 0, t_week=s["t_week"] >= 2, no_best3=s["without_best3"] > 0, worst=s["worst_day"] > -5, complete=s["missing"] == 0); ok &= all(c.values()); print("VERDICT", fees, c)
print("PASS" if ok else "FAIL", "| reached .3 %/day:", bool(rule.summary(R["1000_careful_volume"])["pct_day"] >= .3)); np.save(W + "/fills.npy", {k: (r["fills"], r["days"], r["extra_pct"]) for k, r in R.items()}, allow_pickle=True)
