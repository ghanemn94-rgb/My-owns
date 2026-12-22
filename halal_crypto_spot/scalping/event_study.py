"""Gross forward return (basis points) after each scalping signal, design years 2018-2020 only.
Entry = open of next minute ('d1') or one minute later ('d2'). d2 removes bid-ask bounce, which flatters mean reversion on 1m bars."""
import sys, json, pathlib, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from data1m import load_quarter, ROOT
from numba import njit
from concurrent.futures import ProcessPoolExecutor
HZ = np.array([1, 5, 15, 60, 240, 1440])


def roll_mean(x, n): s = pd.Series(x); return s.rolling(n, min_periods=n // 2).mean().to_numpy()
def feats(a, btc):
    o, h, l, c, qv, n, tb = [pd.Series(a[:, i].astype(np.float64)) for i in range(7)]; c = c.ffill(limit=5); lc = np.log(c); r1 = lc.diff()
    f = dict(c=c, r3=lc.diff(3), r5=lc.diff(5), r15=lc.diff(15), r60=lc.diff(60), s=r1.rolling(1440, min_periods=700).std().shift(5))
    m, sd = c.rolling(60).mean(), c.rolling(60).std(); f["z60"] = (c - m) / sd; m, sd = c.rolling(240).mean(), c.rolling(240).std(); f["z240"] = (c - m) / sd
    v5 = qv.rolling(5).sum(); f["vs"] = v5 / (qv.rolling(1440, min_periods=700).mean().shift(5) * 5); f["tbr"] = tb.rolling(5).sum() / v5
    for k in (60, 240, 1440): f[f"hh{k}"] = c >= h.rolling(k).max().shift(1).where(h.rolling(k).max().shift(1) > 0)
    b = np.log(pd.Series(btc[:, 3].astype(float)).ffill(limit=5)); f["b3"] = b.diff(3); f["b1d"] = b.diff(1440); return f


def signals(f):
    s5 = f["s"] * 5 ** .5; S = {}
    for z in (3, 4, 5): S[f"dip z60<-{z}"] = f["z60"] < -z
    for z in (3, 4): S[f"dip z240<-{z}"] = f["z240"] < -z
    for x in (5, 8, 12): S[f"flush r5<-{x}sig vol>5x"] = (f["r5"] < -x * s5) & (f["vs"] > 5)
    for x in (2, 3, 5, 8): S[f"drop r15<-{x}%"] = f["r15"] < -x / 100
    for x in (3, 5): S[f"drop r60<-{x}%"] = f["r60"] < -x / 100
    for k in (60, 240, 1440): S[f"breakout {k}m vol>3x"] = f[f"hh{k}"] & (f["vs"] > 3)
    S["breakout 1440m vol>10x"] = f["hh1440"] & (f["vs"] > 10)
    for x in (5, 8): S[f"thrust r5>{x}sig buyers>60%"] = (f["r5"] > x * s5) & (f["tbr"] > .6)
    S["buy pressure tbr>75%"] = (f["tbr"] > .75) & (f["vs"] > 2)
    for x in (.3, .6, 1.): S[f"BTC lead +{x}% in 3m, coin lags"] = (f["b3"] > x / 100) & (f["r3"] < .5 * f["b3"])
    return S


@njit(cache=True)
def fwd(sig, o, c, hz, delay, gap):
    """non-overlapping events (gap minutes). returns event index and forward returns at each horizon"""
    T = len(sig); out = []; idx = []; last = -10 ** 9
    for t in range(T - 1):
        if sig[t] and t - last >= gap:
            e = t + delay
            if e >= T or not (o[e] > 0): continue
            last = t; r = np.empty(len(hz))
            for j in range(len(hz)):
                k = e + hz[j] - 1; r[j] = np.log(c[k] / o[e]) if k < T and c[k] > 0 else np.nan
            out.append(r); idx.append(t)
    return idx, out


def job(q):
    X, ix = load_quarter(q); R = []
    for coin, a in X.items():
        f = feats(a, X["BTC"]); o = a[:, 0].astype(float); c = f["c"].to_numpy(); up = (f["b1d"] > 0).to_numpy()
        for n, s in signals(f).items():
            if n.startswith("BTC lead") and coin == "BTC": continue
            for d in (1, 2):
                i, r = fwd(s.fillna(False).to_numpy(bool), o, c, HZ, d, 60)
                if i: R.append(pd.DataFrame(np.array(r) * 1e4, columns=HZ).assign(sig=n, d=d, coin=coin, day=ix[np.array(i)].normalize(), up=up[np.array(i)]))
    return pd.concat(R)


if __name__ == "__main__":
    qs = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01", freq="QS")]
    with ProcessPoolExecutor(4) as ex: E = pd.concat(ex.map(job, qs))
    print(f"{'signal (entry d1)':36s} {'events':>7s} |" + "".join(f"{h:>7d}m" for h in HZ) + " |  d2:  5m     60m   240m | t(60m)")
    for n, g in E.groupby("sig", sort=False):
        a, b = g[g.d == 1], g[g.d == 2]; dm = a.groupby("day")[60].mean(); print(f"{n:36s} {len(a):7d} |" + "".join(f"{a[h].mean():8.1f}" for h in HZ) + f" | {b[5].mean():6.1f} {b[60].mean():7.1f} {b[240].mean():6.1f} | {dm.mean()/dm.std()*len(dm)**.5:5.1f}")
    E.to_parquet(ROOT / "data" / "raw" / "scalp_events_design.parquet")
