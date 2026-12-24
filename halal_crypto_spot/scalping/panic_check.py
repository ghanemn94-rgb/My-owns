"""Stress the SC6 v2 result on 2018-2020 only: neighbours, stale orders, harder fills, no breaker, bigger account, best days removed."""
import sys; sys.argv = sys.argv[:1]
from panic import *
U = json.load(open(HERE / "universe_liq.json")); QS = [q for q in U if q < "2021"]; days = pd.date_range("2018-04-01", "2020-12-31"); BR = [(.002, .002)]
def go(cfs, thru=.0005, brk=.4, delay=0, acct=ACCT, tiers=BR, ex=None):
    R = list(ex.map(job, [(q, U[q], cfs, tiers, thru, brk, delay, acct) for q in QS])); return [(pd.Series(np.concatenate([x[2][k][0] for x in R]), days), sum(x[2][k][1] for x in R), [(x[1], x[0], x[2][k][3]) for x in R]) for k in range(len(cfs) * len(tiers))]
def line(n, r, m): print(f"{n:34s} {geo(r):6.3f} | 2018 {geo(r['2018']):6.3f} 2019 {geo(r['2019']):6.3f} 2020 {geo(r['2020']):6.3f} | dd {dd(r):6.1f} | {m / len(r):5.2f}/day")
if __name__ == "__main__":
    B = ("mean15", "range5", (.05, 0.), .67, 240, 3); v = lambda **k: tuple(k.get(n, B[i]) for i, n in enumerate(("ref", "sc", "d", "tp", "h", "K")))
    with ProcessPoolExecutor(4) as ex:
        L = {"base": B, **{f"d {x:.0%}": v(d=(x, 0.)) for x in (.03, .04, .06, .07, .10)}, **{f"tp {x}": v(tp=x) for x in (.33, .5, 1.)}, **{f"hold {x}": v(h=x) for x in (60, 120, 480, 1440)}, **{f"K {x}": v(K=x) for x in (1, 2, 4, 5, 8)}}
        G = go(list(L.values()), ex=ex)
        for n, (r, m, _) in zip(L, G): line(n, r, m)
        r, m, T = G[0]; print()
        for n, k in {"orders 1 min stale": dict(delay=1), "orders 2 min stale": dict(delay=2), "price must pass bid by 0.2%": dict(thru=.002), "price must pass bid by 0.5%": dict(thru=.005), "no breaker": dict(brk=.99), "account $250k": dict(acct=250000.), "account $10k": dict(acct=10000.), "cost .30/.30": dict(tiers=[(.003, .003)]), "cost .40/.40 (2x)": dict(tiers=[(.004, .004)])}.items(): x = go([B], ex=ex, **k)[0]; line(n, x[0], x[1])
        s = r.sort_values(); print("\nbest 5 days", (100 * s.iloc[-5:]).round(1).to_dict()); print("worst 5 days", (100 * s.iloc[:5]).round(1).to_dict())
        for k in (5, 10, 20): print(f"without best {k} days: {geo(r.drop(s.index[-k:])):.3f}")
        D = pd.DataFrame([(nm[int(x[2])], x[3], x[4], x[5] * 5e4, x[1] - x[0], pd.Timestamp(q) + pd.Timedelta(minutes=int(x[0]))) for nm, q, tr in T for x in tr], columns="coin gross maker usd mins t".split()); D["pnl"] = D.usd * (D.gross - .004); print(f"\ntrades {len(D)} win {(D.gross > .004).mean():.0%} avg size ${D.usd.mean():.0f} target exits {D.maker.mean():.0%} mean hold {D.mins.mean():.0f}min days with trades {D.t.dt.date.nunique()} of {len(days)}"); p = D.groupby("coin").pnl.sum().sort_values(ascending=False); print("coins", D.coin.nunique(), "| P&L share top 5:", (p / p.sum()).head(5).round(2).to_dict()); print("by quarter:", {str(k): round(x, 3) for k, x in r.groupby(r.index.to_period("Q")).apply(geo).items()}); print("coins available:", {q: len(U[q]) for q in QS})
