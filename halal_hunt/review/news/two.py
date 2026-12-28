"""REVIEW news, part 2. The two trades that make the result: HYPER 2025-07-10 and ESP 2026-02-24, minute by minute, and what the slow 5% sale did."""
from base import *
E, O1, O2 = orders(SR); X = E.set_index("event_id")
for i in ("BITHUMB_20250710T021806_HYPER", "BITHUMB_20260224T054548_ESP"):
    c = X.loc[i].coin; print("=====", i); print(E[(E.coin == c)][["event_id", "ts", "kind", "subkind", "title"]].to_string())
    for fill in (1, 5):
        D = S.run(O2, root=SR, fill=fill, **SPAN)[1].set_index("event_id").loc[i]; tp = S.Tape(i, SR); a = int(D.decided.value // 60_000_000_000); m = a; q = D.spent / 1.002 / D.avg_in; q0 = q; got = 0; print(f"fill {fill}: spent {D.spent:.0f} avg in {D.avg_in:.5f} sale decided {D.decided} got {D.got:.0f} ret {100*D.ret:.1f}% pnl {D.pnl:.0f}")
        while q > 1e-9:
            v = tp.at(m); x = min(q, .05 * v[1]); q -= x; got += x * v[0] * .998; print(f"   {pd.Timestamp(m*60,unit='s')} avg {v[0]:.5f} minute usd {v[2]:>11.0f} sold {100*x/q0:5.1f}% of the coins, for {x*v[0]:8.0f}"); m += 1
        v0 = tp.at(a)[0]; print(f"   if everything had gone at the average of the first sale minute: ret {100*(q0*v0*.998/D.spent-1):.1f}% pnl {q0*v0*.998-D.spent:.0f}")
    s = int(X.loc[i].ts.value // 60_000_000_000); print("   minute path around the news (minutes from stamp: close, usd):", [(k, round(tp.close(s + k), 5), round((tp.at(s + k) or (0, 0, 0))[2] / 1e3)) for k in (*range(-4, 8), 10, 15, 17, 18, 19, 20, 21, 25, 30, 40, 50, 60, 70, 71, 72, 73, 74, 80, 90)])
