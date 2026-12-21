"""Pre-registered evaluation. `python evaluate.py --dry` rehearses on 2019-2020; without it, opens the locked test set.
Parts (run in parallel): core | plateau | random:<S1|S2|S3>
"""
import json, sys, pathlib, numpy as np, pandas as pd
from data import load
from engine import simulate, stats, START
from strategies import FINAL, GRID, features, P1, P2
DRY = "--dry" in sys.argv; PART = [a for a in sys.argv[1:] if not a.startswith("--")][0]
OUT = pathlib.Path(__file__).parent / "results" / ("dry" if DRY else "oos"); OUT.mkdir(parents=True, exist_ok=True)
if DRY: END, T0 = "2020-12-31", "2019-01-01"; WIN = {"FULL": (T0, END), "EXMANIA": ("2019-07-01", END), "RECENT": ("2020-01-01", END)}; YEARS = [2019, 2020]
else: END, T0 = "2026-12-20", "2021-01-01"; WIN = {"FULL": (T0, END), "EXMANIA": ("2022-01-01", END), "RECENT": ("2024-01-01", END)}; YEARS = range(2021, 2027)
for y in YEARS: WIN[str(y)] = (f"{y}-01-01", min(f"{y}-12-31", END))
D = load(END); C = D["close"]
sim = lambda W, cost=.0015, **k: simulate(W.fillna(0), D, T0, cost=cost, **k)
allw = lambda R: {w: stats(R, *v) for w, v in WIN.items()}
dump = lambda n, o: json.dump(o, open(OUT / f"{n}.json", "w"), indent=1, default=float)


def boot(r, n=5000, L=20, seed=1):
    """Stationary block bootstrap of the geometric daily return (%)."""
    rng = np.random.default_rng(seed); x = np.log1p(r.to_numpy()); T = len(x); m = np.empty(n)
    for i in range(n):
        s = rng.integers(0, T, T); new = rng.random(T) < 1 / L; new[0] = True; k = np.maximum.accumulate(np.where(new, np.arange(T), 0))
        m[i] = x[(s[k] + np.arange(T) - k) % T].mean()
    g = 100 * np.expm1(m); return dict(lo=np.percentile(g, 2.5), med=np.median(g), hi=np.percentile(g, 97.5), p_gt_030=(g >= .30).mean(), p_gt_0=(g > 0).mean())


def dsr(r, sr_trials, N):
    """Deflated Sharpe: P(true SR > SR expected from the best of N zero-skill trials)."""
    from scipy.stats import norm, skew, kurtosis
    sr, g3, g4, T = r.mean() / r.std(), skew(r), kurtosis(r, fisher=False), len(r); sd = np.std(sr_trials) / 365 ** .5; e = .5772
    s0 = sd * ((1 - e) * norm.ppf(1 - 1 / N) + e * norm.ppf(1 - 1 / (N * np.e)))
    f = lambda b: float(norm.cdf((sr - b) * (T - 1) ** .5 / (1 - g3 * sr + (g4 - 1) / 4 * sr ** 2) ** .5)); return dict(psr0=f(0), dsr=f(s0), N=N, sr0_ann=s0 * 365 ** .5)


def capacity(R, adv):
    e = R.expo; g = (C.reindex(e.index) / C.shift().reindex(e.index)).fillna(1); cash = 1 - e.sum(axis=1)
    pre = e.shift().fillna(0) * g; pre = pre.div(pre.sum(axis=1) + cash.shift().fillna(1), axis=0); d = (e - pre).abs(); d = d.where(d > .01, 0)
    sd = np.log(C).diff().rolling(20, min_periods=15).std().shift().reindex(e.index); a = adv.shift().reindex(e.index); o = {}
    for X in (50e3, 100e3, 250e3, 500e3, 1e6, 5e6):
        part = d * X / a; p = part.where(d > 0).stack(); o[int(X)] = dict(part_med=100 * p.median(), part_p95=100 * p.quantile(.95), part_max=100 * p.max(), drag_pct_day=100 * (d * sd * part ** .5).sum(axis=1).mean())
    return o


