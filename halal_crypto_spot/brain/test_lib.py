import numpy as np, pandas as pd, lib
from lib import _run, Data
a = lambda *x: np.array(x, float)
eq, to = _run(a(10, 10, 11, 12), a(10, 11, 12, 12), a(1, 1, 0, 0), .01); assert abs(eq[-1] - (1 / 1.01) / 10 * 12 * .99) < 1e-12
eq, to = _run(a(10, 10, 20, 20), a(10, 10, 20, 20), a(.5, .5, .75, .75), .0); assert abs(eq[-1] - 1.5) < 1e-12 and abs(to[3] - (.75 * 1.5 - 1.) / 1.5) < 1e-12
eq, to = _run(a(10, 10, 5), a(10, 10, 5), a(7, 7, 7), 0.); assert abs(eq[-1] - .5) < 1e-12
rng = np.random.default_rng(0); P = 100 * np.exp(np.cumsum(rng.normal(0, .02, 3000))); w = rng.random(3000); eq, to = _run(P, P, w, .002); assert eq.min() > 0 and to.max() <= 1.0
D = Data(); b = D.bars("4h"); assert str(b.index[-1]) == "2020-12-31 20:00:00" and (b.index.to_series().diff().dropna() == pd.Timedelta("4h")).all(); d = D.bars("1D"); assert np.isclose(d["c"].iloc[-1], b["c"].iloc[-1])
C = Data(cut="2018-02-06 12:00"); assert str(C.bars("4h").index[-1]) == "2018-02-06 08:00:00" and str(C.bars("1D").index[-1]) == "2018-02-05 00:00:00"
f = D.feed("spx"); s = lib._raw("spx", "design"); assert f.loc["2020-03-16 20:00", "spx"] == s.loc["2020-03-17", "spx"] and f.loc["2020-03-16 16:00", "spx"] == s.loc["2020-03-14", "spx"]      # Monday's close is usable only from the 00:00 close on
try: Data("full").bars("4h"); raise SystemExit("LOCK BROKEN")
except (PermissionError, ): pass
sig = lambda D: lib.daily_to_4h((D.bars("1D")["c"] > D.bars("1D")["c"].rolling(50).mean()).astype(float), D); assert lib.prefix_test(sig)
for bad in (lambda D: (D.bars("4h")["c"].shift(-1) > D.bars("4h")["c"]).astype(float), lambda D: D.bars("1D")["c"].pct_change().gt(0).astype(float).reindex(D.bars("4h").index).ffill()):
    try: lib.prefix_test(bad); raise SystemExit("prefix_test missed a cheat")
    except AssertionError: pass
E = pd.DataFrame({"x": 1.}, b.index); g = (1 + lib.gross(E, D)["x"].fillna(0)).prod(); assert abs(g / (b["c"].iloc[-1] / b["o"].iloc[1]) - 1) < 1e-9
print("lib tests ok"); print("hold ", lib.stats(lib.hold(D))); print("sma50", lib.stats(lib.sma50(D)))
