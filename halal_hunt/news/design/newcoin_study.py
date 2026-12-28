"""New coins on Binance: paths from the first trade there (185 design files, first 30 days). Prints averages, trimmed averages and medians. Design period only."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2])); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from news.lib import *
from study import show, t5, OUT
A = load_events(usable=False); N = A[A.has_newcoin].copy(); R = []; B = load_btc(); bc = B.c.to_numpy(); bi = lambda t: min(max(int((t - B.index[0]) // MIN), 0), len(bc) - 1); H = [5, 60, 240, 1440, 4320, 10080, 20160, 40000]
for e in N.itertuples():
    d = load_newcoin(e.event_id); v = d.vwap.bfill(limit=30).to_numpy(); n = len(v); r = dict(event_id=e.event_id, ts=e.ts, coin=e.coin, quote=e.nc_quote, usable=e.usable, y=e.ts.year, n=n, open=d.index[0], usd_h1=d.qv.iloc[:60].sum(), usd_d1=d.qv.iloc[:1440].sum())
    for s in (0, 1, 5, 60, 240, 1440, 4320, 10080):
        for m in H:
            if s + m < n: r[f"e{s}_{m}"] = v[s + m] / v[s] - 1; r[f"x{s}_{m}"] = r[f"e{s}_{m}"] - (bc[bi(d.index[s + m])] / bc[bi(d.index[s])] - 1)
    R.append(r)
R = pd.DataFrame(R); R.to_pickle(OUT / "newcoin.pkl")
if __name__ == "__main__":
    print(R.groupby("y").agg(n=("coin", "size"), usd_h1=("usd_h1", "median"), usd_d1=("usd_d1", "median")), R.quote.value_counts())
    R["all"] = "all"
    for s in (1, 5, 60, 240, 1440, 4320, 10080): print("buy", s, "minutes after the first trade"); show(R.groupby("all"), [f"e{s}_{m}" for m in H], "")
    for s in (1, 60, 1440): show(R.groupby("y"), [f"e{s}_{m}" for m in (60, 1440, 10080, 40000)], f"buy {s}")
    print("minus BTC"); show(R.groupby("y"), [f"x1440_{m}" for m in (1440, 10080, 40000)], "buy 1440")
