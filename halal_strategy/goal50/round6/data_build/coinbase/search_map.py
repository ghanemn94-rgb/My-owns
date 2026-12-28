"""For every panel ent and every Coinbase base: median absolute log gap of the same-day closes. Used only to find/prove ticker mappings (no returns)."""
import os, glob, numpy as np, pandas as pd
R = os.path.dirname(os.path.abspath(__file__)); z = np.load(R + "/../../sealed/coins.npz", allow_pickle=True)
cal = pd.DatetimeIndex(z["cal"]); ent = z["ent"].astype(str); LC = np.log(z["c"])
fs = {}; 
for f in glob.glob(R + "/candles/*.csv"):
    b, q = os.path.basename(f)[:-4].rsplit("-", 1)
    if q not in ("USD", "USDC", "USDT"): continue
    d = pd.read_csv(f)
    if len(d): fs.setdefault(b, {})[q] = pd.Series(d.close.values, pd.to_datetime(d.time, unit="s"))
bases = sorted(fs); M = np.full((len(cal), len(bases)), np.nan)
for j, b in enumerate(bases):
    s = None
    for q in ("USD", "USDC", "USDT"):
        if q in fs[b]: s = fs[b][q] if s is None else s.combine_first(fs[b][q])
    M[:, j] = np.log(s.reindex(cal).values.astype(float))
rows = []
for i, e in enumerate(ent):
    g = np.abs(LC[:, i][:, None] - M); n = np.isfinite(g).sum(0); ok = np.flatnonzero(n >= 5)
    if not len(ok): continue
    med = np.nanmedian(g[:, ok], 0); s = e.split("#")[0]; o = np.argsort(med)[:2]
    for r, k in enumerate(o): rows.append((e, bases[ok[k]], n[ok[k]], med[k], r, bases[ok[k]] == s))
    if s in bases and bases.index(s) in ok and s not in [bases[ok[k]] for k in o]: k = list(ok).index(bases.index(s)); rows.append((e, s, n[ok[k]], med[k], 9, True))
d = pd.DataFrame(rows, columns="ent base n med rank same".split()); d.to_csv(R + "/search_map.csv", index=False)
pd.set_option("display.max_rows", 999); pd.set_option("display.width", 200)
print("other-ticker matches <2%"); print(d[(~d.same) & (d.med < .02)].to_string())
print("same ticker but gap >1%"); print(d[d.same & (d.med > .01)].to_string())
s = d[d.same & (d.med <= .01)]; print("same ticker ok", len(s)); print(s.med.describe())
