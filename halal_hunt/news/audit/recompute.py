"""AUDIT: my numbers for N1 and N2 against the designer's code (designer's code is only called for the comparison table)."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, pandas as pd
import mysim as S
from news import candidates as C
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
E = S.events(); O1 = S.rule_n1(E); O2 = O1 + S.rule_leg2(E)
for nm, O in (("N1_binance_listing", O1), ("N2_listing_plus_strong_reaction", O2)):
    print("=====", nm, "orders", len(O)); eq, D = S.run(O); s, y = S.score(eq, D); print("mine      ", s, y, "trades by year", D[D.ok].groupby(D.m0.dt.year).size().to_dict())
    o = C.run(nm); t = o["trades"]; print("designer  ", round(o["stats"]["per_day_pct"], 4), round(o["stats"]["max_drawdown_pct"], 2), "final", round(o["stats"]["final"]), "trades", o["stats"]["trades"], "avg", round(o["stats"]["mean_ret_pct"], 2), "med", round(o["stats"]["median_ret_pct"], 2))
    m = D.merge(t, on="event_id", how="outer", suffixes=("", "_d")); m["d"] = (m.pnl.fillna(0) - m.pnl_d.fillna(0)); print("max difference of profit per trade, dollars", m.d.abs().max(), "| equity curve max diff", float((eq - o["equity"]).abs().max())); print(m[m.d.abs() > 1][["event_id", "state", "status", "spent", "spent_d", "pnl", "pnl_d", "decided", "exit_decided", "last", "last_sale"]].to_string())
    print("double cost", S.score(*S.run(O, cost=.004))[0]["day"], "| zero cost", S.score(*S.run(O, cost=0))[0]["day"], "| one minute fill", S.score(*S.run(O, fill=1))[0]["day"], "| no cap", S.score(*S.run(O, part=1e9))[0])
    top = set(D[D.ok].nlargest(10, "pnl").event_id); print("without 10 best by dollars", S.score(*S.run([x for x in O if x["id"] not in top]))[0]["day"]); top = set(D[D.ok].nlargest(10, "ret").event_id); print("without 10 best by percent", S.score(*S.run([x for x in O if x["id"] not in top]))[0]["day"]); print(D.state.value_counts().to_dict(), "unsold", D.unsold.sum())
    print(D[D.ok].groupby("leg").agg(n=("ret", "size"), avg=("ret", "mean"), med=("ret", "median"), pnl=("pnl", "sum"))); D.to_pickle(f"/tmp/claude-0/s/746854440310/scratchpad/audit-N/{nm}.pkl")
