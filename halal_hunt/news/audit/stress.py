"""AUDIT: effect of each doubtful point on the design numbers, with my simulator."""
import sys, pathlib; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H)]
import numpy as np, pandas as pd, itertools, mysim as S
E = S.events(); OLD = pd.Timestamp("2020-06-15"); T = pd.Timedelta
later = lambda e: max(e["ts"], e["ts_relay"]) if pd.notna(e["ts_relay"]) and e["ts_relay"] - e["ts"] < T("1h") else e["ts"]
late_old = lambda e: later(e) if e["ts"] < OLD else e["ts"]
def show(n, O, **k): e, D = S.run(O, **k); s, y = S.score(e, D); print(f"{n:66s}", s["day"], "simple", s["simple"], "dd", s["dd"], "n", s["trades"], "avg", s["avg"], "med", s["med"], "fill", s["filled"], y); return e, D
L2 = S.rule_leg2(E); A = S.rule_n1(E)
print("--- stamps"); show("N1 as designed", A); show("N1, stamp = later of site and first relay, events before 2020-06-15", S.rule_n1(E, stamp=late_old)); show("N1, stamp = later of site and first relay, all events", S.rule_n1(E, stamp=later)); show("N1 without every event before 2020-06-15 (site stamp not public)", [o for o in A if o["m0"] >= S.mins(OLD)])
show("N2 as designed", A + L2); show("N2, relay stamp before 2020-06-15", S.rule_n1(E, stamp=late_old) + L2); show("N2 without N1 events before 2020-06-15", [o for o in A if o["m0"] >= S.mins(OLD)] + L2)
show("N1 designed, no cap", A, part=1e9); show("N1 relay stamp before 2020-06-15, no cap", S.rule_n1(E, stamp=late_old), part=1e9); show("N1 relay stamp all, no cap", S.rule_n1(E, stamp=later), part=1e9); show("N1 only 2018-01..2020-06-15 site stamp, no cap", [o for o in A if o["m0"] < S.mins(OLD)], part=1e9); show("N1 only 2018-01..2020-06-15 relay stamp, no cap", [o for o in S.rule_n1(E, stamp=late_old) if o["m0"] < S.mins(OLD)], part=1e9)
print("--- fill rule of PROTOCOL.md: one minute only"); show("N1 one minute", A, fill=1); show("N2 one minute", A + L2, fill=1); show("N1 one minute, relay stamp before 2020-06-15", S.rule_n1(E, stamp=late_old), fill=1); show("N2 one minute, relay stamp before 2020-06-15", S.rule_n1(E, stamp=late_old) + L2, fill=1)
O = S.rule_n1(E, stamp=late_old) + L2; show("N2 one minute, relay stamp, double cost", O, fill=1, cost=.004); e, D = S.run(O, fill=1); top = set(D[D.ok].nlargest(10, "pnl").event_id); show("N2 one minute, relay stamp, without 10 best", [o for o in O if o["id"] not in top], fill=1); O = S.rule_n1(E, stamp=late_old); e, D = S.run(O, fill=1); top = set(D[D.ok].nlargest(10, "pnl").event_id); show("N1 one minute, relay stamp, without 10 best", [o for o in O if o["id"] not in top], fill=1)
print("--- leg 2 alone"); show("leg 2 alone", L2); show("leg 2 alone, no cap", L2, part=1e9); e, D = S.run(L2); D = D[D.ok]; print("leg 2 without its best 3 / 5 / 10:", [S.score(*S.run([o for o in L2 if o["id"] not in set(D.nlargest(k, "pnl").event_id)]))[0]["day"] for k in (3, 5, 10)])
R = []
for lo, hi, h, t in itertools.product((.12, .15, .18), (.25, .30, .40), (30, 60, 120), (.10, .15)): e, D = S.run(S.rule_leg2(E, lo, hi, h, t)); R.append((lo, hi, h, t, S.score(e, D)[0]["day"], D.ok.sum()))
R = pd.DataFrame(R, columns=["lo", "hi", "hold", "trail", "day", "n"]); print("neighbours of leg 2 alone: median", R.day.median(), "min", R.day.min(), "max", R.day.max(), "| chosen setting ranks", int((R.day > R[(R.lo == .15) & (R.hi == .30) & (R.hold == 60) & (R.trail == .10)].day.iloc[0]).sum()) + 1, "of", len(R)); print(R.groupby("lo").day.median().to_dict(), R.groupby("hi").day.median().to_dict(), R.groupby("hold").day.median().to_dict())
R = [S.score(*S.run(S.rule_n1(E, b, m)))[0]["day"] for b, m in itertools.product((5, 15, 30, 45, 60), (120, 240, 480, 1440, 4320))]; print("neighbours of N1, 25: median", np.median(R), min(R), max(R))
print("--- time"); 
for a, b in (("2018-01-01", "2020-12-31"), ("2021-01-01", "2021-12-31"), ("2022-01-01", "2024-12-31")): show(f"N1 {a[:4]}-{b[:4]}, fresh 50k", A, start=a, end=b); show(f"N2 {a[:4]}-{b[:4]}, fresh 50k", A + L2, start=a, end=b)
