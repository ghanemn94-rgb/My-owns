"""Track N design: one row per usable design event with what was known before the stamp, how much was already gone at the possible entry, and gross paths after it.
Run: python3 news/design/table.py  -> /tmp scratch table.pkl. Design period only (load_events refuses the sealed part)."""
import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import numpy as np, pandas as pd
from news.lib import load_events, load_minutes, load_btc, load_seconds, first_fill_minute, MIN
OUT = pathlib.Path("/tmp/claude-0/s/746854440310/scratchpad/design-N"); H = [1, 2, 5, 15, 30, 60, 120, 240, 480, 720, 1440, 2880, 4320, 7200, 10080]


def vwap_at(v, i, k=5):
    """first traded VWAP in minutes i..i+k-1"""
    x = v[i:i + k]; w = np.flatnonzero(np.isfinite(x)); return (x[w[0]], i + int(w[0])) if len(w) else (np.nan, -1)


def row(e, B):
    d = load_minutes(e.event_id); t0 = d.index[0]; c, v, q, h, lo = (d[x].to_numpy() for x in ("c", "vwap", "qv", "h", "l")); n = len(c); idx = lambda t: int((pd.Timestamp(t) - t0) // MIN)
    k = idx(e.ts) - 1; f = idx(first_fill_minute(e.ts)); r = dict(event_id=e.event_id, n=n, k=k, f=f)                         # k: last minute that is over at the stamp
    if k < 0: return r
    p0 = c[k]; r["p0"] = p0; bi = lambda t: int((pd.Timestamp(t) - B.index[0]) // MIN); bc = B.c.to_numpy(); b0 = bc[min(bi(e.ts) - 1, len(bc) - 1)]
    for m in (5, 15, 60, 240, 1440, 4320): r[f"pre{m}"] = p0 / c[max(k - m, 0)] - 1; r[f"bpre{m}"] = b0 / bc[max(bi(e.ts) - 1 - m, 0)] - 1
    r["usd_day"] = q[max(0, k - 4319):k + 1].sum() / max(1, min(k + 1, 4320)) * 1440; r["usd_24h"] = q[max(0, k - 1439):k + 1].sum(); r["usd_1h"] = q[max(0, k - 59):k + 1].sum(); r["usd_5m"] = q[max(0, k - 4):k + 1].sum()
    lr = np.diff(np.log(c[max(0, k - 1440):k + 1])); r["vol1d"] = lr.std() * np.sqrt(1440) if len(lr) > 10 else np.nan
    p, i = vwap_at(v, f); r["entry"] = p; r["fi"] = i; r["gone60"] = p / p0 - 1; r["fill_usd1"] = q[f] if f < n else np.nan; r["fill_usd5"] = q[f:f + 5].sum()
    s = idx(e.ts); r["usd_stamp3"] = q[s:s + 3].sum(); r["hi3"] = h[s:f + 1].max() / p0 - 1 if f < n else np.nan
    if i < 0: return r
    be = bc[min(bi(t0) + i, len(bc) - 1)]
    for m in H:
        j = i + m
        if j < n: x, _ = vwap_at(v, j, 30); r[f"r{m}"] = x / p - 1; r[f"b{m}"] = bc[min(bi(t0) + j, len(bc) - 1)] / be - 1
    r["mfe60"] = np.nanmax(h[i + 1:i + 61]) / p - 1 if i + 1 < n else np.nan; r["mfe1440"] = np.nanmax(h[i + 1:i + 1441]) / p - 1 if i + 1 < n else np.nan; r["mae1440"] = np.nanmin(lo[i + 1:i + 1441]) / p - 1 if i + 1 < n else np.nan
    if e.has_seconds:
        S = load_seconds(e.event_id); a = S[S.index < e.ts.floor("s")]; ps = a.c.iloc[-1] if len(a) else np.nan; r["ps"] = ps; r["sec_base"] = ps / p0 - 1
        for z in (0, 5, 15, 30, 60, 120, 300):
            w = S[S.index >= (e.ts + pd.Timedelta(seconds=z)).ceil("s")]; w = w[w.index < (e.ts + pd.Timedelta(seconds=z + 30))]                                     # first second with a trade, within 30 s
            r[f"s{z}"] = (w.qv.iloc[0] / w.bv.iloc[0]) / ps - 1 if len(w) else np.nan
            if z in (5, 15): r[f"susd{z}"] = w[w.index < w.index[0] + pd.Timedelta("5s")].qv.sum() if len(w) else 0.0; r[f"pse{z}"] = w.qv.iloc[0] / w.bv.iloc[0] if len(w) else np.nan
    return r


if __name__ == "__main__":
    E = load_events(); B = load_btc(); R = pd.DataFrame([row(e, B) for e in E.itertuples()]); T = E.drop(columns=["followups"]).merge(R, on="event_id"); T.to_pickle(OUT / "table.pkl"); print(T.shape, T.entry.isna().sum(), "no fill"); print(T[["gone60", "r60", "r1440"]].describe())
