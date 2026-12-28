"""REVIEW news, part 5. What a market order at the start of the fill minute would have paid against the minute average the simulator uses.
A: raw prints (31 of 34 sealed N2 orders). B: 1-second Binance bars, every leg-2 order of design and sealed that has them. C: size of real sweeping orders (same microsecond, same side) and how far they moved the price."""
from base import *
E, O1, O2 = orders(SR); X = E.set_index("event_id"); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id"); R = []; C = []; US = 1_000_000
def eat(p, u, need):
    """average price if the first `need` dollars of the given prints had been ours; None if they are not enough"""
    c = np.cumsum(u)
    if not len(c) or c[-1] < need: return None, None
    k = int(np.searchsorted(c, need)); w = u[:k + 1].copy(); w[-1] -= c[k] - need; return w.sum() / (w / p[:k + 1]).sum(), k
for o in O2:
    i = o["id"]; f = TMP / "tapes" / f"{i}.npz"
    if not f.exists(): continue
    z = np.load(f); t, p, q, buy = z["t"], z["p"], z["q"], z["buy"]; u = p * q; m0 = o["m0"] * 60 * US; d = D.loc[i]; V = d.avg_in; w = lambda a, b: (t >= m0 + a * US) & (t < m0 + b * US); av = lambda k: u[k].sum() / q[k].sum() if k.any() else np.nan
    M = w(0, 60); B = w(0, 600) & buy; tb = t[B]; row = dict(event=i, venue=X.loc[i].venue, leg=o["leg"], ours=d.spent / 1.002, last_before=100 * (p[t < m0][-1] / V - 1), s1=100 * (av(w(0, 1)) / V - 1), s5=100 * (av(w(0, 5)) / V - 1), s5buy=100 * (av(w(0, 5) & buy) / V - 1), hi5=100 * (p[w(0, 5)].max() / V - 1) if w(0, 5).any() else np.nan, s10=100 * (av(w(0, 10)) / V - 1), hi60=100 * (p[M].max() / V - 1), buy5_usd=u[w(0, 5) & buy].sum())
    for nm, s in (("own", d.spent / 1.002), ("1k", 1e3), ("5k", 5e3), ("50k", 5e4)):
        x, k = eat(p[B], u[B], s); row["eat_" + nm] = 100 * (x / V - 1) if x else np.nan; row["sec_" + nm] = (tb[k] - m0) / US if x else np.nan
    # price at stamp + 60 s sharp, against the minute average that starts up to 60 s later
    a = X.loc[i].ts.value // 1000 + 60 * US; k = (t >= a) & (t < a + 5 * US); row["at_stamp+60s"] = 100 * (av(k) / V - 1)
    # sale side: first 5 seconds of the first sale minute against that minute's average
    s0 = d.decided.value // 1000; k = (t >= s0) & (t < s0 + 60 * US); k5 = (t >= s0) & (t < s0 + 5 * US); row["sale5"] = 100 * (av(k5) / av(k) - 1) if k5.any() else np.nan; R.append(row)
    # C
    W = (t >= m0 - 60 * US) & (t < m0 + 300 * US) & buy; g = pd.DataFrame(dict(t=t[W], p=p[W], u=u[W], q=q[W])).groupby("t").agg(first=("p", "first"), last=("p", "last"), u=("u", "sum"), q=("q", "sum")); g["cost"] = 100 * (g.u / g.q / g["first"] - 1); g["reach"] = 100 * (g["last"] / g["first"] - 1); g["venue"] = X.loc[i].venue; g["event"] = i; C.append(g)
R = pd.DataFrame(R); R.to_pickle(TMP / "slip.pkl"); pd.set_option("display.width", 330, "display.max_columns", 40, "display.max_colwidth", 32); print("A  percent above (+) or below (-) the minute average"); print(R.round(2).to_string())
c = ["last_before", "s1", "s5", "s5buy", "hi5", "s10", "hi60", "eat_own", "eat_1k", "eat_5k", "eat_50k", "at_stamp+60s", "sale5"]
print(pd.DataFrame({"mean": R[c].mean(), "median": R[c].median(), "abs mean": R[c].abs().mean(), "p90": R[c].quantile(.9), "max": R[c].max(), "n": R[c].notna().sum(), "dollar-weighted": [(R[k] * R.ours).sum() / R.ours[R[k].notna()].sum() for k in c]}).round(2).to_string()); print("seconds needed to take that much from the real buy flow, median:", R[["sec_own", "sec_1k", "sec_5k", "sec_50k"]].median().round(0).to_dict(), "| not reached in 10 min", R[["sec_own", "sec_1k", "sec_5k", "sec_50k"]].isna().sum().to_dict())
G = pd.concat(C); G["b"] = pd.cut(G.u, [0, 1e3, 2.5e3, 5e3, 1e4, 2.5e4, 5e4, 1e9], labels=["<1k", "1-2.5k", "2.5-5k", "5-10k", "10-25k", "25-50k", ">50k"]); print("C  real sweeping buys, 1 min before to 5 min after the fill minute: extra paid over the best price, %"); print(G.groupby([G.venue.eq("binance").map({True: "binance", False: "others"}), "b"], observed=True).agg(n=("u", "size"), events=("event", "nunique"), mean_cost=("cost", "mean"), p90_cost=("cost", lambda x: x.quantile(.9)), mean_reach=("reach", "mean")).round(3).to_string())
# B: second bars
def sec(root, Q, span):
    out = []
    for o in Q:
        f = root / "sec" / f"{o['id']}.npz"
        if not f.exists(): continue
        z = np.load(f); t = z["t"].astype(np.int64); a = z["a"]; m0 = o["m0"] * 60; k = (t >= m0) & (t < m0 + 60); v = a[k, 5].sum() / a[k, 4].sum() if a[k, 4].sum() > 0 else np.nan
        if not np.isfinite(v): continue
        g = lambda s: a[(t >= m0) & (t < m0 + s)]; x = lambda b: 100 * (b[:, 5].sum() / b[:, 4].sum() / v - 1) if len(b) and b[:, 4].sum() > 0 else np.nan; b = g(60); s50 = np.cumsum(b[:, 5]); kk = int(np.searchsorted(s50, 5e4)) if s50[-1] >= 5e4 else None
        out.append(dict(event=o["id"], year=pd.Timestamp(m0, unit="s").year, s1=x(g(1)), s3=x(g(3)), s5=x(g(5)), s10=x(g(10)), hi3=100 * (g(3)[:, 1].max() / v - 1) if len(g(3)) else np.nan, hi5=100 * (g(5)[:, 1].max() / v - 1) if len(g(5)) else np.nan, all50k=x(b[:kk + 1]) if kk is not None else np.nan, sec50k=t[k][kk] - m0 if kk is not None else np.nan, own5=100 * 0.05 * b[:, 5].sum() / g(5)[:, 5].sum() if len(g(5)) and g(5)[:, 5].sum() > 0 else np.nan))
    return pd.DataFrame(out)
Ed, D1, D2 = orders(DR)
for nm, r, Q in (("sealed", SR, O2), ("design", DR, D2)):
    B = sec(r, Q, None); k = ["s1", "s3", "s5", "s10", "hi3", "hi5", "all50k", "sec50k", "own5"]; print("B ", nm, "orders with second bars", len(B)); print(B[k].describe(percentiles=[.1, .5, .9]).loc[["count", "mean", "10%", "50%", "90%"]].round(2).to_string())
    if nm == "design": print(B.groupby("year")[["s5", "hi5"]].agg(["mean", "size"]).round(2).to_string())
