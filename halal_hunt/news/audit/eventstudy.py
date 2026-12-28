"""AUDIT: the designer's event-study table, recomputed from the stored bars with my own code. Entry = VWAP of the first traded minute in the five from the first full minute 60 s after the stamp; exit = first traded VWAP h minutes later (30 tries)."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, mysim as S
E = S.events(); R = []; H = {"1h": 60, "1d": 1440, "7d": 10080}; OLD = pd.Timestamp("2020-06-15")
def vw(tp, m, tries):
    i = np.searchsorted(tp.t, m)
    while i < len(tp.t) and tp.t[i] < m + tries:
        if tp.bv[i] > 0 and tp.qv[i] > 0: return tp.qv[i] / tp.bv[i], int(tp.t[i])
        i += 1
    return np.nan, None
def one(e, ts):
    tp = S.Tape(e["event_id"]); s = pd.Timestamp(ts).as_unit("ns").value // (60 * 10 ** 9); f = S.first_full_minute(ts); p0 = tp.close(s - 1); p, m = vw(tp, f, 5); r = dict(event_id=e["event_id"], y=e["ts"].year, usd5=tp.qv[(tp.t >= f) & (tp.t < f + 5)].sum(), old=e["ts"] < OLD)
    if p0 is not None: r["gone"] = p / p0 - 1
    if m is not None:
        for k, h in H.items(): r[k] = vw(tp, m + h, 30)[0] / p - 1
        op = e["trade_start"]
        if pd.notna(op): r["to_open"] = vw(tp, S.mins(op) - 1, 30)[0] / p - 1 if S.mins(op) - 1 > m else np.nan
    return r
g = np.where((E.kind == "new_pair") & (E.subkind == "krw_market"), "won pair", E.kind); E["g"] = E.exchange + " " + g
T = E[["event_id", "g", "stamp_late"]].merge(pd.DataFrame([one(e, e["ts"]) for e in E.to_dict("records")]), on="event_id")
trim = lambda x: np.sort(x)[: len(x) - int(np.ceil(.05 * len(x)))].mean() if len(x) else np.nan
def tab(T, by):
    for k, x in T.groupby(by): print(f"{k:24s} n {len(x):4d} |", " | ".join(f"{c} {100 * v.mean():6.1f} /{100 * trim(v.to_numpy()):6.1f} /{100 * v.median():6.1f}" for c, v in ((c, x[c].dropna()) for c in ("gone", "1h", "1d", "7d"))), f"| 5% of first 5 min, median ${.05 * x.usd5.median():,.0f}")
tab(T, "g"); print("all events", len(T), "1 h avg", round(100 * T["1h"].mean(), 2))
B = E[(E.exchange == "Binance") & (E.kind == "new_spot")]; late = lambda e: max(e["ts"], e["ts_relay"]) if e["ts"] < OLD and pd.notna(e["ts_relay"]) and e["ts_relay"] - e["ts"] < pd.Timedelta("1h") else e["ts"]
print("\nBinance first listings, by quality of the stamp"); X = T[T.g == "Binance new_spot"].copy(); X["era"] = np.where(X.old, "to 2020-06 site stamp", "from 2020-06"); tab(X, "era"); Y = pd.DataFrame([one(e, late(e)) for e in B.to_dict("records")]); Y["era"] = np.where(Y.old, "to 2020-06 relay stamp", "from 2020-06"); tab(Y, "era"); Y["era"] = "all, corrected"; tab(Y, "era"); 
for n, Z in (("site stamp", X), ("corrected", Y)): print("to the printed opening", n, len(Z.to_open.dropna()), "avg", round(100 * Z.to_open.mean(), 1), "trim", round(100 * trim(Z.to_open.dropna().to_numpy()), 1), "med", round(100 * Z.to_open.median(), 1))
