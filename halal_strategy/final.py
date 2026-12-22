"""Original vs improved portfolio on the primary reading: (1) K 6->12, exit rank 12->24, (2) half of the stock money in a passive halal index, (3) 6-month rebalancing; optional crypto weight 40%.
Passive leg: equal-weight halal universe minus 0.5%/yr on 2017-2020 (no halal ETF existed), the real SPUS ETF on 2021-2026 (proxy shown next to it)."""
import json, warnings, numpy as np, pandas as pd
from improve import *; from run_all import row, sub
warnings.filterwarnings("ignore"); S12 = ES.SP(K=12, rank_out=24)
def etf(D, k, a, b): i = D.idx.searchsorted(pd.Timestamp(a)) - 1; v = D.bench[k].iloc[i:].loc[:b]; return v / v.iloc[0] * 25000
def build(DS, DC, a, b, cp, x=1, delay=0, leg="proxy", w=.5, spk=S12, rep=ES.replace):
    f, g = FS * x, FC * x; s = ES.run(DS, a, b, rep(spk, fee=f, delay=delay), detail=True); c = EC.run(DC, a, b, EC.replace(cp, fee=g, delay=delay), detail=True); h = passive(DS, a, b) if leg == "proxy" else etf(DS, leg, a, b)
    n = mix([s["nav"], h, c["nav"]], [(1 - w) / 2, (1 - w) / 2, w], 6, [f, f, g]); st = mix([s["nav"], h], [.5, .5], 6, [f, f], 25000).reindex(s["nav"].index); k = (len(n) // 182); return n, st, s, c
if __name__ == "__main__":
    DS, DC = ES.StockData(), EC.CryptoData(); R = {}
    for per, (a, b) in PERIODS.items():
        o = R[per] = {}; T = a.startswith("2021"); leg = "SPUS" if T else "proxy"
        for nm, cp in (("V1", EC.CP()), ("D1", EC.D1)):
            for w in (.5, .4):
                n, st, s, c = build(DS, DC, a, b, cp, leg=leg, w=w); k = f"improved {nm} crypto {w*100:.0f}%"; o[k] = dict(row(n, 365), Trades=len(s["trades"]) + len(c["trades"]), Orders=len(s["fills"]) + len(c["fills"]), Yearly={int(y): round(float(v) * 100, 1) for y, v in yearly(n).items() if y >= int(a[:4])})
                if T:
                    for y in ("2022-01-01", "2024-01-01"): o[k][f"from {y[:4]}"] = row(sub(n, y), 365)
                    o[k]["with equal-weight proxy"] = row(build(DS, DC, a, b, cp, w=w)[0], 365); o[k]["with HLAL"] = row(build(DS, DC, a, b, cp, w=w, leg="HLAL")[0], 365)
                o[k]["2x costs"] = row(build(DS, DC, a, b, cp, x=2, leg=leg, w=w)[0], 365); o[k]["+1 day delay"] = row(build(DS, DC, a, b, cp, delay=1, leg=leg, w=w)[0], 365)
                ts, tc = list(s["pnl"].index[:3]), [q for q in c["pnl"].index if q != "BTC"][:3]; o[k]["minus top-3"] = dict(row(build(ES.StockData(drop=ts), EC.CryptoData(drop=tc), a, b, cp, w=w)[0], 365), dropped=ts + tc, note="passive leg = proxy without the dropped stocks")
        o["improved stock sleeve"] = dict(row(st, 252), Yearly={int(y): round(float(v) * 100, 1) for y, v in yearly(st).items() if y >= int(a[:4])}); o["momentum K=12 alone"] = row(s["nav"], 252)
        if T:
            for y in ("2022-01-01", "2024-01-01"): o["improved stock sleeve"][f"from {y[:4]}"] = row(sub(st, y), 252)
        s6 = ES.run(DS, a, b); c = EC.run(DC, a, b); n0 = mix([s6, c], [.5, .5], 6, [FS, FC]); n1 = build(DS, DC, a, b, EC.CP(), leg=leg)[0]; r = np.column_stack([n0.pct_change().dropna(), n1.pct_change().dropna()]); rng = np.random.default_rng(5); L = 20; g = []
        for _ in range(3000): i = (rng.integers(0, len(r), len(r) // L + 1)[:, None] + np.arange(L)).ravel()[:len(r)] % len(r); z = r[i]; q = z.mean(0) / z.std(0) * 365 ** .5; g.append(q[1] - q[0])
        o["bootstrap Sharpe gain vs original rebal-6m"] = dict(p5=round(np.percentile(g, 5), 3), median=round(np.median(g), 3), p95=round(np.percentile(g, 95), 3), prob_positive=round(float(np.mean(np.array(g) > 0)), 3))
    json.dump(R, open(RESULTS / "improved.json", "w"), indent=1, default=str)
    for per, o in R.items():
        print("=" * 20, per)
        for k, v in o.items():
            if "CAGR" not in v: print(k, v); continue
            print(f"{k:28s} {fmt(v)} RT {v.get('Trades')} orders {v.get('Orders')}  {v.get('Yearly', '')}"); [print(f"      {q:26s} {fmt(z)} {z.get('dropped', '')}") for q, z in v.items() if isinstance(z, dict) and "CAGR" in z]
