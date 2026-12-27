import sys, re; sys.path.insert(0,"/home/user/My-owns")
from scalper.paxg import core
SRC=open(core.__file__).read()
ns=core.__dict__
def minute(s,t,high,low,qv,tbq,fair,tick,last,sell=core.SELL,buy=core.BUY):
    S,B=core.quotes(fair,tick,sell,buy); rng=max(high-low,tick)
    if s.oz*last>1 and high>=S+tick-1e-9:
        P=max(S,low); x=min(s.oz,s.share*tbq*min(1.,(high-S)/rng)/P)
        if x>0: s.oz-=x; s.usd+=x*P*(1-s.fee); s.fills.append((t,"SELL",P,x)); return
    if s.usd>1 and low<=B-tick+1e-9:
        P=min(B,high); u=min(s.usd,s.share*(qv-tbq)*min(1.,(B-low)/rng))
        if u>0: s.usd-=u; s.oz+=u/P*(1-s.fee); s.fills.append((t,"BUY",P,u/P))
core.Account.minute=minute
"""Freeze 7: the one look at the sealed PAXG period. python3 open7.py dry (development data 2025-01..06 play the sealed part) | open.
data live outside the repo (S). the rule itself is scalper/paxg/core.py + backtest.py, unchanged."""
import sys, pickle, numpy as np, polars as pl
S = "/tmp/claude-0/s/079399616019/scratchpad/"; sys.path[:0] = ["/home/user/My-owns", S + "lib", S + "work/g2/anchor", S + "work/g2/engine"]
from scalper.paxg.backtest import *
from scalper.paxg.core import gold_open
dry = False; A, D_ = S + "work/g2/anchor/", S + "gold_dev/"; T0 = "2025-01-01" if dry else "2025-07-01"; TA = "2025-07-01" if dry else "2026-11-14"; END = "2025-07-01" if dry else "2026-12-27"
cut = lambda f, a=None, b=None: f.filter(pl.lit(True) & (pl.col("t") >= int(np.datetime64(a, "ms").astype(int)) if a else pl.lit(True)) & (pl.col("t") < int(np.datetime64(b, "ms").astype(int)) if b else pl.lit(True)))
PC = ["t", "o", "h", "l", "c", "qv", "tbq", "n"]; GC = ["t", "o", "h", "l", "c"]; flt = lambda f, c: f.select([pl.col("t").cast(pl.Int64)] + [pl.col(k).cast(pl.Float64) for k in c if k != "t"])
P = flt(pl.read_parquet(D_ + "paxg1m.parquet"), PC); G = flt(pl.read_parquet(D_ + "xau1m.parquet"), GC); K = flt(pl.read_parquet(A + "dl/okx_xau_swap_dev.parquet"), GC)
def by_clock(f): t = f["t"].to_numpy(); h, i = np.unique(t // 900000, return_inverse=True); return f.filter(pl.Series(np.array([gold_open(int(x) * 900000) for x in h])[i]))
if not dry:
    import sealed_gold as sg
    P = pl.concat([P, flt(pl.read_parquet(S + "gold_sealed/PAXGUSDT_spot1m.parquet"), PC)]); G = pl.concat([G, flt(sg.hist(), GC)]); K = pl.concat([K, flt(sg.okx(frozen=False), GC)])
P, G, K = (f.unique("t", keep="first").sort("t") for f in (P, G, K)); KF = by_clock(K)
print("rows", P.height, G.height, K.height, KF.height, "last", [str(np.datetime64(f["t"][-1], "ms")) for f in (P, G, K)])
OUT = {}
def show(lab, x, a=T0, b=None): print(line(lab, stats(x, a, b)), flush=True)
gA = grid(cut(P, b=TA), G); FA = fair_values(gA); gK = grid(cut(P, "2025-04-09", END), KF); FK = fair_values(gK)
for lag in (1,2,5):
    for lab,k in (("central",CENTRAL),("harsh",HARSH)): show(f"FIXED FILLS 60/0 {lab} lag {lag}", run(P,G,T0,g=gA,F=FA,lag=lag,**k))
for a,b in (("2020-09-01","2023-01-01"),("2023-01-01","2025-07-01")):
    show(f"FIXED FILLS dev {a[:4]}", run(P,G,a,g=gA,F=FA,**CENTRAL),a,b)
