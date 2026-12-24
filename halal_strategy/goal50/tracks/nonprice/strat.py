"""FROZEN. V1 crypto with one change: in the bear regime (BTC between SMA50 and SMA200, price below SMA200) V1 holds BTC at a flat 50% cap.
Here the Bitcoin network decides: at least 2 of 4 usage gauges growing (active addresses, transactions, fees: 30d mean > 365d mean; hash rate: 30d mean > 60d mean)
-> treat the bounce as a recovery (normal bull rules); fewer than 2 -> treat it as a bear-market rally and stay in cash. No on-chain data -> plain V1.
A value stamped day t is first used at the close of t+1 and traded at the open of t+2."""
import functools, numpy as np, pandas as pd
from common import DATA
import np_engine as E, universe as U          # np_engine = lib/engine_crypto.py plus an optional regime array R
@functools.lru_cache(maxsize=4)
def data(coins): return U.crypto(coins)
@functools.lru_cache(maxsize=1)
def chain():
    o = pd.read_parquet(DATA / "alt" / "onchain_btc.parquet")[["AdrActCnt", "TxCnt", "FeeTotNtv", "HashRate"]].astype(float); o.index = pd.DatetimeIndex(o.index).as_unit("ns")
    return o.reindex(pd.date_range(o.index[0], o.index[-1])).ffill(limit=7)
def growing(short=30, long=365, mid=60, votes=2):
    o = chain(); a = o.rolling(short).mean(); b = o.rolling(long).mean(); b["HashRate"] = o["HashRate"].rolling(mid).mean(); g = (a > b).sum(axis=1).ge(votes).astype(float).where(a.notna().all(axis=1) & b.notna().all(axis=1))
    g.index = g.index + pd.Timedelta(days=1); return g          # publication lag
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, **sig):
    kw = {}; sg = dict(short=30, long=365, mid=60)
    if draw:                                  # same V1 draws as _baseline, then the three signal windows
        r = np.random.default_rng(draw); j = lambda v: int(round(v * r.uniform(.8, 1.2))); kw = dict(fast=j(50), slow=j(200), wide=j(75), ema=j(20), breadth_n=j(60), weekday=int(r.integers(0, 7))); sg = dict(short=j(30), long=j(365), mid=j(60))
    sg.update(sig); D = data(coins); p = E.CP(fee=.0015 * fee_mult, delay=delay, **kw); R0 = E.regimes(D, p); g = growing(**sg).reindex(D.idx).values
    R = np.where((R0 == 1) & (g == 1), 2, np.where((R0 == 1) & (g == 0), 0, R0)); n = E.run(D, start, end, p, R=R); return n / n.iloc[0]
