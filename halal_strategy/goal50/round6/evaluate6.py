"""usage: COINS_DIR=<dir> python3 evaluate5.py <track dir> [draws=20]     strat.build(start, end, fee_mult=1.0, delay=0, draw=0) -> NAV (pd.Series, starts the day before `start`)
On the design folder it prints 2021..2023 and its parts; on the sealed folder the test (one look only, by the coordinator)."""
import sys, os, warnings, importlib.util; warnings.filterwarnings("ignore"); B = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [B, B + "/lib"]
import numpy as np, pandas as pd, coins; from coins import stats, yearly
def load(p): sys.path.insert(0, os.path.abspath(p)); s = importlib.util.spec_from_file_location("strat", p + "/strat.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def btc50(D, a, b): c = pd.Series(D.C[:, D.btc]); W = np.zeros(D.C.shape); W[:, D.btc] = (c > c.rolling(50).mean()).values; return coins.sim(D, W, a, b)
if __name__ == "__main__":
    m = load(sys.argv[1]); K = int(sys.argv[2]) if len(sys.argv) > 2 else 20; D = coins.load(); late = D.idx[-1] > pd.Timestamp("2024-06-01")
    P = [("2024-01-01", "2026-11-30"), ("2021-01-01", "2026-11-30"), ("2022-01-01", "2026-11-30")] if late else [("2021-01-01", "2023-12-31"), ("2022-01-01", "2023-12-31"), ("2021-01-01", "2021-12-31"), ("2022-01-01", "2022-12-31"), ("2023-01-01", "2023-12-31")]
    for a, b in P:
        n = m.build(a, b); p = stats(n); x = [stats(m.build(a, b, draw=k)) for k in range(1, K + 1)]; c = np.array([q["cagr"] for q in x]); g = stats(btc50(D, a, b))
        print(f"{a[:7]}..{b[:7]} primary {p['cagr']:.1f}%/yr DD {p['dd']:.0f} Sh {p['sharpe']:.2f} | neighbours median {np.median(c):.1f} (10th {np.percentile(c,10):.1f}, 90th {np.percentile(c,90):.1f}) DD {np.median([q['dd'] for q in x]):.0f}, share>=60%: {(c>=60).mean():.0%} | 2x cost {stats(m.build(a,b,fee_mult=2.))['cagr']:.1f} | +1 day {stats(m.build(a,b,delay=1))['cagr']:.1f} | BTC>SMA50 {g['cagr']:.1f} DD {g['dd']:.0f} | years {yearly(n)}", flush=True)
