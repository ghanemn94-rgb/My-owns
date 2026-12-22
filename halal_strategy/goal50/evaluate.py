"""usage: HALAL_DATA=<dir> python3 evaluate.py <track dir> [draws=20]     prints CAGR / MaxDD / Sharpe of the frozen strat.py on the periods the data covers"""
import sys, os, warnings, importlib.util, json; warnings.filterwarnings("ignore"); G = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G + "/lib")
import numpy as np, pandas as pd
from metrics import stats
def load(d): sys.path.insert(0, d); s = importlib.util.spec_from_file_location("strat_" + os.path.basename(d.rstrip("/")), d + "/strat.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def st(n): r = n.pct_change().dropna(); a = 365 if (n.index[1:] - n.index[:-1]).max().days == 1 else 252; s = stats(n, a); return s["CAGR"] * 100, s["MaxDD"] * 100, s["Sharpe"]
def report(m, draws=20):
    last = pd.read_pickle(os.environ["HALAL_DATA"] + "/crypto.pkl")["close"].index[-1]; P = [("2017-01-01", "2020-12-31", "user"), ("2018-06-01", "2020-12-31", "user"), ("2018-06-01", "2020-12-31", "pit")]
    if last > pd.Timestamp("2021-06-01"): P = [("2021-01-01", "2026-11-30", c) for c in ("user", "pit")] + [("2022-01-01", "2026-11-30", c) for c in ("user", "pit")]
    out = {}
    for a, b, c in P:
        n = m.build(a, b, c); p = st(n); x = np.array([st(m.build(a, b, c, draw=k)) for k in range(1, draws + 1)]) if draws else np.zeros((1, 3)); f2, d1 = st(m.build(a, b, c, fee_mult=2.)), st(m.build(a, b, c, delay=1)); y = n.groupby(n.index.year).last(); y = (y / y.shift().fillna(1) - 1) * 100
        out[f"{a[:4]} {c}"] = dict(primary=p, median=np.median(x, 0).tolist(), p10=float(np.percentile(x[:, 0], 10)), share50=float((x[:, 0] >= 50).mean()))
        print(f"{a[:7]}..{b[:7]} {c:4s} primary CAGR {p[0]:6.1f} DD {p[1]:6.1f} Sh {p[2]:.2f} | neighbours median {np.median(x[:,0]):6.1f} (10th pct {np.percentile(x[:,0],10):.1f}) DD {np.median(x[:,1]):.1f} Sh {np.median(x[:,2]):.2f}, share>=50%: {(x[:,0]>=50).mean():.0%} | 2x costs {f2[0]:.1f} | +1 day {d1[0]:.1f} | years", {int(k): round(v) for k, v in y.items() if k >= int(a[:4])})
    return out
if __name__ == "__main__": report(load(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 20)
