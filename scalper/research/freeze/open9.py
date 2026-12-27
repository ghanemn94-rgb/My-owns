"""Freeze 9: size rules on gold 1975-2000. python3 open9.py"""
import numpy as np, polars as pl
S = "/tmp/claude-0/s/079399616019/scratchpad/work/g3/old/"
def weights(C):
    U = V = 0.; q = 0; held = 0.; B, J = np.zeros(len(C)), np.zeros(len(C))
    for i in range(1, len(C)):
        x = C[i] - C[i - 1]; U += (max(x, 0) - U) / 14; V += (max(-x, 0) - V) / 14; r = 100 * U / (U + V) if U + V else 0
        if i < 260: continue
        w = min(1., .10 / (np.std(np.diff(np.log(C[i - 60:i + 1]))) * 252 ** .5))
        if abs(w - held) >= .1 or (w == 1 and held != 1): held = w
        m = C[i - 199:i + 1].mean(); q = 1 if q == 0 and r < 40 and C[i] > m else 0 if q == 1 and r > 50 else q; B[i] = held; J[i] = max(held, q)
    return B, J
def rep(n, w, C, D, a, b, cost=9e-4):
    """w[i] decided with row i, bought at row i+1, so it earns the move from row i+1 to row i+2"""
    R = np.r_[C[1:] / C[:-1] - 1, 0.]; p = np.r_[0., w[:-1]]; r = p * R - cost * np.abs(np.diff(np.r_[p[0], p])); k = (D >= np.datetime64(a)) & (D < np.datetime64(b)); k[-1] = False; r, h, p = r[k], R[k], p[k]
    Y = (D[k][-1] - D[k][0]).astype(int) / 365.25; f = len(r) / Y; sh = lambda z: z.mean() / z.std() * f ** .5; dd = lambda z: 100 * (np.cumprod(1 + z) / np.maximum.accumulate(np.cumprod(1 + z)) - 1).min(); be = np.cov(r, h)[0, 1] / h.var(ddof=1); al = r - be * h; cg = lambda z: 100 * (np.prod(1 + z) ** (1 / Y) - 1); c = p.mean() * h
    print(f"{n:16s} {a[:4]}-{b[:4]} {100*r.sum()/Y/365.25:+.4f} %/day, {cg(r):+.1f} %/yr | hold {100*h.sum()/Y/365.25:+.4f}, {cg(h):+.1f} | constant {p.mean():.2f}: {cg(c):+.1f} | Sharpe {sh(r):.2f} hold {sh(h):.2f} | fall {dd(r):.0f} hold {dd(h):.0f} constant {dd(c):.0f} | alpha {100*al.sum()/Y/365.25:+.4f} %/day t {al.mean()/al.std(ddof=1)*len(al)**.5:+.2f} | changes/yr {(np.abs(np.diff(p))>0).sum()/Y:.1f}")
for f in ("gold_daily_old", "gold_daily_frankfurt_check"):
    g = pl.read_parquet(S + f + ".parquet").sort("d"); g = g.filter(pl.col("d") < pl.date(2000, 9, 1)); D, C = g["d"].to_numpy().astype("datetime64[D]"), g["c"].to_numpy(); B, J = weights(C); print(f, len(C))
    for a, b in (("1975-01-01", "2000-09-01"), ("1975-01-01", "1983-01-01"), ("1983-01-01", "1992-01-01"), ("1992-01-01", "2000-09-01")):
        for n, w in (("B", B), ("J", J)): rep(n, w, C, D, a, b)
