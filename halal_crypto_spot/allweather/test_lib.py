import sys, pathlib, numpy as np, pandas as pd, lib
from lib import _run, Data
a = lambda *x: np.array(x, float)
eq, to = _run(a(10, 10, 11, 12), a(10, 11, 12, 12), a(1, 1, 0, 0), .01); assert abs(eq[-1] - (1 / 1.01) / 10 * 12 * .99) < 1e-12
eq, to = _run(a(10, 10, 20, 20), a(10, 10, 20, 20), a(.5, .5, .75, .75), .0); assert abs(eq[-1] - 1.5) < 1e-12 and abs(to[3] - (.75 * 1.5 - 1.) / 1.5) < 1e-12
D = Data(); b = D.bars("5min"); assert str(b.index[-1]) == "2020-12-31 23:55:00" and (b.index.to_series().diff().dropna() == lib.FIVE).all()
# daily signal moves onto the 5-minute clock exactly at the daily close, and trades at the next open
s = lib.sma50_w(D); c = D.bars("1D")["c"]; z = (c > c.rolling(50).mean()).astype(float); assert s.loc["2019-05-10 23:55"] == z.loc["2019-05-10"] and s.loc["2019-05-10 23:50"] == z.loc["2019-05-09"]
C = Data(cut="2018-02-06 14:20"); assert str(C.bars("5min").index[-1]) == "2018-02-06 14:15:00" and str(C.bars("4h").index[-1]) == "2018-02-06 08:00:00" and str(C.bars("1D").index[-1]) == "2018-02-05 00:00:00"
try: Data("full").bars("4h"); raise SystemExit("LOCK BROKEN")
except PermissionError: pass
assert lib.prefix_test(lib.sma50_w)
for bad in (lambda D: (D.bars("5min")["c"].shift(-1) > D.bars("5min")["c"]).astype(float), lambda D: D.bars("1D")["c"].pct_change().gt(0).astype(float).reindex(D.bars("5min").index).ffill()):
    try: lib.prefix_test(bad); raise SystemExit("prefix_test missed a cheat")
    except AssertionError: pass
print("lib tests ok"); print("hold ", lib.stats(lib.hold(D))); print("sma50", lib.stats(lib.sma50(D))); P = pd.Series(np.where(s > 0, "above", "below"), s.index); print(lib.by_phase(s, D, P)); print("ladder", lib.ladder(s, D))
