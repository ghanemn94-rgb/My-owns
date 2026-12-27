"""AFTER THE EXAM: why did it fail? Everything here was computed after the locked years were opened. It explains; it is not a new strategy and nothing in it may be traded as if it had been tested."""
import json, itertools, warnings, numpy as np, pandas as pd, numba as nb, lib, phases
from commanders import table, allweather
from plays import ranger, snowball
warnings.filterwarnings("ignore"); D = lib.Data("full"); T = lib.RAW / "_locked"; X = pd.read_parquet(T / "aw_plays.parquet"); P = pd.read_parquet(T / "aw_phases.parquet")["phase"]; W = pd.read_parquet(T / "aw_weights.parquet"); b = D.bars(); O = {}
ERA = {"2014-17": ("2014", "2017"), "2018-20": ("2018", "2020"), "2021-26": ("2021", "2026"), "2022-26": ("2022", "2026"), "2024-26": ("2024", "2026")}
f3 = lambda r, a, z: dict(net=round(float(lib.geo(r[a:z])), 4), dd=round(float(lib.dd(r[a:z])), 1), sharpe=round(lib.sharpe(r[a:z]), 2))


def edge(w):
    """What each dollar bought and sold again earned BEFORE cost, in basis points, by era: total gross profit / (value traded / 2). It must be above 40 to pay 0.20% per side. Money-weighted, so a small first purchase does not count as much as a full position."""
    w = w.to_numpy(float); o = b["o"].to_numpy(); hold = np.r_[0., w[:-1]]; g = pd.DataFrame({"g": np.r_[o[1:] / o[:-1] - 1, 0.] * hold, "t": np.abs(np.diff(hold, prepend=0.)) / 2, "n": (hold > 0) & (np.r_[0., hold[:-1]] <= 0)}, b.index)
    return {k: [int(g["n"][a:z].sum()), round(1e4 * float(g["g"][a:z].sum() / g["t"][a:z].sum()))] for k, (a, z) in ERA.items()}


print("1 GROSS PROFIT PER ROUND TRIP, basis points of the value traded (cost = 40): era -> [positions opened, gross]"); O["per round trip"] = {c: edge(X[c]) for c in ("snowball.up_snow", "snowball.up_full", "scalper.brk", "scalper.vote", "scalper.flush", "scalper.ride", "ranger.scalp", "ranger.turn", "bear.crash_half", "bear.down_burst")} | {"whole system": edge(W["allweather"])}; print(pd.DataFrame(O["per round trip"]).T.to_string())
print("\n2 HOLDING BITCOIN INSIDE EACH PHASE, % a day: did the labels still tell good from bad?"); h = pd.Series(1., b.index); O["hold by phase"] = {k: lib.by_phase(h, D, P, 0., a, z)["in_phase"].round(3).to_dict() for k, (a, z) in ERA.items()}; O["share of time"] = {k: lib.by_phase(h, D, P, 0., a, z)["share"].round(3).to_dict() for k, (a, z) in ERA.items()}; print(pd.DataFrame(O["hold by phase"]).to_string())
N = phases.features(D)["N"]; O["normal daily move %"] = {int(y): round(100 * float(v), 2) for y, v in N.groupby(N.index.year).mean().items() if y >= 2014}; print("\n3 NORMAL DAILY MOVE, %:", O["normal daily move %"])


def only(rows, D):
    a = table.asks(D, lib.phase5(D)); return pd.Series(table._patient(a[rows].max(axis=1).to_numpy(), table.STEP), a.index)


A = [table.asks(lib.Shift(D, k), lib.phase5(lib.Shift(D, k))) for k in allweather.CLOCKS]; rows = list(A[0]); mix = lambda r: pd.Series(sum(table._patient(a[list(r)].max(axis=1).to_numpy(), table.STEP) for a in A) / len(A), b.index)
print("\n4 WHICH ROWS OF THE TABLE EARNED (four clocks). Hindsight."); O["rows"] = {}
for r in [c for n in (1, 2, 3, 4) for c in itertools.combinations(rows, n)]: x = lib.run(mix(r), D); O["rows"][" + ".join(r)] = {k: f3(x, a, z) for k, (a, z) in ERA.items()}
print(pd.DataFrame({k: {e: f"{v['net']:.3f} / {v['dd']:.0f} / {v['sharpe']}" for e, v in d.items()} for k, d in O["rows"].items()}).T.to_string())
@nb.njit
def _up(c, N, q, high, low, add, half):
    """snowball.up_snow with its two ideas switched on or off: add = start calm_up with half and add after a profit of 1 N (the snowball); half = only half in recovery."""
    w = np.zeros(len(c)); cur = last = 0.
    for i in range(len(c)):
        p = q[i]
        if cur > 0:
            if p == 0 or c[i] <= low[i]: cur = 0.
            elif cur < 1 and ((p == 1 and c[i] > last) or (p == 2 and c[i] >= last + N[i])): cur, last = 1., c[i]
        elif p > 0 and c[i] >= high[i] and c[i] > low[i]: cur, last = (.5 if (p == 2 and add) or (p == 3 and half) else 1.), c[i]
        w[i] = cur
    return w


