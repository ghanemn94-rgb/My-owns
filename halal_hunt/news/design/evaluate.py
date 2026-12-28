"""Full report card of the candidates on the design period: base, double cost, without the best ten trades, by year, neighbours, information runs (faster entry, one-minute fills, other account sizes, no volume cap)."""
import sys, pathlib, itertools
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from multiprocessing import Pool
from news.lib import *
from news import candidates as C


def card(T, **k):
    o = simulate(T, **k); s = o["stats"]; t = o["trades"]; t = t[t.status == "ok"]; r = o["equity"].pct_change().fillna(o["equity"].iloc[0] / k.get("capital", CAPITAL) - 1); return dict(day=s["per_day_pct"], simple=100 * r.mean(), year=s["per_year_pct"], dd=s["max_drawdown_pct"], n=s["trades"], fill=s["filled_share"], avg=s["mean_ret_pct"], med=s["median_ret_pct"], win=100 * s["win_share"], worst=100 * t.ret.min(), final=s["final"]), o


def N(p): name, k = p; return {**k, "day": card(C.CANDIDATES[name](**k))[0]["day"]}


if __name__ == "__main__":
    pd.set_option("display.width", 220); NB = {"N1_binance_listing": [dict(before_open=x, max_hold=h) for x in (5, 15, 30, 45, 60) for h in (120, 240, 480, 1440, 4320)], "N2_listing_plus_strong_reaction": [dict(before_open=x, lo=l, hi=h, hold=m, trail=t) for x in (10, 30, 60) for l in (.12, .15, .18) for h in (.25, .30, .40) for m in (30, 60, 120) for t in (.10, .15)]}
    for name, f in C.CANDIDATES.items():
        T = f(); print("\n=====", name, "orders", len(T)); a, o = card(T); show = lambda l, c: print(f"{l:34s}", {k: round(v, 3) for k, v in c.items()}); show("base", a); show("double cost 0.40%", card(T, cost=.004)[0]); show("zero cost", card(T, cost=0)[0])
        t = o["trades"]; t = t[t.status == "ok"]; show("without 10 best by dollars", card(T[~T.event_id.isin(t.nlargest(10, "pnl").event_id)])[0]); show("without 10 best by percent", card(T[~T.event_id.isin(t.nlargest(10, "ret").event_id)])[0]); show("order in one minute only", card(T, fill_minutes=1)[0])
        for d in (5, 15): show(f"info: stamp + {d} s (minute fills)", card(T, delay_s=d)[0])
        for c in (1000, 5000, 10000, 200000): show(f"info: account of {c} dollars", card(T, capital=c)[0])
        show("info: no volume cap", card(T, part=1e9)[0]); show("info: no cap, zero cost", card(T, part=1e9, cost=0)[0]); e = o["equity"]; y = e.groupby(e.index.year).last(); y = 100 * (y / y.shift(1).fillna(CAPITAL) - 1); print("by year %", y.round(1).to_dict(), "trades", t.groupby(pd.to_datetime(t.ts).dt.year).size().to_dict())
        t = t.merge(T[["event_id", "leg"]], on="event_id"); print(t.groupby("leg").agg(n=("ret", "size"), avg=("ret", "mean"), med=("ret", "median"), pnl=("pnl", "sum"), fill=("filled", "mean"), spent=("spent", "median"))); print(t.nlargest(3, "pnl")[["event_id", "spent", "ret", "pnl"]], "\n", t.nsmallest(3, "ret")[["event_id", "spent", "ret", "pnl"]])
        with Pool(2) as p: R = pd.DataFrame(p.map(N, [(name, k) for k in NB[name]]))
        print("neighbours", len(R), "median", round(R.day.median(), 4), "min", round(R.day.min(), 4), "max", round(R.day.max(), 4))
