"""Improvement candidates, listed before looking at any result. Each one is compared with the original on the SAME set of neighbouring
parameter draws (paired), so a gain has to hold around the rules and not only at one lucky point. Choice is made on 2017-2020; 2021-2026 is the check."""
import sys, warnings, numpy as np, pandas as pd
from multiprocessing import Pool
from portfolio import *; import robustness as R
warnings.filterwarnings("ignore"); A, B = PERIODS["design 2017-2020"], PERIODS["test 2021-2026"]; NS, NC = 40, 120
CS = {  # stocks
 "gate band 1%": dict(gate_band=.01), "gate band 2%": dict(gate_band=.02), "gate band 3%": dict(gate_band=.03), "no gate": dict(use_gate=False),
 "momentum + 6m": dict(w21=0., w63=.5, w126=.5), "momentum 12-1": dict(w21=0., w63=0., w252=1.), "momentum 3m/12-1": dict(w21=0., w63=.5, w252=.5),
 "K=10 (out 20)": dict(K=10, rank_out=20), "K=15 (out 30)": dict(K=15, rank_out=30), "inverse vol": dict(sizing="invvol"), "max 2 per sector": dict(sector_cap=2),
 "idle cash in SPSK": dict(idle_sukuk=True), "exit SMA100 always": dict(widen_at=0.), "no U3 trail": dict(trail_at=99.), "no U1 trim": dict(trim_at=9.)}
CC = {  # crypto (applied to V1)
 "BTC band 1%": dict(band=.01), "BTC band 2%": dict(band=.02), "BTC band 3%": dict(band=.03), "BTC only": dict(allow_alt=False), "K=6 (out 12)": dict(K=6, rank_out=12),
 "vol target 0.60": dict(vol_target=.6), "bear cap 25%": dict(bear_cap=.25), "bear cap 0": dict(bear_cap=0.), "no peak lock": dict(arm_ext=99., arm_gain=99.), "no slot vol sizing": dict(slot_lo=1., slot_hi=1.),
 "breadth 60%": dict(breadth=.6), "keep winners": dict(keep_winners=True), "D1 (no caps)": dict(use_bear=False, use_volcap=False)}
