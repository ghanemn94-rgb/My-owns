"""REVIEW news, part 1. The frozen rules on the sealed period, recomputed with the independent simulator mysim.py (copy of news/audit/mysim.py, no import of news.lib)."""
import sys, pathlib, json, os; H = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(H))
import numpy as np, pandas as pd, mysim as S
assert os.environ.get("HUNT_UNLOCK") == "1"
TMP = pathlib.Path("/tmp/claude-0/s/746854440310/scratchpad/news"); R = H.parents[1]; SR = R / "data/news/_sealed"; DR = R / "data/news"
SPAN = dict(start="2025-01-01", end="2026-12-26"); DSPAN = dict(start="2018-01-01", end="2024-12-31")
def orders(root):
    E = S.events(root); a = S.rule_n1(E, root=root); return E, a, a + S.rule_leg2(E, root=root)
def without_best(E, D, n, cap):
    """the protocol run's method (exam.py): log gain of the best trades, each against the account value of the evening before"""
    t = D[D.ok]
    if not len(t): return np.nan
    a = [float(E.asof(pd.Timestamp(x).normalize() - pd.Timedelta("1D"))) if pd.Timestamp(x).normalize() - pd.Timedelta("1D") >= E.index[0] else cap for x in t.m0]
    g = np.sort(t.pnl.to_numpy() / np.array(a))[::-1][:n]; return 100 * (np.exp((np.log(E.iloc[-1] / cap) - np.log1p(g).sum()) / len(E)) - 1)
if __name__ == "__main__":
    J = json.load(open(R / "results/sealed.json"))["news"]; E, O1, O2 = orders(SR)
    for nm, O in (("N2_listing_plus_strong_reaction", O2), ("N1_binance_listing", O1)):
        L = J[nm]; f = lambda **k: S.run(O, root=SR, **SPAN, **k); eq, D = f(fill=1); s, y = S.score(eq, D); t = D[D.ok]
        print("=====", nm, "orders", len(O)); row = lambda k, a, b: print(f"  {k:34s} lead {a:>12.6f}   mine {b:>12.6f}   diff {b - a:.1e}")
        pd100 = lambda e: 100 * ((e.iloc[-1] / 50000) ** (1 / len(e)) - 1)
        row("per day %", L["per_day"], pd100(eq)); row("simple %", L["simple"], 100 * eq.pct_change().fillna(eq.iloc[0] / 5e4 - 1).mean()); row("max drawdown %", L["dd"], 100 * (eq / np.maximum(eq.cummax(), 5e4) - 1).min())
        row("trades", L["trades"], len(t)); row("mean trade %", L["mean_trade"], 100 * t.ret.mean()); row("median trade %", L["median_trade"], 100 * t.ret.median()); row("win %", L["win"], 100 * (t.ret > 0).mean()); row("filled share", L["filled"], (t.spent / t.asked).mean())
        row("without best 10 %/day", L["without_best_10"], without_best(eq, D, 10, 5e4)); row("five-minute fill", L["five_minute_fill"], pd100(f(fill=5)[0])); row("double cost", L["double_cost"], pd100(f(fill=1, cost=.004)[0])); row("no volume cap", L["no_volume_cap_cannot_be_traded"], pd100(f(fill=1, part=1e9)[0]))
        print("  by year: lead", L["by_year"], " mine", y); led = pd.read_csv(R / f"results/sealed_trades_{nm[:2]}.csv"); m = D.merge(led, on="event_id", how="outer", suffixes=("", "_l")); print("  biggest difference of profit in any trade, dollars:", (m.pnl.fillna(0) - m.pnl_l.fillna(0)).abs().max(), "| unmatched", int(m.pnl.isna().sum() + m.pnl_l.isna().sum()))
        lc = pd.read_csv(R / "results/sealed_news_daily.csv", index_col=0, parse_dates=True)[nm]; print("  biggest difference of the daily account curve, dollars:", float((lc - eq).abs().max())); D.to_pickle(TMP / f"{nm[:2]}_f1.pkl")
        # really skip the ten best orders, instead of taking their log gain out
        for k in (3, 5, 10):
            top = set(t.nlargest(k, "pnl").event_id); print(f"  without best {k}: exam's method {without_best(eq, D, k, 5e4):.4f}, orders really skipped {pd100(S.run([o for o in O if o['id'] not in top], root=SR, fill=1, **SPAN)[0]):.4f}")
        q = D[D.ok].groupby("leg").agg(n=("ret", "size"), avg=("ret", "mean"), med=("ret", "median"), win=("ret", lambda x: (x > 0).mean()), pnl=("pnl", "sum")); print(q)
