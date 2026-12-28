"""REVIEW news. More checks after the fact: a fifth of the account per venue topped up between trades; the late variant that touches 0.30 without its best trades; a second listing of the same coin inside the holding time; simple averages."""
from base import *
E, O1, O2 = orders(SR); X = E.set_index("event_id"); pd100 = lambda e, c: 100 * ((max(e.iloc[-1], 1e-9) / c) ** (1 / len(e)) - 1); CAPS = (1e3, 5e3, 1e4, 2.5e4, 5e4)
f = lambda O=O2, c=5e4, **k: S.run(O, root=SR, capital=c, **SPAN, **k)
for fl in (1, 5):
    for w in (.2, 1.):
        out = []
        for c in CAPS:
            e = c
            for o in sorted(O2, key=lambda o: o["m0"]): d = S.run([o], root=SR, capital=w * e, fill=fl, **SPAN)[1]; e += float((d.got - d.spent).sum())
            out.append(100 * ((e / c) ** (1 / 725) - 1))
        print(f"fill {fl}, {w:.0%} of the account per trade (topped up between trades):", np.round(out, 3))
L = [dict(o, m0=o["m0"] + 1) for o in O2 if o["sell_from"] > o["m0"] + 1]; e, D = f(L, 1e3, fill=5); print("late variant, $1,000, five-minute fill", pd100(e, 1e3), end=" ")
for k in (1, 3, 5, 10): top = set(D[D.ok].assign(g=lambda x: x.pnl / x.asked).nlargest(k, "g").event_id); print(f"| without best {k}: {pd100(f([o for o in L if o['id'] not in top], 1e3, fill=5)[0], 1e3):.3f}", end=" ")
print()
for fl in (1, 5):
    for c in CAPS: e, D = f(c=c, fill=fl); y = S.score(e, D, c)[1]; r = e.pct_change().fillna(e.iloc[0] / c - 1); print(f"fill {fl} account {int(c)}: year results {y}, simple average {100*r.mean():.3f}, up days {int((r>0).sum())}, flat days {int((r==0).sum())}, trades with gain {int((D.pnl>0).sum())}/{int(D.ok.sum())}", {i.split('_')[-1] if 'PAIR' not in i else 'KAIA': round(p) for i, p in D.set_index('event_id').pnl.nlargest(4).items()})
full = pd.read_pickle(SR / "events.pkl"); full["ts"] = pd.to_datetime(full.ts); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id"); print("another listing notice for the same coin between buy and last sale:")
for i, d in D.iterrows():
    q = full[(full.coin == X.loc[i].coin) & (full.event_id != i) & (full.ts > d.m0) & (full.ts <= d["last"])]
    if len(q): print("  ", i, f"pnl {d.pnl:.0f} ret {100*d.ret:.1f}%", [(r.event_id, r.kind) for r in q.itertuples()])
print("same for design:"); Ed, D1, D2 = orders(DR); F = pd.read_pickle(DR / "events.pkl"); Z = Ed.set_index("event_id"); K = S.run(D2, root=DR, fill=1, **DSPAN)[1].set_index("event_id"); n = 0; tot = 0
for i, d in K[K.ok].iterrows():
    q = F[(F.coin == Z.loc[i].coin) & (F.event_id != i) & (F.ts > d.m0) & (F.ts <= d["last"]) & F.kind.isin(["new_spot", "new_pair"]) & (F.exchange != Z.loc[i].exchange)]
    if len(q): n += 1; tot += d.pnl; print("  ", i, f"pnl {d.pnl:.0f} ret {100*d.ret:.1f}%", list(q.event_id))
print("   design:", n, "trades, profit", round(tot), "of", round(K.pnl.sum()))
