"""Integrity tests: no look-ahead, no leverage, books that rebuild from the fill log, and sensitivity to execution timing."""
import sys, numpy as np, pandas as pd
import engine_stocks as ES, engine_crypto as EC
from metrics import *
def truncation(mk, run, p, start, cuts, end):
    full = run(mk(None), start, end, p, detail=True); bad = 0
    for c in cuts:
        d = mk(pd.Timestamp(c)); part = run(d, start, c, p, detail=True); a, b = full["nav"].loc[:c], part["nav"]
        m = np.abs(a.reindex(b.index) / b - 1).max(); f1, f2 = full["fills"], part["fills"]; f1 = f1[f1.date <= c]
        same = len(f1) == len(f2) and (f1.sym.values == f2.sym.values).all() and np.allclose(f1.usd.values, f2.usd.values, rtol=1e-9); bad += (m > 1e-9) or not same
        print(f"   cut {c}: max NAV diff {m:.1e}, identical fills: {same} ({len(f2)})")
    print("   =>", "PASS" if not bad else "FAIL"); return full
def replay(r, names, idx, O, C, fee, extra=None):
    """independent book: start from cash, apply only the logged fills at the logged day's open, re-mark at close"""
    pos, cash, dev = {}, 25000., 0.; F = {d: g for d, g in r["fills"].groupby("date")}; col = {n: j for j, n in enumerate(names)}; mincash = 1e9
    last = {}
    for d in r["nav"].index[1:]:
        t = idx.get_loc(d)
        if d in F:
            for s, side, v in F[d][["sym", "side", "usd"]].itertuples(index=False):
                px = (extra[0][t] if s == "SPSK" else O[t, col[s]]); px = px if px > 0 else last[s]
                if side == "buy": pos[s] = pos.get(s, 0) + v / px; cash -= v * (1 + fee)
                else: pos[s] -= v / px; cash += v * (1 - fee)
            mincash = min(mincash, cash)
        val = cash
        for s, n in pos.items():
            if n > 1e-12:
                c = extra[1][t] if s == "SPSK" else C[t, col[s]]; last[s] = c if c > 0 else last[s]; val += n * last[s]
        dev = max(dev, abs(val / r["nav"][d] - 1))
    print(f"   replay from fills: max deviation {dev:.1e}, min cash ${mincash:.2f}, min position {min(pos.values()):.1e} =>", "PASS" if dev < 1e-6 and mincash > -1e-6 and min(pos.values()) > -1e-9 else "FAIL")
if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part in ("stocks", "all"):
        print("STOCKS truncation test"); mk = lambda c: ES.StockData(last=c)
        full = truncation(mk, ES.run, ES.SP(), "2021-01-01", ["2022-03-15", "2023-11-07", "2025-06-18"], "2026-12-18"); D = mk(None); replay(full, D.names, D.idx, D.O, D.C, .0003, (D.skO, D.sk))
        for n, p in (("decide t, trade open t+1 (spec)", ES.SP()), ("one more day of delay", ES.SP(delay=1)), ("two more days", ES.SP(delay=2))): print("  ", n, fmt(stats(ES.run(D, "2021-01-01", "2026-12-18", p))))
    if part in ("crypto", "all"):
        mk = lambda c: EC.CryptoData(last=c); D = mk(None)
        for n, p in (("V1", EC.CP()), ("D1", EC.D1)):
            print(f"CRYPTO {n} truncation test"); full = truncation(mk, EC.run, p, "2021-01-01", ["2021-05-20", "2022-11-12", "2024-08-06", "2025-10-12"], "2026-12-20"); replay(full, D.names, D.idx, D.O, D.C, .0015)
            for dl in (0, 1, 2, 3): print("   delay +%d day:" % dl, fmt(stats(EC.run(D, "2021-01-01", "2026-12-20", EC.replace(p, delay=dl)), 365)), "| 2017-20:", fmt(stats(EC.run(D, "2017-01-01", "2020-12-31", EC.replace(p, delay=dl)), 365)))
        r = EC.run(D, "2021-01-01", "2026-12-20", EC.CP(), detail=True); t = r["trades"].sort_values("pnl"); print(pd.concat([t.head(5), t.tail(12)]).round(3).to_string())