def up(D, add, half):
    k = D.bars("4h")["c"]; c = np.log(k); N = (c.diff().rolling(540, min_periods=180).std() * 6**.5).to_numpy(); q = lib.phase5(D).reindex(k.index + pd.Timedelta("4h") - lib.FIVE).map({"hot_up": 1, "calm_up": 2, "recovery": 3}).fillna(0).to_numpy().astype(np.int64)
    return lib.to5(pd.Series(_up(c.to_numpy(), N, q, c.rolling(18).max().fillna(np.inf).to_numpy(), c.rolling(30).min().fillna(np.inf).to_numpy(), add, half), k.index), "4h", D).fillna(0.)


print("\n5 WHAT DID THE SNOWBALL DO? The rising phases alone, four clocks and one clock: net / worst fall / Sharpe"); assert (up(D, True, True) - X["snowball.up_snow"]).abs().max() < 1e-9; O["snowball"] = {}
for name, a, h in (("snowball in calm_up, half in recovery (the system)", True, True), ("no snowball, half in recovery", False, True), ("snowball, all-in in recovery", True, False), ("all-in everywhere", False, False)):
    for tag, w in (("four clocks", allweather.on_clocks(lambda d: up(d, a, h), D)), ("one clock", up(D, a, h))): x = lib.run(w, D); O["snowball"][f"{name}, {tag}"] = {k: f3(x, *v) for k, v in ERA.items()}
print(pd.DataFrame({k: {e: f"{v['net']:.3f} / {v['dd']:.0f} / {v['sharpe']}" for e, v in d.items()} for k, d in O["snowball"].items()}).T.to_string())
print("\n6 THE FOUR CLOCKS alone, 2022-26 and 2024-26"); O["clocks"] = {}
for k, a in zip(allweather.CLOCKS, A): x = lib.run(pd.Series(table._patient(a.max(axis=1).to_numpy(), table.STEP), b.index), D); O["clocks"][k] = {e: f3(x, *ERA[e]) for e in ("2022-26", "2024-26")}; print("  ", k, O["clocks"][k])
x = X["ranger.scalp"]; o = b["o"]; on = x.shift(1).fillna(0.) > 0; st = b.index[(on & ~on.shift(1, fill_value=False)).to_numpy()]; en = b.index[(~on & on.shift(1, fill_value=False)).to_numpy()]; t = pd.DataFrame({"fill": st, "gross %": [round(100 * (o[z] / o[a] - 1), 2) for a, z in zip(st, en)], "phase": P[st - lib.FIVE].to_numpy()}); t = t[t["fill"] >= "2022"]; print("\nTHE PANIC SCALP since 2022, every trade\n" + t.to_string(index=False)); O["panic scalp"] = t.astype({"fill": str}).to_dict("records")
n = []
for k in allweather.CLOCKS: d = lib.Shift(D, k); p5 = lib.phase5(d); y = ranger.play(d, p5.where(p5 == "wild_range", "other")); z = ((y["wild"] > 0) & (y["turn"] <= 0)).to_numpy(); n.append(int((z & ~np.r_[False, z[:-1]] & (b.index >= "2022")).sum()))
print("panic scalps really started inside the system since 2022, by clock:", n); O["panic scalps in the system"] = n
r, s, hh = lib.run(W["allweather"], D), lib.run(lib.sma50_w(D), D), lib.hold(D); d = np.log1p(r["2022":]) - np.log1p(s["2022":]); print("\n7 AGAINST BTC > SMA50, both at 0.20%, in 2022-26, % a day:", round(100 * float(d.mean()), 4), "standard error", round(100 * float(d.std() / len(d)**.5), 4)); O["vs sma50"] = [100 * float(d.mean()), 100 * float(d.std() / len(d)**.5)]
e = (1 + r["2021":]).cumprod(); q = e["2022":]; z = q / np.maximum(q.cummax(), 1.) - 1; print("worst fall 2022-26:", round(100 * z.min(), 1), "low on", z.idxmin().date(), "from the peak of", q[:z.idxmin()].idxmax().date(), "| last day, below the peak:", round(100 * z.iloc[-1], 1), "| 2021-26 worst", round(lib.dd(r["2021":]), 1)); O["fall"] = [100 * z.min(), str(z.idxmin().date()), str(q[:z.idxmin()].idxmax().date()), 100 * z.iloc[-1]]
top = pd.DataFrame({"r": r["2022":]}).sort_values("r"); O["worst days"] = {str(k.date()): round(100 * v, 1) for k, v in top["r"].head(6).items()}; O["best days"] = {str(k.date()): round(100 * v, 1) for k, v in top["r"].tail(6).items()}; print("worst days", O["worst days"], "\nbest days", O["best days"]); json.dump(O, open(lib.HERE / "results" / "after.json", "w"), indent=1, default=float)
