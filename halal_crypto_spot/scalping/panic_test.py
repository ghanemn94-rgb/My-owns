"""SC6, frozen in FROZEN_SC6.json. --dry = 2018-2020; otherwise 2021-01-01..2026-11-30 (needs the frozen files committed)."""
import sys, subprocess; DRY = "--dry" in sys.argv; sys.argv = sys.argv[:1]
from panic import *; from liquidity import MINVOL; from data1m import ROOT
END = "2020-12-31" if DRY else "2026-11-30"; B = ("mean15", "range5", (.05, 0.), .67, 240, 3); BR = [(.002, .002)]


def universe_all():
    X = pd.read_parquet(ROOT / "data" / "panel_1d.parquet"); pick = lambda f: X[[c for c in X if c.endswith("|" + f)]].rename(columns=lambda c: c.split("|")[0]); V, C = pick("qvol"), pick("close"); adv = V.rolling(90, min_periods=60).median(); h = C.notna().cumsum(); out = {}
    for q in pd.date_range("2018-04-01", "2026-10-01", freq="QS"): p = q - pd.Timedelta(days=1); out[str(q.date())] = list(adv.loc[p].where((h.loc[p] >= 200) & C.loc[p].notna() & (adv.loc[p] > MINVOL)).dropna().sort_values(ascending=False).index)
    return out


v = lambda **k: tuple(k.get(n, B[i]) for i, n in enumerate(("ref", "sc", "d", "tp", "h", "K")))
RUNS = {"SC6 at 0.20%": (B, {}), "cost 0.40% (2x)": (B, dict(tiers=[(.004, .004)])), "cost .10/.15": (B, dict(tiers=[(.001, .0015)])), "cost 0/.05": (B, dict(tiers=[(0., .0005)])), "orders 1 min stale": (B, dict(delay=1)), "must pass bid by 0.2%": (B, dict(thru=.002)), "no breaker": (B, dict(brk=.99)), "account $10k": (B, dict(acct=1e4)), "account $250k": (B, dict(acct=2.5e5)),
        "d 3%": (v(d=(.03, 0.)), {}), "d 4%": (v(d=(.04, 0.)), {}), "d 7%": (v(d=(.07, 0.)), {}), "tp 1.0": (v(tp=1.), {}), "hold 60": (v(h=60), {}), "K 2": (v(K=2), {}), "K 5": (v(K=5), {})}


def one(a):
    q, coins = a; cache = {}; out = {}
    for n, (cf, kw) in RUNS.items():
        dl = kw.get("delay", 0)
        if dl not in cache: cache.clear(); cache[dl] = quarter_arrays(q, coins, dl)
        nm, O, H, L, C, V, R, SG, SC, HI, tick = cache[dl]; r, sc, d, tp, h, K = cf; cm, ct = kw.get("tiers", BR)[0]; tr = np.zeros((60000, 7))
        eq, m = sim(O, H, L, C, V, R[r], SG, SC[sc], HI, tick, d[0], d[1], tp, 0., h, K, cm, ct, kw.get("thru", .0005), kw.get("brk", .4), kw.get("acct", ACCT), 0., tr); assert m < 60000
        e = np.r_[1., eq[1439::1440]]; e[-1] = eq[-1]; T = pd.DataFrame(tr[:m], columns="t0 t1 coin gross maker usd vol".split()); T["usd"] *= kw.get("acct", ACCT); T["t"] = pd.Timestamp(q) + pd.to_timedelta(T.t0, unit="min"); T["mins"] = T.t1 - T.t0; T["coin"] = [nm[int(i)] for i in T.coin]; T["quarter"] = q
        out[n] = (pd.Series(e[1:] / e[:-1] - 1, pd.date_range(q, periods=len(e) - 1)), T)
    return q, len(nm), out


if __name__ == "__main__":
    U = universe_all(); QS = [q for q in U if (q < "2021") == DRY]
    if not DRY:
        fr = ["FROZEN_SC6.json", "panic_test.py", "panic.py", "liquidity.py", "data1m.py"]; g = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout
        assert len(g("ls-files", *fr).split()) == len(fr) and not g("status", "--porcelain", *fr).strip(), "SC6 LOCKED: commit the frozen files first"
    json.dump(U, open(HERE / "universe_sc6.json", "w"), indent=0)
    with ProcessPoolExecutor(3) as ex: R = list(ex.map(one, [(q, U[q]) for q in QS]))
    W = {} if DRY else {"2021-26": ("2021-01-01", END), "2022-26": ("2022-01-01", END), "2024-26": ("2024-01-01", END)}; W |= {str(y): (f"{y}-01-01", f"{y}-12-31") for y in range(int(QS[0][:4]), int(END[:4]) + 1)}; res = {}
    for n in RUNS:
        r = pd.concat([x[2][n][0] for x in R])[:END]; T = pd.concat([x[2][n][1] for x in R]); T = T[T.t <= END]; res[n] = {w: dict(geo=geo(r[a:b]), dd=dd(r[a:b])) for w, (a, b) in W.items()}; print(f"{n:22s}", " | ".join(f"{w} {s['geo']:6.3f} dd{s['dd']:4.0f}" for w, s in res[n].items()), f"| {len(T) / len(r):.2f}/day")
        if n == "SC6 at 0.20%": r0, T0 = r, T
    s = r0.sort_values(); c = .004; T0["pnl"] = T0.usd * (T0.gross - c); p = T0.groupby("coin").pnl.sum().sort_values(); print("\nbest days", (100 * s.iloc[-5:]).round(1).to_dict()); print("worst days", (100 * s.iloc[:5]).round(1).to_dict()); print("without best 20 days:", round(geo(r0.drop(s.index[-20:])), 3))
    print(f"trades {len(T0)} win {(T0.gross > c).mean():.0%} avg gross {1e4 * T0.gross.mean():.0f}bp size ${T0.usd.mean():.0f} targets {T0.maker.mean():.0%} hold {T0.mins.mean():.0f}min | coins top", p.iloc[-5:].round(0).to_dict(), "worst", p.iloc[:5].round(0).to_dict()); print("largest wins/losses", T0.nlargest(3, "gross")[["coin", "gross", "t"]].values.tolist(), T0.nsmallest(5, "gross")[["coin", "gross", "t"]].values.tolist())
    print("coins:", {x[0]: x[1] for x in R}); print("by quarter:", {str(k): round(x, 2) for k, x in r0.groupby(r0.index.to_period("Q")).apply(geo).items()})
    if not DRY:
        a, b = res["SC6 at 0.20%"], res["cost 0.40% (2x)"]; print("SUCCESS RULE:", "MET" if min(a[w]["geo"] for w in ("2022-26", "2024-26")) >= .3 and min(b[w]["geo"] for w in ("2022-26", "2024-26")) > 0 else "NOT MET"); json.dump(res, open(HERE / "results" / "sc6.json", "w"), indent=1); r0.rename("SC6").to_csv(HERE / "results" / "daily_SC6.csv"); T0.drop(columns=["t0", "t1"]).to_csv(HERE / "results" / "trades_SC6.csv", index=False, float_format="%.5g")
