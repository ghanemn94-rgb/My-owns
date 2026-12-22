"""Is the edge real? rule-ambiguity grid, random-pick benchmark, parameter jitter, survivorship-free crypto universe, block bootstrap."""
import itertools, json, sys, warnings, numpy as np, pandas as pd
from multiprocessing import Pool
from portfolio import *; from common import DATA
warnings.filterwarnings("ignore")
A, B = PERIODS["design 2017-2020"], PERIODS["test 2021-2026"]
DS = DC = DP = None
def init():
    global DS, DC, DP
    DS, DC = ES.StockData(), EC.CryptoData()
    try: DP = pit_data()
    except Exception as e: DP = None
def job(x):
    tag, kind, p, per, ds = x; a, b = per; D = {"s": DS, "c": DC, "p": DP}[ds]
    nav = (ES if kind == "s" else EC).run(D, a, b, p); st = stats(nav, 252 if kind == "s" else 365); return tag, a[:4], st["CAGR"], st["MaxDD"], st["Sharpe"], st["Calmar"]
def summ(df, by=None):
    for (t, y), g in df.groupby([df.tag.str.split("|").str[0], "yr"]):
        q = g.cagr.quantile([0, .05, .25, .5, .75, .95, 1]) * 100; print(f"  {t:26s} {y} n={len(g):3d} CAGR min/5/25/50/75/95/max: " + "/".join(f"{v:.0f}" for v in q) + f" | MaxDD median {g.dd.median()*100:.0f} worst {g.dd.min()*100:.0f} | Sharpe median {g.sh.median():.2f}")
# ---------- survivorship-free crypto: universe = top-N by trailing 90d dollar volume among ever-large coins, incl. dead ones
MEME_LEND = set()
def pit_frames(N=19):
    import glob, os
    C, O, V = {}, {}, {}
    for f in glob.glob(str(DATA / "crypto_pit/*.parquet")):
        d = pd.read_parquet(f); d.index = pd.DatetimeIndex(d.index); k = os.path.basename(f)[:-8]; g = d.index.to_series().diff().dt.days.gt(10).cumsum()      # a >10-day trading halt = a different asset (LUNA -> new LUNA)
        for i, x in d.groupby(g.values):
            if len(x) > 30: C[f"{k}{'#%d' % i if i else ''}"], O[f"{k}{'#%d' % i if i else ''}"], V[f"{k}{'#%d' % i if i else ''}"] = x.c, x.o, x.v
    cal = pd.date_range("2017-08-17", "2026-11-30"); C, O, V = (pd.DataFrame(z).reindex(cal) for z in (C, O, V)); full = pd.read_pickle(DATA / "crypto.pkl")
    ren = {"VEN": "VET", "BCC": "BCHABC", "MATIC": "POL", "FTM": "S", "RNDR": "RENDER"}; age = C.notna().cumsum(); rk = V.rolling(90, min_periods=60).mean().where(age >= 200).rank(axis=1, ascending=False)
    return C, O, rk
def pit_data(N=19):
    C, O, rk = pit_frames(N); D = EC.CryptoData(frames=dict(close=C, open=O)); D.age = np.where((rk <= N).values, D.age, 0); D.age[:, D.btc] = C.BTC.notna().cumsum().values; return D
if __name__ == "__main__":
    what = sys.argv[1]; J = []; rng = np.random.default_rng(1)
    if what == "ambig":
        for wd, gm, em, la in itertools.product(range(5), ("liquidate", "entries_only"), ("weekly", "daily"), (True, False)):
            for per in (A, B): J.append((f"stocks|{wd}|{gm}|{em}|{la}", "s", ES.SP(weekday=wd, gate_mode=gm, entry_mode=em, latch=la), per, "s"))
        for wd, dm, kw, de in itertools.product(range(7), (False, True), (False, True), (False, True)):
            for n, b in (("V1", EC.CP()), ("D1", EC.D1), ("D1alt", EC.replace(EC.D1, d1_btc_only=True))):
                for per in (A, B): J.append((f"{n}|{wd}|{dm}|{kw}|{de}", "c", EC.replace(b, weekday=wd, daily_mode=dm, keep_winners=kw, daily_entry=de), per, "c"))
    if what == "random":
        for s in range(150):
            for per in (A, B): J.append((f"stocks random pick|{s}", "s", ES.SP(seed=s, rank_out=10 ** 6), per, "s"))
        for s in range(300):
            for per in (A, B): J.append((f"V1 random alt pick|{s}", "c", EC.CP(seed=s, rank_out=10 ** 6), per, "c"))
        for per in (A, B): J += [("V1 BTC-only (no alts)|", "c", EC.CP(allow_alt=False), per, "c"), ("V1 BTC-only no capping|", "c", EC.CP(allow_alt=False, use_volcap=False, use_bear=False), per, "c")]
    if what == "jitter":
        ji = lambda v: float(v * rng.uniform(.75, 1.25)); jj = lambda v: int(round(ji(v)))
        for i in range(150):
            p = ES.SP(K=int(rng.integers(5, 9)), rank_out=jj(12), L1=jj(21), L2=jj(63), fast=jj(50), slow=jj(200), wide=jj(100), gate_sma=jj(200), widen_at=ji(.3), trail_at=ji(.8), trail=ji(.15), trim_at=ji(.35), trim_to=ji(.22), weekday=int(rng.integers(0, 5)))
            for per in (A, B): J.append((f"stocks|{i}", "s", p, per, "s"))
        for i in range(400):
            kw = dict(K=int(rng.integers(3, 6)), rank_out=jj(8), fast=jj(50), slow=jj(200), wide=jj(75), ema=jj(20), bear_cap=ji(.5), vol_target=ji(.8), cap_lo=ji(.35), breadth=ji(.5), breadth_n=jj(60), slot_vol=ji(.5), widen_at=ji(.4), arm_ext=float(1 + .5 * rng.uniform(.75, 1.25)), arm_gain=ji(.8), trail=ji(.18), cool=jj(10), weekday=int(rng.integers(0, 7)))
            for per in (A, B): J.append((f"V1|{i}", "c", EC.CP(**kw), per, "c")); J.append((f"D1|{i}", "c", EC.replace(EC.CP(**kw), use_bear=False, use_volcap=False), per, "c"))
    if what == "pit":
        P2 = ("2018-06-01", "2020-12-31"); B2 = (B[0], "2026-11-30")
        for per in (P2, B2):
            for n, p in (("V1", EC.CP()), ("D1", EC.D1), ("V1 no alts", EC.CP(allow_alt=False))): J += [(f"{n} user's 19 coins|", "c", p, per, "c"), (f"{n} PIT top-19|", "c", p, per, "p")]
    if what == "misc":
        for per in (A, B):
            for i in (30, 40, 45, 50, 55, 60, 75, 100): J.append((f"V1 SMA fast={i:03d}|", "c", EC.CP(fast=i, wide=int(i * 1.5)), per, "c"))
            for i in (0, 1, 2, 3): J.append((f"stocks delay+{i}|", "s", ES.SP(delay=i), per, "s"))
    with Pool(4, init) as p: R = p.map(job, J, chunksize=4)
    df = pd.DataFrame(R, columns="tag yr cagr dd sh calmar".split()); df.to_csv(RESULTS / f"rob_{what}.csv", index=False); print("==", what); summ(df)
