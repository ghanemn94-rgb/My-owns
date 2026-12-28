"""AUDIT: the opening time of FIL is parsed wrongly (14:45 is the mainnet block; the text prints the opening as 17:00). Effect on the numbers. Then: does the printed opening agree with the bot that saw the market open (times only, both periods)?"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd, numpy as np, mysim as S
E = S.events(); F = E.copy(); F.loc[F.event_id.str.startswith("BINANCE_20201015T111350_FIL"), "trade_start"] = pd.Timestamp("2020-10-15 17:00"); L2 = S.rule_leg2(E)
for n, X in (("as designed", E), ("FIL opening 17:00 as printed", F)):
    for m, O in (("N1", S.rule_n1(X)), ("N2", S.rule_n1(X) + L2)):
        for k in (dict(), dict(fill=1), dict(part=1e9)): e, D = S.run(O, **k); s, y = S.score(e, D); f = D[D.event_id.str.endswith("FIL") & D.event_id.str.startswith("BIN")]; print(n, m, k, s["day"], "dd", s["dd"], y[2020], "FIL ret %", round(100 * f.ret.iloc[0], 1), "pnl", round(f.pnl.iloc[0]))
for nm, p in (("design", S.ROOT / "events.pkl"), ("sealed, times only", S.ROOT / "_sealed" / "events.pkl")):
    X = pd.read_pickle(p); X = X[X.usable & (X.exchange == "Binance") & (X.kind == "new_spot")]; d = ((X.ts_market_live - X.trade_start).dt.total_seconds() / 60).dropna().round(1); print(nm, "rows", len(X), "market seen open minus printed opening, minutes:", sorted(d[abs(d) > 1].tolist()), "| within 1 minute:", int((abs(d) <= 1).sum()), "| no comparison", len(X) - len(d))
