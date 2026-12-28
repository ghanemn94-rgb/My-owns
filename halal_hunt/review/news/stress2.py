"""REVIEW news. Checks made AFTER seeing the sealed result; none of them is a proposal. (a) what single trades carry the figure, (b) other sale caps, (c) the price of a market order instead of the minute average, (d) money split over the five venues, (e) one more minute of delay."""
from base import *
E, O1, O2 = orders(SR); X = E.set_index("event_id"); pd100 = lambda e, c: 100 * ((max(e.iloc[-1], 1e-9) / c) ** (1 / len(e)) - 1); CAPS = (1e3, 5e3, 1e4, 2.5e4, 5e4); SL = pd.read_pickle(TMP / "slip.pkl").set_index("event"); M0 = {o["id"]: o["m0"] for o in O2}
f = lambda O=O2, c=5e4, **k: S.run(O, root=SR, capital=c, **SPAN, **k)
line = lambda n, g: print(f"{n:62s}" + "  ".join(f"{g(c, fl):8.3f}" for fl in (1, 5) for c in CAPS))
print(" " * 62 + "  ".join(f"{int(c):>8d}" for _ in (1, 5) for c in CAPS), "  (first five: one-minute fill, last five: five-minute fill)")
line("N2 as frozen, % a day", lambda c, fl: pd100(f(c=c, fill=fl)[0], c)); line("profit in dollars over the two years", lambda c, fl: f(c=c, fill=fl)[0].iloc[-1] - c)
for nm, bad in (("without C on 2025-07-18", ["BINANCE_20250718T074732_C"]), ("without HYPER on 2025-07-10", ["BITHUMB_20250710T021806_HYPER"]), ("without ESP on 2026-02-24", ["BITHUMB_20260224T054548_ESP"]), ("without HYPER and ESP", ["BITHUMB_20250710T021806_HYPER", "BITHUMB_20260224T054548_ESP"])): line(nm, lambda c, fl: pd100(f([o for o in O2 if o["id"] not in bad], c, fill=fl)[0], c))
def best1(c, fl): e, D = f(c=c, fill=fl); g = D[D.ok].assign(g=lambda x: x.pnl / x.asked).nlargest(1, "g").event_id.iloc[0]; return pd100(f([o for o in O2 if o["id"] != g], c, fill=fl)[0], c)
line("without the single best trade", best1)
for s in (.10, .25, 1e9): line(f"sale may take {'everything at once' if s > 1 else f'{100*s:.0f}% of a minute'}", lambda c, fl: pd100(f(c=c, fill=fl, spart=s)[0], c))
def shifted(col):
    x = SL[col].fillna(SL[col].mean())
    def get(ev, root):
        t, c, bv, qv = S.raw(ev, root); b = bv.copy(); up = x.get(ev, SL[col].mean()) / 100
        for k in range(1): i = np.searchsorted(t, M0[ev]); b[i] = b[i] / (1 + up)
        return t, c, b, qv
    return get
for col, nm in (("s5buy", "buy at the average BUY price of the first 5 seconds"), ("hi5", "buy at the highest price of the first 5 seconds"), ("hi60", "buy at the highest price of the minute (worst case)")): print(f"{nm:62s}" + "  ".join(f"{pd100(f(c=c, fill=1, get=shifted(col))[0], c):8.3f}" for c in CAPS), "  (one-minute fill only)")
# money must lie on the venue before the news: five venues, a fifth each, or each venue its own account that is never topped up
V = X.venue.to_dict(); vs = sorted({V[o["id"]] for o in O2}); print("venues used", {v: sum(V[o["id"]] == v for o in O2) for v in vs})
def split(c, fl): return pd100(sum(f([o for o in O2 if V[o["id"]] == v], c / len(vs), fill=fl)[0] for v in vs), c)
line("money split evenly over the five venues beforehand", split)
def split2(c, fl): return pd100(sum(f([o for o in O2 if V[o["id"]] == v], c * w, fill=fl)[0] for v, w in (("binance", .5), ("gate", .25), ("kucoin", .25))), c)
line("half on Binance, a quarter each on Gate and KuCoin", split2)
for v in vs: line(f"only trades on {v}", lambda c, fl: pd100(f([o for o in O2 if V[o["id"]] == v], c, fill=fl)[0], c))
line("one more minute late (order 120 s after the stamp, same events)", lambda c, fl: pd100(f([dict(o, m0=o["m0"] + 1) for o in O2 if o["sell_from"] > o["m0"] + 1], c, fill=fl)[0], c))
# range by drawing trades instead of days
rng = np.random.default_rng(2)
for fl in (1, 5):
    for c in (1e3, 5e4): e, D = f(c=c, fill=fl); t = D[D.ok]; g = np.log1p(t.pnl.to_numpy() / t.asked.to_numpy()); n = len(g); d = 100 * np.expm1(g[rng.integers(0, n, (20000, n))].sum(1) / 725); print(f"drawing the {n} trades with replacement, account {int(c)}, fill {fl}: 95% range {np.quantile(d, .025):.3f} to {np.quantile(d, .975):.3f}, share reaching 0.30: {(d >= .3).mean():.3f}, share at or below zero {(d <= 0).mean():.3f}")
