"""coins='user': the user's 19 spot coins. coins='pit': survivorship-free, top-19 by trailing 90-day dollar volume each day, dead coins included (data starts 2017-08, usable from 2018-06)."""
import glob, os, numpy as np, pandas as pd
import engine_crypto as EC
from common import DATA
def crypto(coins="user"):
    """-> engine_crypto.CryptoData with .dfC (close), .C/.O arrays (close/open), .idx, .names, .btc (column of BTC), .age (days of history; 0 = not in the universe that day), .last"""
    if coins == "user": return EC.CryptoData()
    C, O, V = {}, {}, {}
    for f in glob.glob(str(DATA / "crypto_pit/*.parquet")):
        d = pd.read_parquet(f); d.index = pd.DatetimeIndex(d.index); k = os.path.basename(f)[:-8]; g = d.index.to_series().diff().dt.days.gt(10).cumsum()
        for i, x in d.groupby(g.values):
            if len(x) > 30: n = f"{k}{'#%d' % i if i else ''}"; C[n], O[n], V[n] = x.c, x.o, x.v
    end = min(max(x.index[-1] for x in C.values()), pd.Timestamp("2026-11-30")); cal = pd.date_range("2017-08-17", end); C, O, V = (pd.DataFrame(z).reindex(cal) for z in (C, O, V)); age = C.notna().cumsum()
    rk = V.rolling(90, min_periods=60).mean().where(age >= 200).rank(axis=1, ascending=False); D = EC.CryptoData(frames=dict(close=C, open=O)); D.age = np.where((rk <= 19).values, D.age, 0); D.age[:, D.btc] = C.BTC.notna().cumsum().values; return D
def halal_index(D, a, b, fee=.005):
    """always-invested equal-weight halal S&P 500 members minus 0.5%/yr (stand-in for a halal index ETF); NAV from the session before a"""
    e = (D.dfC.pct_change(fill_method=None).where(pd.DataFrame(D.member & D.halal, D.idx, D.names).shift(1).fillna(False).astype(bool))).mean(axis=1).loc[a:b] - fee / 252
    return pd.concat([pd.Series([1.0], [D.idx[D.idx.searchsorted(pd.Timestamp(a)) - 1]]), (1 + e).cumprod()])
