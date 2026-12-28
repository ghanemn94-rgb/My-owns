"""AUDIT: stored Gate minute volumes (built from the deals archive) against Gate's own daily candles for four full days before or on the event day; stamps of leg-2 events against every other relay of the same notice."""
import sys, pathlib; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H.parent)]
import numpy as np, pandas as pd, mysim as S
E = S.events(); ref = {("AR", 1620864000): 457812.78611142, ("AR", 1620950400): 10177277.70647796, ("ATOM", 1556323200): 1207648.446683, ("ATOM", 1556409600): 10574400.35821220, ("METIS", 1710028800): 4733634.4519414, ("METIS", 1710115200): 45727389.70603627, ("THETA", 1527465600): 189395.73002105, ("THETA", 1527552000): 999632.28612133}
for (c, d), v in ref.items(): i = E[(E.exchange == "Binance") & (E.kind == "new_spot") & (E.coin == c)].event_id.iloc[0]; tp = S.Tape(i); k = (tp.t >= d // 60) & (tp.t < d // 60 + 1440); print(c, pd.Timestamp(d, unit="s").date(), "stored dollars", round(tp.qv[k].sum()), "Gate daily candle", round(v), "ratio", round(tp.qv[k].sum() / v, 4))
import parse_tg as TG; R = TG.all_rows(); R = R[(R.ts < "2025") & R.kind.isin(["listing", "roadmap"])]; X = E.set_index("event_id"); O = [o for o in S.rule_leg2(E) if o["m0"] >= S.mins("2018-01-01")]; first = []
for o in O:
    e = X.loc[o["id"]]; m = R[(R.exchange == e.exchange) & np.array([e.ticker in c for c in R.coins]) & (abs(R.ts - e.ts) < pd.Timedelta("6h"))].sort_values("ts"); lag = [(c, int((t - e.ts).total_seconds())) for c, t in zip(m.ch, m.ts)]; print(e.exchange[:4], e.coin, str(e.ts)[:19], lag[:7]); first.append(len(set(m.ch)))
print("leg-2 events seen by at least two relays:", sum(x > 1 for x in first), "of", len(first))
