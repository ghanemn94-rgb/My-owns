"""Main results table: both sleeves, combined with/without 6-month rebalancing, sub-periods, yearly, 2x costs, minus top-3 assets."""
import json, numpy as np, pandas as pd
from portfolio import *
def sleeves(DS, DC, sp, cp, a, b, detail=True):
    return ES.run(DS, a, b, sp, detail=detail), EC.run(DC, a, b, cp, detail=detail)
def sub(nav, a): 
    x = nav[nav.index >= pd.Timestamp(a) - pd.Timedelta(days=1)]; return x / x.iloc[0] * 50000
def row(nav, ann): return {k: round(float(v), 4) for k, v in stats(nav, ann).items()}
if __name__ == "__main__":
    DS, DC = ES.StockData(), EC.CryptoData(); R = {}; S0, V1, D1 = ES.SP(), EC.CP(), EC.D1
    for per, (a, b) in PERIODS.items():
        s = ES.run(DS, a, b, S0, detail=True); c = {n: EC.run(DC, a, b, p, detail=True) for n, p in (("V1", V1), ("D1", D1))}; out = {}
        def put(name, nav, ann, trades, orders): out[name] = dict(row(nav, ann), Trades=trades, Orders=orders, Yearly={int(k): round(float(v), 4) for k, v in yearly(nav).items() if k >= int(a[:4])})
        put("Stocks", s["nav"], 252, len(s["trades"]), len(s["fills"]))
        for n in c:
            put(n, c[n]["nav"], 365, len(c[n]["trades"]), len(c[n]["fills"])); T, F = len(s["trades"]) + len(c[n]["trades"]), len(s["fills"]) + len(c[n]["fills"])
            for lab, m in (("no-rebal", 0), ("rebal-6m", 6)):
                nav, k = combine(s["nav"], c[n]["nav"], m); put(f"Stocks+{n} {lab}", nav, 365, T, F + 2 * k)
                if a.startswith("2021"):
                    for y in ("2022-01-01", "2024-01-01"): out[f"Stocks+{n} {lab}"][f"from {y[:4]}"] = row(sub(nav, y), 365)
            if a.startswith("2021"):
                for y in ("2022-01-01", "2024-01-01"): out[n][f"from {y[:4]}"] = row(sub(c[n]["nav"], y), 365)
        if a.startswith("2021"):
            for y in ("2022-01-01", "2024-01-01"): out["Stocks"][f"from {y[:4]}"] = row(sub(s["nav"], y), 252)
        # stress: doubled costs
        s2 = ES.run(DS, a, b, ES.replace(S0, fee=S0.fee * 2)); c2 = {n: EC.run(DC, a, b, EC.replace(p, fee=p.fee * 2)) for n, p in (("V1", V1), ("D1", D1))}
        out["2x costs"] = {"Stocks": row(s2, 252), **{n: row(x, 365) for n, x in c2.items()}, **{f"Stocks+{n} {l}": row(combine(s2, x, m, cost_s=.0006, cost_c=.003)[0], 365) for n, x in c2.items() for l, m in (("no-rebal", 0), ("rebal-6m", 6))}}
        # stress: delete the three assets that made the most money in this very period, then re-run
        ts = [k for k in s["pnl"].index][:3]; s3 = ES.run(ES.StockData(drop=ts), a, b, S0); o3 = {"Stocks": dict(row(s3, 252), dropped=ts)}
        for n, p in (("V1", V1), ("D1", D1)):
            alts = [k for k in c[n]["pnl"].index if k != "BTC"][:3]; x = EC.run(EC.CryptoData(drop=alts), a, b, p); o3[n] = dict(row(x, 365), dropped=alts)      # BTC is the regime asset, cannot be deleted from the rules
            for l, m in (("no-rebal", 0), ("rebal-6m", 6)): o3[f"Stocks+{n} {l}"] = row(combine(s3, x, m)[0], 365)
            o3[n]["top pnl"] = {k: round(v) for k, v in c[n]["pnl"].head(4).items()}
        o3["Stocks"]["top pnl"] = {k: round(v) for k, v in s["pnl"].head(6).items()}; out["minus top-3"] = o3
        out["exits"] = {"Stocks": s["trades"].why.value_counts().to_dict(), "V1": c["V1"]["trades"].why.value_counts().to_dict()}; out["V1 regime share"] = c["V1"]["modes"]; out["fees paid"] = {"Stocks": round(s["costs"]), "V1": round(c["V1"]["costs"])}
        B = DS.bench.loc[pd.Timestamp(a) - pd.Timedelta(days=5):b]; i = B.index.searchsorted(pd.Timestamp(a)) - 1; bm = {}
        for k in ("SPY", "SPUS", "HLAL"):
            v = B[k].iloc[i:]; bm[k] = row(v / v.iloc[0] * 25000, 252) if v.iloc[0] > 0 else None
        v = DC.dfC.BTC.loc[pd.Timestamp(a) - pd.Timedelta(days=1):b]; bm["BTC hold"] = row(v / v.iloc[0] * 25000, 365); spy = B.SPY.iloc[i:] / B.SPY.iloc[i] * 25000
        bm["SPY+BTC 50/50 rebal-6m"] = row(combine(spy, v / v.iloc[0] * 25000, 6)[0], 365)
        ew = (DS.dfC.pct_change(fill_method=None).where(pd.DataFrame(DS.member & DS.halal, DS.idx, DS.names).shift(1).fillna(False).astype(bool))).mean(axis=1).loc[a:b]; e = pd.concat([pd.Series([1.0], [DS.idx[DS.idx.searchsorted(pd.Timestamp(a)) - 1]]), (1 + ew).cumprod()]); bm["EW halal universe"] = row(e * 25000, 252)
        out["benchmarks"] = bm; R[per] = out
    json.dump(R, open(RESULTS / "base.json", "w"), indent=1, default=str)
    for per, o in R.items():
        print("=" * 30, per)
        for k, v in o.items():
            if isinstance(v, dict) and "CAGR" in v:
                print(f"{k:24s} {fmt(v)} RT {v['Trades']} orders {v['Orders']}"); [print(f"      {q}: {fmt(v[q])}") for q in v if q.startswith("from")]; print("      ", {y: round(x * 100, 1) for y, x in v["Yearly"].items()})
        for g in ("2x costs", "minus top-3", "benchmarks"):
            print("--", g); [print(f"   {k:24s} {fmt(v)} {v.get('dropped', '')} {v.get('top pnl', '')}") for k, v in o[g].items() if v]
        print(o["exits"], o["V1 regime share"], o["fees paid"])
