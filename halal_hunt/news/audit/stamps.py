"""AUDIT: did the market move before the stamp, at it, or only at the first relay? For every N1 event: price and volume minute by minute around the stamp (design files)."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, mysim as S
E = S.events(); B = E[(E.exchange == "Binance") & (E.kind == "new_spot") & (E.ts >= "2018")]
for e in B.to_dict("records"):
    tp = S.Tape(e["event_id"]); s = pd.Timestamp(e["ts"]).as_unit("ns").value // (60 * 10 ** 9); p0 = tp.close(s - 1); q = lambda a, b: tp.qv[(tp.t >= a) & (tp.t < b)].sum(); base = q(s - 1440, s) / 1440; lag = e["lag_relay_s"]
    ch = [f"{100 * (tp.close(s + k) / p0 - 1):6.1f}" for k in range(-5, 9)]; vol = [f"{q(s + k, s + k + 1) / max(base, 1):6.0f}" for k in range(-5, 9)]
    print(f"{e['coin']:6s} {str(e['ts'])[:19]} lag {lag:7.1f} open+{(e['trade_start'] - e['ts']).total_seconds() / 60 if pd.notna(e['trade_start']) else -1:6.0f}m | price% " + " ".join(ch)); print(" " * 59 + "| vol x  " + " ".join(vol))