def draws(seed=11):
    rng = np.random.default_rng(seed); ji = lambda v: float(v * rng.uniform(.8, 1.2)); jj = lambda v: int(round(ji(v))); S, C = [{}], [{}]
    for i in range(NS - 1): S.append(dict(weekday=i % 5, entry_mode=("weekly", "daily")[i // 5 % 2], L1=jj(21), L2=jj(63), fast=jj(50), slow=jj(200), wide=jj(100), gate_sma=jj(200), trail=ji(.15)))
    for i in range(NC - 1): C.append(dict(weekday=i % 7, daily_entry=bool(i // 7 % 2), fast=jj(50), slow=jj(200), wide=jj(75), ema=jj(20), breadth_n=jj(60), trail=ji(.18), cool=jj(10)))
    return S, C
def job(x):
    kind, name, i, base, ch, per, ds = x; E, P = (ES, ES.SP) if kind == "s" else (EC, EC.CP); D = {"s": R.DS, "c": R.DC, "p": R.DP}[ds]
    if getattr(D, "draw", i) != i: D._c.clear()      # moving averages of the previous draw are not needed again
    D.draw = i; st = stats(E.run(D, *per, P(**{**base, **ch})), 252 if kind == "s" else 365); return ds, name, i, per[0][:4], st["CAGR"], st["MaxDD"], st["Sharpe"]
def table(df):
    out = []
    for (ds, y), g in df.groupby(["ds", "yr"], sort=False):
        b = g[g.name == "original"].set_index("i")
        for n, q in g.groupby("name", sort=False):
            q = q.set_index("i"); d = q[["cagr", "dd", "sh"]] - b[["cagr", "dd", "sh"]]
            out.append(dict(ds=ds, yr=y, name=n, primary=q.cagr[0] * 100, cagr=q.cagr.median() * 100, dd=q.dd.median() * 100, sharpe=q.sh.median(), d_cagr=d.cagr.median() * 100, d_dd=d.dd.median() * 100, d_sh=d.sh.median(), win_sh=(d.sh > 0).mean() * 100))
    return pd.DataFrame(out)
def reset(navs, months=6, fee=.0015):
    """equal tranches, reset to equal size every `months`; the moved money pays the fee on both sides"""
    X = pd.concat(navs, axis=1); r = X.pct_change().fillna(0).values; n = r.shape[1]; w = np.full(n, X.iloc[0].sum() / n / n); out = []; k = X.index[0] + pd.DateOffset(months=months)
    for i, d in enumerate(X.index):
        w = w * (1 + r[i])
        if months and d >= k: m = w.mean(); w = np.full(n, m - np.abs(w - m).sum() / 2 * 2 * fee / n); k += pd.DateOffset(months=months)
        out.append(w.sum())
    return pd.Series(out, index=X.index)
PERC = ((A, "c"), (B, "c"), (("2018-06-01", A[1]), "p"), ((B[0], "2026-11-30"), "p"))
def ens(x):
    i, base, per, ds = x; D = R.DC if ds == "c" else R.DP; f, w, wd = base.get("fast", 50), base.get("wide", 75), base.get("weekday", 6); g = lambda **k: EC.run(D, *per, EC.CP(**{**base, **k})); q = lambda m, **k: g(fast=round(f * m), wide=round(w * m), **k)
    a = g(); slow, quick = q(1.4), q(1 / 1.4); btc = g(allow_alt=False); N = {"original": a, "3 speeds (35/50/70)": reset([quick, a, slow]), "3 weekdays": reset([a, g(weekday=(wd + 2) % 7), g(weekday=(wd + 5) % 7)]), "half V1 half BTC-only": reset([a, btc]),
      "3 speeds, half BTC-only": reset([quick, a, slow, q(1 / 1.4, allow_alt=False), btc, q(1.4, allow_alt=False)])}
    return [(ds, n, i, per[0][:4], *(stats(v, 365)[k] for k in ("CAGR", "MaxDD", "Sharpe"))) for n, v in N.items()]
def mix(navs, w, months=6, fees=None, cap=50000.):
    """k sleeves with target weights w; months=0 -> never touched again. Moved money pays each sleeve's own fee."""
    cal = pd.date_range(max(n.index[0] for n in navs), min(n.index[-1] for n in navs)); r = np.column_stack([n.reindex(cal, method="ffill").pct_change().fillna(0).values for n in navs]); w = np.array(w, float); v = cap * w; out = []; k = cal[0] + pd.DateOffset(months=months or 9999)
    fees = np.array(fees)
    for i, d in enumerate(cal):
        v = v * (1 + r[i])
        if d >= k: T = v.sum(); T -= (np.abs(v - w * T) * fees).sum(); v = w * T; k += pd.DateOffset(months=months)
        out.append(v.sum())
    return pd.Series(out, index=cal)
FS, FC = .0003, .0015
def passive(D, a, b, fee=.005):
    """equal-weight halal S&P 500 members, always invested, minus 0.5%/yr (stand-in for a halal index ETF before SPUS/HLAL existed)"""
    if ("ew",) not in D._c: D._c["ew",] = (D.dfC.pct_change(fill_method=None).where(pd.DataFrame(D.member & D.halal, D.idx, D.names).shift(1).fillna(False).astype(bool))).mean(axis=1)
    e = D._c["ew",].loc[a:b] - fee / 252; return pd.concat([pd.Series([1.0], [D.idx[D.idx.searchsorted(pd.Timestamp(a)) - 1]]), (1 + e).cumprod()])
def port(x):
    i, bs, bc, per, ds = x; o = []; D = R.DC if ds == "c" else R.DP
    s6 = ES.run(R.DS, *per, ES.SP(**bs)); s12 = ES.run(R.DS, *per, ES.SP(**bs, K=12, rank_out=24)); h = passive(R.DS, *per)
    v = EC.run(D, *per, EC.CP(**bc)); N = {"original": mix([s6, v], [.5, .5], 0, [FS, FC])}
    for m in (3, 6, 12): N[f"rebalance {m}m"] = mix([s6, v], [.5, .5], m, [FS, FC])
    N["6m, K=12"] = mix([s12, v], [.5, .5], 6, [FS, FC]); N["6m, half stocks passive (K=6)"] = mix([s6, h, v], [.25, .25, .5], 6, [FS, FS, FC])
    for wc in (.5, .4, .3): N[f"6m, K=12, half passive, crypto {wc*100:.0f}%"] = mix([s12, h, v], [(1 - wc) / 2, (1 - wc) / 2, wc], 6, [FS, FS, FC])
    N["6m, all stocks passive, crypto 50%"] = mix([h, v], [.5, .5], 6, [FS, FC])
    o += [(ds, n, i, per[0][:4], *(stats(q, 365)[k] for k in ("CAGR", "MaxDD", "Sharpe"))) for n, q in N.items()]
    if ds == "c":
        for n, q in (("original", s6), ("K=12", s12), ("half passive (K=6)", mix([s6, h], [.5, .5], 6, [FS, FS])), ("K=12, half passive", mix([s12, h], [.5, .5], 6, [FS, FS])), ("passive only", h)): o.append(("s", n, i, per[0][:4], *(stats(q.reindex(s6.index), 252)[k] for k in ("CAGR", "MaxDD", "Sharpe"))))
    R.DS._c = {k: z for k, z in R.DS._c.items() if k == ("ew",)}; return o
def show(df, out):
    T = table(df); T.to_csv(RESULTS / out, index=False)
    sp = df.groupby(["ds", "yr", "name"], sort=False).cagr.agg(lambda v: (v.quantile(.9) - v.quantile(.1)) * 100).rename("spread_10_90"); T = T.merge(sp.reset_index())
    for (ds, y), g in T.groupby(["ds", "yr"], sort=False): print(f"\n== {dict(s='stocks', c='V1, user list', p='V1, survivorship-free list')[ds]} from {y}"); print(g.drop(columns=["ds", "yr"]).round(2).to_string(index=False))
if __name__ == "__main__":
    what, W = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4; S, C = draws(); COL = "ds name i yr cagr dd sh".split()      # stocks | crypto | k | speeds
    if what == "stocks": J = [("s", n, i, b, ch, per, "s") for i, b in enumerate(S) for n, ch in {"original": {}, **CS}.items() for per in (A, B)]
    if what == "crypto": J = [("c", n, i, b, ch, per, ds) for i, b in enumerate(C) for n, ch in {"original": {}, **CC}.items() for per, ds in PERC]
    if what == "k": J = [("s", "original" if k == 6 else f"K={k}", i, b, dict(K=k, rank_out=2 * k), per, "s") for i, b in enumerate(S[:24]) for k in (6, 4, 8, 10, 12, 15, 20, 30) for per in (A, B)]
    if what == "speeds": J = [(i, b, per, ds) for i, b in enumerate(C[:42]) for per, ds in PERC]
    if what == "port": J = [(i, S[i], C[i], per, ds) for i in range(40) for per, ds in PERC]
    F = dict(speeds=ens, port=port).get(what, job)
    with Pool(W, R.init) as p: r = p.map(F, J, chunksize=16 if F is job else 1)
    show(pd.DataFrame(sum(r, []) if F is not job else r, columns=COL), f"improve_{what}.csv")
