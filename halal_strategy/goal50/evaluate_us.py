"""usage: HALAL_DATA=<dir> python3 evaluate_us.py <track dir> [draws=20]   strat.build(start, end, fee_mult=1.0, delay=0, draw=0) -> NAV"""
import sys, os, warnings; warnings.filterwarnings("ignore"); G = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [G, G + "/lib"]
import numpy as np, pandas as pd, broad; from evaluate import load
def st(n): y = (n.index[-1] - n.index[0]).days / 365.25; r = n.pct_change().dropna(); return 100 * ((n.iloc[-1] / n.iloc[0]) ** (1 / y) - 1), 100 * (n / n.cummax() - 1).min(), r.mean() / r.std() * 252 ** .5
if __name__ == "__main__":
    m = load(sys.argv[1]); K = int(sys.argv[2]) if len(sys.argv) > 2 else 20; D = broad.load(); late = D.idx[-1] > pd.Timestamp("2021-06-01"); P = [("2021-01-01", "2026-01-28"), ("2022-01-01", "2026-01-28")] if late else [("2012-07-01", "2020-12-31"), ("2012-07-01", "2016-12-31"), ("2017-01-01", "2020-12-31")]
    for a, b in P:
        n = m.build(a, b); p = st(n); x = np.array([st(m.build(a, b, draw=k)) for k in range(1, K + 1)]); y = n.groupby(n.index.year).last(); y = 100 * (y / y.shift().fillna(1) - 1)
        print(f"{a[:7]}..{b[:7]} primary CAGR {p[0]:.1f} DD {p[1]:.1f} Sh {p[2]:.2f} | neighbours median {np.median(x[:,0]):.1f} (10th pct {np.percentile(x[:,0],10):.1f}) DD {np.median(x[:,1]):.1f}, share>=50%: {(x[:,0]>=50).mean():.0%} | 2x costs {st(m.build(a,b,fee_mult=2.))[0]:.1f} | 0.03% a side {st(m.build(a,b,fee_mult=.3))[0]:.1f} | +1 day {st(m.build(a,b,delay=1))[0]:.1f} | equal-weight halal market {st(broad.index_ew(D,a,b))[0]:.1f} | years", {int(k): round(v) for k, v in y.items() if k >= int(a[:4])}, flush=True)
