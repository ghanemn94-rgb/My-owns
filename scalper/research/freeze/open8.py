"""Freeze 8: the other PAXG rules that round 1 had fixed before the sealed period was opened. python3 open8.py dev | open
J size by volatility + full size in a pullback; B size by volatility only; W out on Sunday evening when PAXG is dear; F out for 23 h after a negative first hour of a Fed statement; P 15-minute premium rule with market orders."""
import sys, math, numpy as np, polars as pl, datetime as dt
from zoneinfo import ZoneInfo
S = "/tmp/claude-0/s/079399616019/scratchpad/"; sys.path[:0] = ["/home/user/My-owns", S + "lib", S + "work/g2/anchor", S + "work/g/model", "/home/user/My-owns/scalper/research/us3"]
NY = ZoneInfo("America/New_York"); MIN, DAY = 60000, 86400000; dev = sys.argv[1] == "dev"; T0, T1 = ("2020-09-01", "2025-07-01") if dev else ("2025-07-01", "2026-11-14")
P = pl.read_parquet(S + "gold_dev/paxg1m.parquet").select("t", "o", "c", "n").cast({"n": pl.Int64}); G = pl.read_parquet(S + "gold_dev/xau1m.parquet").select("t", "c")
if not dev:
    import sealed_gold as sg
    P = pl.concat([P, pl.read_parquet(S + "gold_sealed/PAXGUSDT_spot1m.parquet").select("t", "o", "c", "n")]); G = pl.concat([G, sg.hist().select("t", "c")])
P = P.filter(pl.col("n") > 0).unique("t").sort("t"); G = G.unique("t").sort("t"); pt, po, pc, gt, gc = P["t"].to_numpy(), P["o"].to_numpy(), P["c"].to_numpy(), G["t"].to_numpy(), G["c"].to_numpy()
utc = lambda d, h, m=0: int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=NY).timestamp() * 1000)
last = lambda t, a, v: v[np.searchsorted(a, t - MIN, "right") - 1]                      # last close known at time t
def fill(t): i = int(np.searchsorted(pt, t + MIN)); return (int(pt[i]), float(po[i])) if i < len(pt) else (None, None)   # first PAXG trade at least one minute later
day0, day1 = dt.date.fromisoformat(T0), dt.date.fromisoformat(T1); ends = np.arange(utc_ := int(np.datetime64(T0, "ms").astype(int)), int(np.datetime64(T1, "ms").astype(int)) + 1, DAY)
def daily(path, cost):
    """path = [(time, price, new weight)] sorted; weight before the first change = 1 (or path[0] at the start). returns daily r and hold, marked at UTC midnight"""
    ev = [(t, p, w, 1) for t, p, w in path if ends[0] <= t < ends[-1]] + [(int(e), float(last(int(e), pt, pc)), None, 0) for e in ends]; w = next((w for t, p, w in reversed(path) if t < ends[0]), 1.); ev.sort(key=lambda x: (x[0], x[3])); R, H = [], []; px = None; v = 1.; h0 = None
    for t, p, nw, _ in ev:
        if px: v *= 1 + w * (p / px - 1)
        px = p
        if nw is not None: v *= 1 - abs(nw - w) * cost; w = nw
        else:
            if h0: R.append(v - 1); H.append(p / h0 - 1)
            h0 = p; v = 1.
    return np.array(R), np.array(H)
def size_paths():
    k = np.searchsorted(gt, gt[0]); days = []; C = []; d = dt.date(2009, 3, 16); end = day1
    while d <= end:
        if d.weekday() < 5:
            a, b = np.searchsorted(gt, [utc(d - dt.timedelta(1), 18), utc(d, 17)])
            if b - a >= 30: days.append(d); C.append(float(gc[b - 1]))
        d += dt.timedelta(1)
    U = V = 0.; q = 0; held = 0.; J, B = [], []
    for i in range(1, len(C)):
        x = C[i] - C[i - 1]; U += (max(x, 0) - U) / 14; V += (max(-x, 0) - V) / 14; r = 100 * U / (U + V) if U + V else 0
        if i < 260: continue
        sd = np.std(np.diff(np.log(C[i - 60:i + 1]))) * 252 ** .5; w = min(1., .10 / sd)
        if abs(w - held) >= .1 or (w == 1 and held != 1): held = w
        m = np.mean(C[i - 199:i + 1])
        if q == 0 and r < 40 and C[i] > m: q = 1
        elif q == 1 and r > 50: q = 0
        t, p = fill(utc(days[i], 17)) if days[i] >= dt.date(2020, 8, 31) else (None, None)
        if t: B.append((t, p, held)); J.append((t, p, max(held, float(q))))
    f = lambda z: [a for i, a in enumerate(z) if i == 0 or a[2] != z[i - 1][2]]; return f(J), f(B)