def core():
    out = {}; eq = {}
    b = C.BTC; one = lambda s: pd.DataFrame({c: (s.astype(float) if c == "BTC" else 0.) for c in C.columns}, C.index)
    adv = features(D)["adv"]; tr = [json.loads(l) for l in open(OUT.parent / "is_trials.jsonl")]
    for n, W in {"BTC Buy & Hold": one(b > 0), "BTC > SMA50": one(b > b.rolling(50).mean())}.items():
        R = sim(W); out[n] = dict(base=allw(R), cost2x=allw(sim(W, .003)), boot={w: boot(R.eq.pct_change()[WIN[w][0]:WIN[w][1]].dropna()) for w in ("FULL", "EXMANIA", "RECENT")}); eq[n] = R.eq
    for n, f in FINAL.items():
        W = f(D); R = sim(W); eq[n] = R.eq; pnl = R.pnl.drop("BTC").sort_values(ascending=False); top = tuple(pnl.index[:3]) if n[:2] != "S3" else ("ETH",)
        r = R.eq.pct_change().dropna()
        out[n] = dict(base=allw(R), cost2x=allw(sim(W, .003)), top3=top, extop3=allw(sim(f(D, exclude=top) if n[:2] != "S3" else f(D, tilt=0.))),
                      pnl_top=pnl.head(12).to_dict(), pnl_bottom=pnl.tail(8).to_dict(), pnl_btc=R.pnl.BTC, n_coins=int((R.pnl != 0).sum()), capacity=capacity(R, adv),
                      boot={w: boot(r[WIN[w][0]:WIN[w][1]]) for w in ("FULL", "EXMANIA", "RECENT")}, dsr=dsr(r, [t["sharpe_18_20"] for t in tr], len(tr)), worst_day=100 * r.min(), worst_day_date=str(r.idxmin())[:10],
                      avg_hold=float((R.trades.t1 - R.trades.t0).mean()))
        R.trades.drop(columns=["i", "t0", "t1"]).round({"ret": 5, "pnl": 2}).to_csv(OUT / f"trades_{n[:2]}.csv", index=False)
        pd.DataFrame({"cash": 1 - R.expo.sum(axis=1), "btc": R.expo.BTC, "alts": R.expo.drop(columns="BTC").sum(axis=1)}).round(4).to_csv(OUT / f"expo_{n[:2]}.csv")
    pd.DataFrame(eq).round(2).to_csv(OUT / "equity.csv"); dump("core", out)


def plateau():
    from concurrent.futures import ThreadPoolExecutor
    o = {}
    for n, f in FINAL.items():
        def one(k): s = allw(sim(f(D, **k))); return dict(p=str(k), **{w: {m: s[w][m] for m in ("daily_geo", "maxDD", "sharpe")} for w in ("FULL", "EXMANIA", "RECENT")})
        with ThreadPoolExecutor(2) as ex: o[n] = list(ex.map(one, GRID[n]))
    dump("plateau", o)


def rand(tag, n=400):
    name = next(k for k in FINAL if k.startswith(tag)); W = FINAL[name](D); i0 = C.index.get_loc(pd.Timestamp(T0)) - 1; w = W.to_numpy(float)[i0:]; T, N = w.shape
    F = features(D); pool = (F["el"] & (F["liq"] <= 30)).to_numpy()[i0:].copy(); keep_btc = tag != "S2"
    if keep_btc: pool[:, 0] = False
    actual = {k: stats(sim(W), *WIN[k]) for k in ("FULL", "EXMANIA", "RECENT")}; o = dict(actual={k: v["daily_geo"] for k, v in actual.items()}, actual_sharpe={k: v["sharpe"] for k, v in actual.items()})
    def reassign(w, rng):
        if tag == "S3": return w
        z = np.zeros_like(w); z[:, 0] = w[:, 0] if keep_btc else 0
        for j in range(1 if keep_btc else 0, N):
            on = w[:, j] > 0; s = np.flatnonzero(on & ~np.r_[False, on[:-1]]); e = np.flatnonzero(on & ~np.r_[on[1:], False])
            for a, b in zip(s, e):
                c = np.flatnonzero(pool[a]); 
                if len(c): q = rng.choice(c); z[a:b + 1, q] += w[a:b + 1, j]
        return z
    for mode in (["selection"] if tag != "S3" else []) + ["timing"]:
        res = {k: [] for k in WIN if k in actual}; sh = {k: [] for k in res}
        for s in range(n):
            rng = np.random.default_rng(s); x = w if mode == "selection" else np.roll(w, int(rng.integers(30, T - 30)), axis=0); x = reassign(x, rng)
            full = np.zeros(W.shape); full[i0:] = x; R = sim(pd.DataFrame(full, W.index, W.columns))
            for k in res: q = stats(R, *WIN[k]); res[k].append(q["daily_geo"]); sh[k].append(q["sharpe"])
        o[mode] = {k: dict(median=np.median(v), p95=np.percentile(v, 95), pctile=100 * np.mean(np.array(v) < o["actual"][k]), pctile_sharpe=100 * np.mean(np.array(sh[k]) < o["actual_sharpe"][k])) for k, v in res.items()}
    dump(f"random_{tag}", o)


if __name__ == "__main__":
    {"core": core, "plateau": plateau}.get(PART, lambda: rand(PART.split(":")[1]))()
    print("done", PART)
