"""Composite USD daily candles: real USD venues first (Coinbase, Bitstamp, Bitfinex), then Binance USDT, then Yahoo's aggregate.
Yahoo's pre-launch IOU/futures history is dropped (FIL traded only as an IOU before 2020-10-15)."""
import numpy as np, pandas as pd
from common import DATA
from fetch_crypto import COINS
START, END = pd.Timestamp("2016-01-01"), pd.Timestamp("2026-12-20")
SPOT_START = {"FIL": "2020-10-15", "AVAX": "2020-09-22"}
def load(c, k):
    f = DATA / "crypto" / (f"bn_{c}USDT.parquet" if k == "bn" else f"{k}_{c}.parquet")
    if not f.exists(): return None
    d = pd.read_parquet(f); d = d[(d.o > 0) & (d.c > 0)]
    return d[d.index >= SPOT_START.get(c, "2000")]
def composite(c, order=("cb", "bs", "bf", "bn", "yh")):
    cal = pd.date_range(START, END); out = pd.DataFrame(np.nan, index=cal, columns=["o", "h", "l", "c"]); src = pd.Series("", index=cal)
    for k in order:
        d = load(c, k)
        if d is None: continue
        if k in ("cb", "bs", "bf"):                      # thin first weeks of a listing are not tradable prices
            usd = (d.c * d.v).rolling(7, min_periods=1).mean(); d = d[usd > 2e4]
        d = d.reindex(cal); m = out.c.isna() & d.c.notna(); out.loc[m] = d.loc[m, ["o", "h", "l", "c"]].values; src[m] = k
    return out, src
if __name__ == "__main__":
    O, C, S = {}, {}, {}
    for c in COINS:
        x, s = composite(c); f = x.c.first_valid_index(); x = x.loc[f:]; holes = x.c.isna().sum(); x = x.ffill(limit=5)
        y = load(c, "yh").c.reindex(x.index); dev = (x.c / y - 1).abs(); r = x.c.pct_change(); seam = s.loc[f:] != s.loc[f:].shift(); gap = (x.o / x.c.shift() - 1).abs()
        print(f"{c:5s} from {f.date()} holes={holes} srcs={s.loc[f:].value_counts().to_dict()} |vs Yahoo| >3%: {(dev > .03).sum()} >10%: {(dev > .10).sum()} max={dev.max():.2f}@{str(dev.idxmax())[:10]} open-gap p99={gap.quantile(.99):.3f} seam-gap max={gap[seam].iloc[1:].max() if seam.sum() > 1 else 0:.3f}")
        fix = (seam | (gap > .05)) & x.c.shift().notna(); x.loc[fix, "o"] = x.c.shift()[fix]   # 24/7 market: open == previous close; stale venue opens are artefacts
        print("      opens repaired:", int(fix.sum())); O[c], C[c], S[c] = x.o, x.c, s
    O, C = pd.DataFrame(O).reindex(pd.date_range(START, END)), pd.DataFrame(C).reindex(pd.date_range(START, END))
    pd.to_pickle(dict(open=O, close=C, src=pd.DataFrame(S)), DATA / "crypto.pkl")
    Y = {c: load(c, "yh") for c in COINS}; b = {k: pd.DataFrame({c: Y[c][k] for c in COINS}).reindex(O.index) for k in "oc"}
    pd.to_pickle(dict(open=b["o"].combine_first(O.where(O.index.to_series() < "2017-11-09")), close=b["c"].combine_first(C.where(C.index.to_series() < "2017-11-09"))), DATA / "crypto_yahoo.pkl")
