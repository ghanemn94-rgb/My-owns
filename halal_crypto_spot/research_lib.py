"""In-sample research helpers. Every configuration run is appended to results/is_trials.jsonl (used for the Deflated Sharpe)."""
import json, pathlib, numpy as np, pandas as pd
from data import load
from engine import simulate, stats
D = load(); O, H, L, C, V = (D[k] for k in ("open", "high", "low", "close", "qvol"))
LOG = pathlib.Path(__file__).parent / "results" / "is_trials.jsonl"
PER = {"17-20": ("2017-01-01", "2020-12-31"), "2017": ("2017-01-01", "2017-12-31"), "2018": ("2018-01-01", "2018-12-31"),
       "2019": ("2019-01-01", "2019-12-31"), "2020": ("2020-01-01", "2020-12-31"), "18-20": ("2018-01-01", "2020-12-31")}

def one(col): W = pd.DataFrame(0.0, C.index, C.columns); W["BTC"] = np.asarray(col, float); return W

def run(name, W, show=True, **k):
    R = simulate(W.fillna(0), D, "2017-01-01", **k); s = {p: stats(R, *v) for p, v in PER.items()}
    with open(LOG, "a") as f: f.write(json.dumps({"name": name, "sharpe": s["17-20"]["sharpe"], "sharpe_18_20": s["18-20"]["sharpe"], "cagr": s["17-20"]["CAGR"], "dd": s["17-20"]["maxDD"]}) + "\n")
    if show: print(fmt(name, s))
    return R, s

HDR = f"{'config':38s} {'geo%/d':>7s} {'CAGR':>6s} {'DD':>5s} {'Shrp':>5s} | {'2017':>6s} {'2018':>6s} {'2019':>6s} {'2020':>6s} | {'18-20 geo':>9s} {'Shrp':>5s} {'DD':>5s} | {'trd':>4s} {'win':>4s} {'btc':>4s} {'alt':>4s}"
def fmt(name, s):
    a, b = s["17-20"], s["18-20"]
    return (f"{name:38s} {a['daily_geo']:7.3f} {a['CAGR']:6.0f} {a['maxDD']:5.0f} {a['sharpe']:5.2f} | " + " ".join(f"{s[y]['CAGR']:6.0f}" for y in ("2017", "2018", "2019", "2020"))
            + f" | {b['daily_geo']:9.3f} {b['sharpe']:5.2f} {b['maxDD']:5.0f} | {a['trades']:4d} {a['win']:4.0f} {a['btc']:4.0f} {a['alts']:4.0f}")
