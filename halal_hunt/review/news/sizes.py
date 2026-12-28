"""REVIEW news, part 3. Account size x fill x cost, without the best 3/5/10 trades, block bootstrap. Sizes and the 'sell at once' line are checks made AFTER seeing the sealed result."""
from base import *
E, O1, O2 = orders(SR); rng = np.random.default_rng(1); pd100 = lambda e, c: 100 * ((max(e.iloc[-1], 1e-9) / c) ** (1 / len(e)) - 1); ROWS = []
def boot(e, c, L=20, B=10000):
    r = np.diff(np.log(np.r_[c, e.to_numpy()])); n = len(r); k = n // L + 1; s = rng.integers(0, n, (B, k)); cs = np.r_[0, np.cumsum(np.r_[r, r])]; m = n - L * (k - 1)      # circular blocks of 20 days, the last one shorter
    tot = (cs[s[:, :-1] + L] - cs[s[:, :-1]]).sum(1) + cs[s[:, -1] + m] - cs[s[:, -1]]; d = 100 * np.expm1(tot / n); return np.quantile(d, [.025, .975]), float((d >= .3).mean()), float((d <= 0).mean())
for nm, O in (("N2", O2), ("N1", O1)):
    for fill in (1, 5):
        for cap in (1e3, 5e3, 1e4, 2.5e4, 5e4):
            f = lambda OO=O, **k: S.run(OO, root=SR, fill=fill, capital=cap, **SPAN, **k); e, D = f(); t = D[D.ok]; b, p3, p0 = boot(e, cap); row = dict(rule=nm, fill_min=fill, account=int(cap), day=pd100(e, cap), simple=100 * e.pct_change().fillna(e.iloc[0] / cap - 1).mean(), double=pd100(f(cost=.004)[0], cap))
            for k in (3, 5, 10): top = set(t.nlargest(k, "ret").event_id) if False else set(t.assign(g=t.pnl / t.asked).nlargest(k, "g").event_id); row[f"no_best{k}"] = pd100(f([o for o in O if o["id"] not in top])[0], cap)
            row["no_best10_exam"] = without_best(e, D, 10, cap); y = S.score(e, D, cap)[1]; row.update(y2025=y[2025], y2026=y[2026], dd=S.score(e, D, cap)[0]["dd"], filled=(t.spent / t.asked).mean(), avg=100 * t.ret.mean(), med=100 * t.ret.median(), lo95=b[0], hi95=b[1], p_ge_030=p3, p_le_0=p0, sell_at_once=pd100(f(spart=1e9)[0], cap)); row["at_once_no3"] = pd100(f([o for o in O if o["id"] not in set(t.assign(g=t.pnl / t.asked).nlargest(3, "g").event_id)], spart=1e9)[0], cap); ROWS.append(row)
    e, D = S.run(O, root=SR, fill=1, part=1e9, **SPAN); print(nm, "no cap at all", pd100(e, 5e4), boot(e, 5e4))
R = pd.DataFrame(ROWS); R.to_pickle(TMP / "sizes.pkl"); pd.set_option("display.width", 330, "display.max_columns", 40); print(R.round(3).to_string())
