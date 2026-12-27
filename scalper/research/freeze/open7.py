"""Freeze 7: the one look at the sealed PAXG period. python3 open7.py dry (development data 2025-01..06 play the sealed part) | open.
data live outside the repo (S). the rule itself is scalper/paxg/core.py + backtest.py, unchanged."""
import sys, pickle, numpy as np, polars as pl
S = "/tmp/claude-0/s/079399616019/scratchpad/"; sys.path[:0] = ["/home/user/My-owns", S + "lib", S + "work/g2/anchor", S + "work/g2/engine"]
from scalper.paxg.backtest import *
from scalper.paxg.core import gold_open
dry = sys.argv[1] == "dry"; A, D_ = S + "work/g2/anchor/", S + "gold_dev/"; T0 = "2025-01-01" if dry else "2025-07-01"; TA = "2025-07-01" if dry else "2026-11-14"; END = "2025-07-01" if dry else "2026-12-27"
cut = lambda f, a=None, b=None: f.filter(pl.lit(True) & (pl.col("t") >= int(np.datetime64(a, "ms").astype(int)) if a else pl.lit(True)) & (pl.col("t") < int(np.datetime64(b, "ms").astype(int)) if b else pl.lit(True)))
PC = ["t", "o", "h", "l", "c", "qv", "tbq", "n"]; GC = ["t", "o", "h", "l", "c"]; flt = lambda f, c: f.select([pl.col("t").cast(pl.Int64)] + [pl.col(k).cast(pl.Float64) for k in c if k != "t"])
P = flt(pl.read_parquet(D_ + "paxg1m.parquet"), PC); G = flt(pl.read_parquet(D_ + "xau1m.parquet"), GC); K = flt(pl.read_parquet(A + "dl/okx_xau_swap_dev.parquet"), GC)
def by_clock(f): t = f["t"].to_numpy(); h, i = np.unique(t // 900000, return_inverse=True); return f.filter(pl.Series(np.array([gold_open(int(x) * 900000) for x in h])[i]))
if not dry:
    import sealed_gold as sg
    P = pl.concat([P, flt(pl.read_parquet(S + "gold_sealed/PAXGUSDT_spot1m.parquet"), PC)]); G = pl.concat([G, flt(sg.hist(), GC)]); K = pl.concat([K, flt(sg.okx(frozen=False), GC)])
P, G, K = (f.unique("t", keep="first").sort("t") for f in (P, G, K)); KF = by_clock(K)
print("rows", P.height, G.height, K.height, KF.height, "last", [str(np.datetime64(f["t"][-1], "ms")) for f in (P, G, K)])
# 1. clock of the gold file against the OKX perpetual, every week: best shift of minute returns within +-90 minutes (0 expected)
j = G.select("t", pl.col("c").alias("g")).join(K.select("t", pl.col("c").alias("k")), on="t").filter(pl.col("t") >= int(np.datetime64("2025-04-14" if dry else T0, "ms").astype(int))); t = j["t"].to_numpy(); w = (t // DAY - 3) // 7; best = {}
for z in np.unique(w):
    q = w == z
    if q.sum() < 3000: continue
    n = int((t[q][-1] - t[q][0]) // MIN) + 1; x = np.full(n, np.nan); y = x.copy(); i = (t[q] - t[q][0]) // MIN; x[i] = np.log(j["g"].to_numpy()[q]); y[i] = np.log(j["k"].to_numpy()[q]); x, y = np.diff(x), np.diff(y); c = {}
    for s in [0, 1, -1, 2, -2, 60, -60, 59, 61, -59, -61]:
        a, b = (x[s:], y[:len(y) - s]) if s >= 0 else (x[:s], y[-s:]); m = np.isfinite(a) & np.isfinite(b); c[s] = np.corrcoef(a[m], b[m])[0, 1]
    b = max(c, key=c.get); best[b] = best.get(b, 0) + 1
print("CLOCK best shift (minutes) -> number of weeks", best)
OUT = {}
def show(lab, x, a=T0, b=None): print(line(lab, stats(x, a, b)), flush=True)
gA = grid(cut(P, b=TA), G); FA = fair_values(gA); gK = grid(cut(P, "2025-04-09", END), KF); FK = fair_values(gK)
q = lambda a: (a[a == a][:1], a[a == a][-1:])
print("\nA. PRIMARY: gold = XAUUSD minute file,", T0, "to", TA)
for lab, k in (("60/0 central 10k", CENTRAL), ("60/0 harsh 10k", HARSH)):
    x = OUT[lab] = run(P, G, T0, g=gA, F=FA, **k); show(lab, x)
    e = np.log1p(x["r"]) - np.log1p(x["hold"]); h = len(e) // 2; print("   first / second half extra %/day", (100 * e[:h].mean()).round(3), (100 * e[h:].mean()).round(3), "| without best 1 % of days", (100 * np.sort(e)[:-max(1, len(e) // 100)].mean()).round(3), "| without best 5 %", (100 * np.sort(e)[:-(len(e) // 20)].mean()).round(3))
    m = x["days"].astype("datetime64[M]"); print("   month: strategy / hold %", {str(u): (float((100 * (np.prod(1 + x["r"][m == u]) - 1)).round(1)), float((100 * (np.prod(1 + x["hold"][m == u]) - 1)).round(1))) for u in np.unique(m)})
    rng = np.random.default_rng(1); bs = [np.concatenate([e[i:i + 20] for i in rng.integers(0, max(1, len(e) - 20), len(e) // 20)]).mean() * 100 for _ in range(4000)]; print("   95 % block bootstrap of the extra", np.percentile(bs, [2.5, 97.5]).round(3), "P(<=0)", np.mean(np.array(bs) <= 0).round(4), "invested", round(x["invested"], 2), "fills", len(x["fills"]))
print("\nB. gold = OKX XAU perpetual, frozen while gold is closed")
for lab, k in (("60/0 central 10k okx", CENTRAL), ("60/0 harsh 10k okx", HARSH)):
    x = OUT[lab] = run(P, KF, "2025-05-01" if dry else T0, g=gK, F=FK, **k); show(lab + " same days as A", x, None, TA); show(lab + " all", x)
    if not dry: show(lab + " after A", x, TA)
print("\nC. secondary, for information")
for lab, k in (("45/0 central 10k", dict(sell=45, **CENTRAL)), ("45/0 harsh 10k", dict(sell=45, **HARSH)), ("80/0 central 10k", dict(sell=80, **CENTRAL)), ("80/0 harsh 10k", dict(sell=80, **HARSH)), ("40/-20 central 10k", dict(sell=40, buy=-20, **CENTRAL)), ("40/-20 harsh 10k", dict(sell=40, buy=-20, **HARSH))): OUT[lab] = run(P, G, T0, g=gA, F=FA, **k); show(lab, OUT[lab])
for z in (1e3, 5e3, 2e4, 5e4, 1e5): lab = f"60/0 central {z/1e3:.0f}k"; OUT[lab] = run(P, G, T0, g=gA, F=FA, size=z, **CENTRAL); show(lab, OUT[lab])
gW = grid(cut(P, "2025-04-09", END), K); FW = fair_values(gW); OUT["okx247"] = run(P, K, "2025-05-01" if dry else T0, g=gW, F=FW, **CENTRAL); show("60/0 central, okx live at weekends", OUT["okx247"])
for l in (1, 5, 10): OUT[f"lag{l}"] = run(P, G, T0, g=gA, F=FA, lag=l, **CENTRAL); show(f"60/0 central, lag {l}", OUT[f"lag{l}"])
print("\nD. adaptive levels (rule A) against 60/0 in the engine it was built with, all-in fills")
import final as fa
from eng import E as Eng, BASE as EB, HARSH as EH
s = Eng(p=cut(P, b=TA), x=cut(G, b=TA))
for n, F in (("base", EB), ("harsh", EH)):
    d, R, H, s = fa.series(F, s=s); r60 = s.go(a=60, b=0, F=F); k = d >= np.datetime64(T0); e = np.log1p(R[k]) - np.log1p(r60[k]); f = lambda r: 100 * (np.log1p(r[k]) - np.log1p(H[k])).mean()
    print(f"{n}: rule A {100*R[k].mean():+.3f} extra {f(R):+.3f} | 60/0 {100*r60[k].mean():+.3f} extra {f(r60):+.3f} | paired {100*e.mean():+.3f} t {e.mean()/e.std()*k.sum()**.5:+.1f}"); OUT["A_" + n] = dict(days=d[k], r=R[k], hold=H[k], r60=r60[k])
pickle.dump(OUT, open(S + f"work/g2/open7_{'dry' if dry else 'sealed'}.pkl", "wb"))
