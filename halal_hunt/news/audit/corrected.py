"""AUDIT: report card with both data corrections (public stamp = first relay before 2020-06-15; FIL opening 17:00 as printed), plus statistics of the raw effect and the best grid variant."""
import sys, pathlib, itertools; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, mysim as S
E = S.events(); F = E.copy(); F.loc[F.event_id.str.startswith("BINANCE_20201015T111350_FIL"), "trade_start"] = pd.Timestamp("2020-10-15 17:00"); OLD = pd.Timestamp("2020-06-15")
st = lambda e: max(e["ts"], e["ts_relay"]) if e["ts"] < OLD and pd.notna(e["ts_relay"]) and e["ts_relay"] - e["ts"] < pd.Timedelta("1h") else e["ts"]
L2 = S.rule_leg2(E); A = S.rule_n1(F, stamp=st)
for nm, O in (("N1", A), ("N2", A + L2)):
    for lab, k in (("5-minute fill", {}), ("protocol: one minute", dict(fill=1))):
        e, D = S.run(O, **k); s, y = S.score(e, D); g = D[D.ok]; top = set(g.nlargest(10, "pnl").event_id); print(nm, lab, s, y, "| double cost", S.score(*S.run(O, cost=.004, **k))[0]["day"], "| without 10 best", S.score(*S.run([o for o in O if o["id"] not in top], **k))[0]["day"], "| best 3 trades share of profit", round(g.pnl.nlargest(3).sum() / g.pnl.sum(), 2))
    print(nm, "no cap", S.score(*S.run(O, part=1e9))[0])
R = [S.score(*S.run(S.rule_n1(F, b, m, stamp=st)))[0]["day"] for b, m in itertools.product((5, 15, 30, 45, 60), (120, 240, 480, 1440, 4320))]; print("N1 neighbours corrected: median", np.median(R), "one-minute:", np.median([S.score(*S.run(S.rule_n1(F, b, m, stamp=st), fill=1))[0]["day"] for b, m in itertools.product((5, 15, 30, 45, 60), (120, 240, 480, 1440, 4320))]))
P = list(itertools.product((10, 30, 60), (.12, .15, .18), (.25, .30, .40), (30, 60, 120), (.10, .15))); B = {b: S.rule_n1(F, b, stamp=st) for b in (10, 30, 60)}; LL = {p[1:]: S.rule_leg2(E, *p[1:]) for p in P}; print("N2 neighbours corrected: median", np.median([S.score(*S.run(B[p[0]] + LL[p[1:]]))[0]["day"] for p in P]), "one-minute:", np.median([S.score(*S.run(B[p[0]] + LL[p[1:]], fill=1))[0]["day"] for p in P]))
# the raw effect, one event = one observation, full fills, net of cost
t = lambda x: f"n {len(x)} mean {100 * x.mean():.1f}% median {100 * x.median():.1f}% t {x.mean() / x.std() * np.sqrt(len(x)):.1f} winners {100 * (x > 0).mean():.0f}%"
_, D = S.run(A, part=1e9, capital=1.0); D = D[D.ok]; print("N1 raw effect, corrected, all", t(D.ret)); 
for a, b in (("2018", "2020-06-15"), ("2020-06-15", "2022"), ("2022", "2025")): print("   ", a, "to", b, t(D.ret[(D.m0 >= a) & (D.m0 < b)]))
_, D = S.run(L2, part=1e9, capital=1.0); D = D[D.ok]; print("leg 2 raw effect", t(D.ret), "| 2018-2021", t(D.ret[D.m0 < "2022"]), "| 2022-2024", t(D.ret[D.m0 >= "2022"]))
G = pd.read_pickle("/tmp/claude-0/s/746854440310/scratchpad/design-N/g2.pkl").sort_values("day", ascending=False); g = G.iloc[0]; print("designer's best grid row:", g.to_dict())
def usd(e): tp = S.Tape(e["event_id"]); s = pd.Timestamp(e["ts"]).as_unit("ns").value // (60 * 10 ** 9) - 1; n = min(s - tp.first + 1, 4320); return tp.qv[(tp.t > s - n) & (tp.t <= s)].sum() / max(1, n) * 1440
X = E.set_index("event_id"); L = [o for o in S.rule_leg2(E, g.lo, g.hi, int(g.h2), None if pd.isna(g.tr2) else g.tr2) if usd({"event_id": o["id"], "ts": X.ts[o["id"]]}) < g.szmax]; print("mine:", S.score(*S.run(S.rule_n1(E) + L))[0])