def weekend(th=30):
    prem = {}; d = dt.date(2020, 8, 31); out = []
    while d < day1:
        if d.weekday() < 5: prem[d] = np.median([1e4 * math.log(last(utc(d, h), pt, pc) / last(utc(d, h), gt, gc)) for h in (4, 8, 10, 12, 14, 16)])
        if d.weekday() == 4 and len(prem) >= 10:
            s = d + dt.timedelta(2); m = d + dt.timedelta(3); base = np.median(list(prem.values())[-10:]); x = 1e4 * math.log(last(utc(s, 17, 55), pt, pc) / last(utc(d, 16, 55), gt, gc)) - base
            if x > th and m < day1: out.append((utc(s, 17, 55), utc(m, 3)))
        d += dt.timedelta(1)
    return out
NEW = [dt.date.fromisoformat(x) for x in ("2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10", "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28")]
def fed():
    import fomc as F; D = [dt.date.fromisoformat(str(np.datetime64(x, "D"))) for x in F.D]; D = [d for d in D if dt.date(2020, 9, 1) < d < dt.date(2025, 7, 1)] + NEW; out = []
    for d in D:
        if d >= day1: continue
        t = utc(d, 14)
        if last(t + 60 * MIN, gt, gc) < last(t - 5 * MIN, gt, gc): out.append((t + 60 * MIN, t + 1440 * MIN))
    return out
def flat(iv):
    z = []; e = -1
    for a, b in sorted(iv):
        a = max(a, e)
        if b <= a: continue
        e = b; x, y = fill(a), fill(b)
        if x[0] and y[0]: z += [(*x, 0.), (*y, 1.)]
    return z
def rep(n, r, h):
    e = r - h; b = np.cov(r, h)[0, 1] / h.var(ddof=1); al = r - b * h; dd = lambda z: 100 * (np.cumprod(1 + z) / np.maximum.accumulate(np.cumprod(1 + z)) - 1).min(); sh = lambda z: z.mean() / z.std() * 365 ** .5; t = lambda z: z.mean() / z.std() * len(z) ** .5
    print(f"{n:22s} {100*r.mean():+.4f} %/day (hold {100*h.mean():+.4f}) Sharpe {sh(r):.2f} ({sh(h):.2f}) fall {dd(r):.1f} ({dd(h):.1f}) | extra {100*e.mean():+.4f} t {t(e):+.1f} | beta {b:.2f} alpha {100*al.mean():+.4f} t {t(al):+.1f} | total {100*(np.prod(1+r)-1):+.0f} ({100*(np.prod(1+h)-1):+.0f}) %", flush=True)
J, B = size_paths(); W, F_ = weekend(), fed(); inn = lambda z: [x for x in z if ends[0] <= x[0] < ends[-1]]; print("weight changes", len(inn(J)), len(inn(B)), "weekend events", len(inn(W)), "Fed events", len(inn(F_)))
for c in (9e-4, 15e-4):
    print("cost", c)
    for n, p in (("J", J), ("B", B), ("W", flat(W)), ("F", flat(F_)), ("W+F", flat(W + F_))): rep(n, *daily(p, c))
g = lambda iv: [round(-1e4 * math.log(fill(b)[1] / fill(a)[1]), 0) for a, b in inn(iv)]; print("gain of being out, bp gross: W", g(W), "mean", np.mean(g(W)).round(1), "| F", g(F_), "mean", np.mean(g(F_)).round(1))
import final_rule as fr, tempfile, os
with tempfile.TemporaryDirectory() as z:
    P.write_parquet(z + "/p.parquet"); G.write_parquet(z + "/x.parquet")
    for c in (9e-4, 15e-4): d, r, h, tr, w = fr.series(((0, 40), (10, 40), (20, 40), (0, 50), (0, 60), (10, 50), (20, 60), (30, 30)), c, "2020-10-01" if dev else T0, paxg=z + "/p.parquet", xau=z + "/x.parquet"); k = d < np.datetime64(T1); rep(f"P cost {c*1e4:.0f} trips {tr:.0f}", r[k], h[k])
